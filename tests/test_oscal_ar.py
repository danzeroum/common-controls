"""Fase 5: assessment -> OSCAL Assessment Results (1.1.3).

Positivo, negativo e mutação. O invariante central: `satisfied` SÓ com toda evidência obrigatória em `passed`;
remover/rebaixar qualquer evidência obrigatória muda o finding para `not-satisfied`.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest
import yaml

import canonical_evidence as ce
import oscal_assessment_results as oar
from conftest import REPO

NOW = oar.parse_utc("2026-12-02T12:00:00Z")
EXEC = "2026-12-02T10:00:00Z"
MANIFEST = yaml.safe_load((REPO / "suites/pse-suite/v0.21.0.yaml").read_text(encoding="utf-8"))["suite"]
CHECKS = [c["id"] for c in MANIFEST["capabilities"]]
CAP = {c["id"]: c["capability"] for c in MANIFEST["capabilities"]}


def fp(s: str) -> str:
    return "sha256:" + hashlib.sha256(s.encode()).hexdigest()


def bundle(statuses: dict | None = None, drop: set | None = None, **prod_over) -> dict:
    statuses = statuses or {}
    asserts = []
    for cid in CHECKS:
        if drop and cid in drop:
            continue
        st = statuses.get(cid, "passed")
        a = {"id": cid, "status": st, "evidence_fingerprint": fp(cid), "capability": CAP[cid], "executed_at": EXEC}
        if st in ("skipped", "errored", "not_assessed"):
            a["reason"] = "motivo declarado pela suite"
        if st == "failed":
            a["reason"] = "achado"
            a["details"] = {"severity": "high", "summary": "falha tecnica", "dimension": "privacy"}
        asserts.append(a)
    prod = {"suite_id": "pse-suite", "suite_version": MANIFEST["version"], "suite_commit": MANIFEST["commit"],
            "source_schema": "laudo-pse-1.0", "catalog_hash": MANIFEST["catalog_hash"], "local_execution": False,
            "execution_mode": "inventory", "runner_kind": "ci", "network_used": False}
    prod.update(prod_over)
    doc = {"evidence_bundle": {
        "schema_version": "evidence-bundle/v1-draft", "producer": prod,
        "subject": {"repository": "danzeroum/project", "commit": "a" * 40, "tree_hash": "b" * 40,
                    "target_lock_hash": fp("lock"), "scope_fingerprint": fp("scope")},
        "assertions": asserts, "integrity": {}}}
    doc["evidence_bundle"]["integrity"]["canonical_hash"] = ce.compute_canonical_hash(doc)
    return doc


def project_ev(drop=(), status=None):
    cat = yaml.safe_load((REPO / "catalog.yaml").read_text(encoding="utf-8"))["catalog"]
    out = []
    for e in cat["controls"]:
        c = yaml.safe_load((REPO / e["path"]).read_text(encoding="utf-8"))["control"]
        for r in c["required_evidence"]["all_of"]:
            if r["source"] == "project" and r["artifact"] not in drop:
                out.append({"artifact": r["artifact"], "validator": r["validator"],
                            "status": (status or {}).get(r["artifact"], "passed"), "collected_at": EXEC})
    return {"project_evidence": out}


def run(b=None, pe="default", laudo=None):
    pe = project_ev() if pe == "default" else pe
    return oar.build(REPO, b or bundle(), NOW, pe, laudo)


def finding(ar, cid):
    return next(f for f in ar["assessment-results"]["results"][0]["findings"] if f["title"].startswith(cid + " "))


def pv(f, name):
    return [p["value"] for p in f["props"] if p["name"] == name]


# ------------------------------------------------------------ positivo
def test_tudo_passed_satisfaz_os_19_e_valida_no_oscal():
    ar, blocked = run()
    assert blocked is False
    r = ar["assessment-results"]["results"][0]
    sat = [f for f in r["findings"] if pv(f, "kind") == ["common-control"] and f["target"]["status"]["state"] == "satisfied"]
    assert len(sat) == 19  # os 19; CTRL-DEP-001 (planned) nunca
    dep = finding(ar, "CTRL-DEP-001")
    assert dep["target"]["status"]["state"] == "not-satisfied" and pv(dep, "evaluation-state") == ["indeterminate"]
    oar.validate_ar(ar, REPO)
    assert ar["assessment-results"]["metadata"]["oscal-version"] == "1.1.3"


def test_cada_assertion_vira_observation_TEST_com_proveniencia():
    ar, _ = run()
    obs = ar["assessment-results"]["results"][0]["observations"]
    pse = [o for o in obs if o["methods"] == ["TEST"]]
    assert len(pse) == 58
    o = next(o for o in pse if o["title"] == "pse-suite P-04")
    names = {p["name"]: p["value"] for p in o["props"]}
    assert names["origin.suite-version"] == "0.21.0" and names["origin.suite-commit"] == MANIFEST["commit"]
    assert names["origin.catalog-hash"] == MANIFEST["catalog_hash"] and names["assertion-id"] == "P-04"
    assert names["subject.commit"] == "a" * 40 and "bundle.canonical-hash" in names
    assert o["collected"] == EXEC
    assert o["origins"][0]["actors"][0]["type"] == "tool"


def test_saida_deterministica():
    a = json.dumps(run()[0], sort_keys=True)
    b = json.dumps(run()[0], sort_keys=True)
    assert a == b


def test_item_de_perfil_nunca_satisfied_mesmo_com_tudo_passed():
    ar, _ = run()
    pf = [f for f in ar["assessment-results"]["results"][0]["findings"] if pv(f, "kind") == ["profile-item"]]
    assert len(pf) > 100
    for f in pf:
        assert f["target"]["status"]["state"] == "not-satisfied"
        assert pv(f, "requires-human-review") == ["true"] and pv(f, "coverage") == ["technical-partial"]
    assert any(pv(f, "evaluation-state") == ["technical-evidence-supports-pending-human-review"] for f in pf)


def test_estados_parcial_e_indeterminado_sao_explicitos():
    # P-04 skipped: o controle ainda tem 3 passed + projeto passed -> parcial
    ar, _ = run(bundle({"P-04": "skipped"}))
    f = finding(ar, "CTRL-INV-001")
    assert pv(f, "evaluation-state") == ["partially_satisfied"] and f["target"]["status"]["state"] == "not-satisfied"
    assert f["target"]["status"]["reason"] == "other"
    # CTRL-FIN-001 só tem S-07: skipped -> nada passou, nada falhou -> indeterminado
    ar, _ = run(bundle({"S-07": "skipped"}))
    assert pv(finding(ar, "CTRL-FIN-001"), "evaluation-state") == ["indeterminate"]
    # errored e not_assessed idem
    ar, _ = run(bundle({"S-07": "errored"}))
    assert pv(finding(ar, "CTRL-FIN-001"), "evaluation-state") == ["indeterminate"]
    ar, _ = run(bundle({"S-14": "not_assessed"}))
    assert pv(finding(ar, "CTRL-DEV-001"), "evaluation-state") == ["indeterminate"]


def test_failed_domina_e_reason_fail():
    ar, _ = run(bundle({"S-07": "failed"}))
    f = finding(ar, "CTRL-FIN-001")
    assert pv(f, "evaluation-state") == ["not_satisfied"] and f["target"]["status"]["reason"] == "fail"


def test_escopo_limitado_sobrevive_ate_o_item_de_perfil():
    laudo = {"alcance": {"alcance_parcial": [{"linguagem": "Rust", "arquivos": 3}],
                         "fora_de_alcance": [{"linguagem": "Go", "arquivos": 7}]},
             "checks_indeterminados": [{"id": "S-18", "motivo": "sem manifesto"}]}
    ar, _ = run(laudo=laudo)
    r = ar["assessment-results"]["results"][0]
    vals = {p["value"] for p in r["props"] if p["name"] == "scope-limitation"}
    assert {"auditado_parcial:Rust", "fora_de_alcance:Go", "indeterminado:S-18"} <= vals
    item = next(f for f in r["findings"] if pv(f, "kind") == ["profile-item"])
    assert {"auditado_parcial:Rust", "fora_de_alcance:Go"} <= set(pv(item, "scope-limitation"))


# ------------------------------------------------------------ mutação (o gate morde)
@pytest.mark.parametrize("cid,drop", [("CTRL-INV-001", {"P-04"}), ("CTRL-INV-001", {"E-08"}), ("CTRL-FIN-001", {"S-07"}),
                                      ("CTRL-APP-001", {"S-19"}), ("CTRL-DEV-001", {"S-14"})])
def test_mutacao_remover_assertion_obrigatoria_vira_not_satisfied(cid, drop):
    ar, _ = run(bundle(drop=drop))
    f = finding(ar, cid)
    assert f["target"]["status"]["state"] == "not-satisfied"
    assert pv(f, "evaluation-state") != ["satisfied"]


def test_mutacao_remover_artefato_de_projeto_vira_not_satisfied():
    ar, _ = run(pe=project_ev(drop={"privacy/ropa.yaml"}))
    f = finding(ar, "CTRL-INV-001")
    assert f["target"]["status"]["state"] == "not-satisfied" and pv(f, "evaluation-state") == ["partially_satisfied"]
    assert any("privacy/ropa.yaml=missing" in v for v in pv(f, "evidence"))
    ar, _ = run(pe={"project_evidence": []})
    assert finding(ar, "CTRL-INV-001")["target"]["status"]["state"] == "not-satisfied"
    ar, _ = run(pe=None)
    assert finding(ar, "CTRL-INV-001")["target"]["status"]["state"] == "not-satisfied"


def test_mutacao_artefato_com_validador_errado_ou_status_ruim():
    pe = project_ev()
    next(e for e in pe["project_evidence"] if e["artifact"] == "privacy/ropa.yaml")["validator"] = "outro_validador"
    ar, _ = run(pe=pe)
    assert sum(1 for f in ar["assessment-results"]["results"][0]["findings"]
               if pv(f, "kind") == ["common-control"] and f["target"]["status"]["state"] == "satisfied") == 18
    ar, _ = run(pe=project_ev(status={"privacy/dpa-register.yaml": "skipped"}))
    assert finding(ar, "CTRL-TPR-001")["target"]["status"]["state"] == "not-satisfied"


def test_mutacao_evidencia_vencida_nao_satisfaz():
    old = bundle()
    for a in old["evidence_bundle"]["assertions"]:
        a["executed_at"] = "2026-01-01T00:00:00Z"
    old["evidence_bundle"]["integrity"]["canonical_hash"] = ce.compute_canonical_hash(old)
    ar, _ = run(old)
    f = finding(ar, "CTRL-FIN-001")
    assert f["target"]["status"]["state"] == "not-satisfied"
    assert any("S-07=expired" in v for v in pv(f, "evidence"))


def test_mutacao_assertion_planejada_nao_satisfaz_controle():
    ar, _ = run()
    assert any("PSE-DEP-INVENTORY-MATCH=planned_not_emitted" in v for v in pv(finding(ar, "CTRL-DEP-001"), "evidence"))


# ------------------------------------------------------------ bloqueio
def _tampered():
    b = bundle()
    b["evidence_bundle"]["assertions"][0]["status"] = "failed"  # adultera sem recomputar o hash
    return b


@pytest.mark.parametrize("make", [
    _tampered,
    lambda: bundle(suite_version="0.22.0"),
    lambda: bundle(suite_commit="f" * 40),
    lambda: bundle(catalog_hash="sha256:" + "0" * 64),
    lambda: {"evidence_bundle": {"schema_version": "x"}},
])
def test_bundle_com_problema_bloqueia_todos_os_controles(make):
    ar, blocked = run(make())
    assert blocked is True
    r = ar["assessment-results"]["results"][0]
    assert "observations" not in [k for k in r if k == "observations"] or not any(o["methods"] == ["TEST"] for o in r.get("observations", []))
    for f in r["findings"]:
        if pv(f, "kind") == ["common-control"]:
            assert pv(f, "evaluation-state") == ["blocked"] and f["target"]["status"]["state"] == "not-satisfied"
            assert pv(f, "block-reason")


def test_conteudo_sensivel_no_bundle_falha_fechado():
    b = bundle({"S-07": "skipped"})
    b["evidence_bundle"]["assertions"][[a["id"] for a in b["evidence_bundle"]["assertions"]].index("S-07")]["reason"] = "vazou " + "AK" + "IA" + "ABCDEFGH12345678"
    b["evidence_bundle"]["integrity"]["canonical_hash"] = ce.compute_canonical_hash(b)
    with pytest.raises(oar.ArError):
        run(b)


def test_ar_invalido_e_rejeitado_pelo_esquema_oscal():
    ar, _ = run()
    for mut in (lambda d: d["assessment-results"].pop("import-ap"),
                lambda d: d["assessment-results"]["results"][0]["findings"][0]["target"]["status"].update(state="partial"),
                lambda d: d["assessment-results"]["metadata"].pop("oscal-version"),
                lambda d: d["assessment-results"]["results"][0]["observations"][0].update(methods=[])):
        m = copy.deepcopy(ar)
        mut(m)
        with pytest.raises(oar.ArError):
            oar.validate_ar(m, REPO)


# ------------------------------------------------------------ CLI / vendor
def test_cli_exit_codes(tmp_path):
    (tmp_path / "b.json").write_text(json.dumps(bundle()), encoding="utf-8")
    (tmp_path / "p.yaml").write_text(yaml.safe_dump(project_ev()), encoding="utf-8")
    out = tmp_path / "ar.json"
    args = ["--bundle", str(tmp_path / "b.json"), "--project-evidence", str(tmp_path / "p.yaml"),
            "--now-utc", "2026-12-02T12:00:00Z", "--output", str(out)]
    assert oar.main(args) == 0 and json.loads(out.read_text())["assessment-results"]["metadata"]["oscal-version"] == "1.1.3"
    (tmp_path / "b2.json").write_text(json.dumps(_tampered()), encoding="utf-8")
    args[1] = str(tmp_path / "b2.json")
    assert oar.main(args) == 1  # gerado, bundle bloqueado
    assert oar.main(["--bundle", str(tmp_path / "nao.json"), "--now-utc", "2026-12-02T12:00:00Z", "--output", str(out)]) == 2
    assert oar.main(["--bundle", str(tmp_path / "b.json"), "--now-utc", "ontem", "--output", str(out)]) == 2


def test_esquema_oscal_vendorizado_integro():
    d = REPO / "schemas/vendor"
    esperado, nome = (d / "SHA256SUMS").read_text().split()
    assert hashlib.sha256((d / nome).read_bytes()).hexdigest() == esperado
    assert json.loads((d / nome).read_text())["$id"].endswith("1.1.3/oscal-ar-schema.json")
