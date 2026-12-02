"""ADR-009: evidência de projeto com schema, amarrada ao sujeito do bundle e com frescor.

Positivo, negativo e mutação. Invariantes:
  * documento versionado que casa com schema, hash e sujeito vale como o legado valia (binding=bound);
  * commit/repositório diferente do bundle, hash adulterado ou fora do schema RECUSAM a evidência de projeto
    inteira: nenhum controle que dependa dela fica satisfeito, e o AR diz por quê;
  * o legado continua aceito, mas marcado legacy-unbound — nunca bound;
  * freshness_days vale para source: project; sem collected_at a idade não é comprovável.
"""
from __future__ import annotations

import copy
import json

import jsonschema
import pytest

import canonical_evidence as ce
import oscal_assessment_results as oar
from conftest import REPO
from test_oscal_ar import NOW, EXEC, bundle, finding, project_ev, pv

SCHEMA = json.loads((REPO / "schemas/project-evidence.schema.json").read_text(encoding="utf-8"))


def versionado(commit="a" * 40, repository="danzeroum/project", **over) -> dict:
    doc = {"schema_version": "project-evidence/v0.1",
           "subject": {"repository": repository, "commit": commit},
           "project_evidence": project_ev()["project_evidence"], "integrity": {}}
    doc.update(over)
    doc["integrity"]["canonical_hash"] = ce.compute_project_evidence_hash(doc)
    return doc


def resumo(ar, nome):
    return [p["value"] for p in ar["assessment-results"]["results"][0]["props"] if p["name"] == nome]


def satisfeitos(ar):
    return sum(1 for f in ar["assessment-results"]["results"][0]["findings"]
               if pv(f, "kind") == ["common-control"] and f["target"]["status"]["state"] == "satisfied")


# ------------------------------------------------------------ positivo
def test_documento_versionado_valido_e_bound_e_avalia_como_o_legado():
    doc = versionado()
    jsonschema.Draft202012Validator(SCHEMA).validate(doc)
    ar, blocked = oar.build(REPO, bundle(), NOW, doc)
    legado, _ = oar.build(REPO, bundle(), NOW, project_ev())
    assert blocked is False
    assert resumo(ar, "project-evidence-binding") == ["bound"]
    assert satisfeitos(ar) == satisfeitos(legado) == 19
    oar.validate_ar(ar, REPO)


def test_legado_continua_aceito_mas_marcado_sem_amarracao():
    ar, _ = oar.build(REPO, bundle(), NOW, project_ev())
    assert resumo(ar, "project-evidence-binding") == ["legacy-unbound"]
    ar, _ = oar.build(REPO, bundle(), NOW, None)
    assert resumo(ar, "project-evidence-binding") == ["absent"]


# ------------------------------------------------------------ negativo / mutação
@pytest.mark.parametrize("doc, motivo", [
    (lambda: versionado(commit="c" * 40), "sujeito diferente"),
    (lambda: versionado(repository="outro/repo"), "sujeito diferente"),
])
def test_sujeito_diferente_do_bundle_recusa_a_evidencia_de_projeto(doc, motivo):
    ar, _ = oar.build(REPO, bundle(), NOW, doc())
    assert resumo(ar, "project-evidence-binding") == ["rejected"]
    assert any(motivo in v for v in resumo(ar, "project-evidence-rejected"))
    f = finding(ar, "CTRL-INV-001")
    assert f["target"]["status"]["state"] == "not-satisfied"
    assert any("privacy/ropa.yaml=rejected" in v for v in pv(f, "evidence"))
    assert satisfeitos(ar) < 19


def test_hash_adulterado_recusa():
    doc = versionado()
    doc["project_evidence"][0]["status"] = "passed" if doc["project_evidence"][0]["status"] != "passed" else "failed"
    ar, _ = oar.build(REPO, bundle(), NOW, doc)
    assert resumo(ar, "project-evidence-binding") == ["rejected"]
    assert any("hash" in v for v in resumo(ar, "project-evidence-rejected"))


@pytest.mark.parametrize("mutar", [
    lambda d: d["project_evidence"][0].update(status="ok"),
    lambda d: d["project_evidence"][0].pop("collected_at"),
    lambda d: d["project_evidence"][0].update(valor_do_campo="x"),
    lambda d: d["subject"].pop("commit"),
])
def test_fora_do_schema_recusa(mutar):
    doc = versionado()
    mutar(doc)
    doc["integrity"]["canonical_hash"] = ce.compute_project_evidence_hash(doc)
    ar, _ = oar.build(REPO, bundle(), NOW, doc)
    assert resumo(ar, "project-evidence-binding") == ["rejected"]
    assert any("schema" in v for v in resumo(ar, "project-evidence-rejected"))


def test_bundle_fora_do_contrato_nao_deixa_amarrar():
    ruim = bundle()
    del ruim["evidence_bundle"]["subject"]
    ar, blocked = oar.build(REPO, ruim, NOW, versionado())
    assert blocked is True
    assert resumo(ar, "project-evidence-binding") == ["rejected"]


# ------------------------------------------------------------ frescor (source: project)
def _controle(freshness=30):
    return {"lifecycle": "active", "required_evidence": {"all_of": [
        {"source": "project", "artifact": "security/access-review.yaml", "validator": "access_review_schema",
         "expected_status": "passed", "freshness_days": freshness}]}}


def _pe(collected_at):
    e = {"artifact": "security/access-review.yaml", "validator": "access_review_schema", "status": "passed"}
    if collected_at:
        e["collected_at"] = collected_at
    return {e["artifact"]: e}


@pytest.mark.parametrize("collected_at, esperado", [
    (EXEC, "passed"),                     # 2 h antes do NOW
    ("2026-10-01T00:00:00Z", "expired"),  # 62 dias > 30
    ("2026-12-10T00:00:00Z", "expired"),  # no futuro: idade negativa não é frescor
    (None, "expired"),                    # sem data, idade não comprovável
])
def test_freshness_days_vale_para_artefato_de_projeto(collected_at, esperado):
    ev = oar.evaluate_control(_controle(), {}, {}, _pe(collected_at), NOW)
    assert ev["items"][0]["status"] == esperado
    assert ev["state"] == ("satisfied" if esperado == "passed" else "indeterminate")


def test_sem_freshness_days_o_comportamento_antigo_nao_muda():
    ctrl = _controle()
    del ctrl["required_evidence"]["all_of"][0]["freshness_days"]
    ev = oar.evaluate_control(ctrl, {}, {}, _pe("2020-01-01T00:00:00Z"), NOW)
    assert ev["items"][0]["status"] == "passed"


def test_hash_do_projeto_segue_o_adr_002_na_raiz():
    doc = versionado()
    copia = copy.deepcopy(doc)
    copia["integrity"] = {}
    esperado = "sha256:" + __import__("hashlib").sha256(json.dumps(
        copia, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()).hexdigest()
    assert doc["integrity"]["canonical_hash"] == esperado
