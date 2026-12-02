"""Fase 3: 19 controles comuns sobre a pse-suite 0.21.0 (58 checks).

Positivo (o catálogo real fecha), negativo e mutação (cada gate morde).
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml

import generate_control_coverage as gcc
import validate_catalog as vc
import validate_suite_compatibility as vsc
from conftest import REPO

CATALOG = yaml.safe_load((REPO / "catalog.yaml").read_text(encoding="utf-8"))["catalog"]
MANIFEST = yaml.safe_load((REPO / "suites/pse-suite/v0.21.0.yaml").read_text(encoding="utf-8"))["suite"]
MAPPING = yaml.safe_load((REPO / "mappings/pse-suite.yaml").read_text(encoding="utf-8"))["suite_mapping"]

PSE_CTRL_IDS = [c["id"] for c in CATALOG["controls"] if c["id"] != "CTRL-DEP-001"]


def _controls():
    return {c["id"]: yaml.safe_load((REPO / c["path"]).read_text(encoding="utf-8"))["control"]
            for c in CATALOG["controls"]}


def _clone(tmp_path: Path) -> Path:
    for d in ("controls", "mappings", "suites", "schemas"):
        shutil.copytree(REPO / d, tmp_path / d)
    shutil.copy(REPO / "catalog.yaml", tmp_path / "catalog.yaml")
    return tmp_path


def _edit(path: Path, old: str, new: str):
    t = path.read_text(encoding="utf-8")
    assert old in t, old
    path.write_text(t.replace(old, new, 1), encoding="utf-8")


# ------------------------------------------------------------- positivo
def test_manifesto_021_tem_58_capabilities_unicas_e_commit_fixado():
    caps = MANIFEST["capabilities"]
    assert MANIFEST["version"] == "0.21.0" and len(caps) == 58
    assert len({c["capability"] for c in caps}) == 58
    assert len(MANIFEST["commit"]) == 40
    assert MANIFEST["catalog_hash"].startswith("sha256:")


def test_manifesto_v030_permanece_como_historico():
    old = yaml.safe_load((REPO / "suites/pse-suite/v0.3.0.yaml").read_text(encoding="utf-8"))["suite"]
    assert old["version"] == "0.3.0" and len(old["capabilities"]) == 30


def test_19_controles_novos_mais_dep():
    assert len(PSE_CTRL_IDS) == 19
    assert len(CATALOG["controls"]) == 20


def test_cada_check_esta_em_exatamente_um_controle():
    usados = []
    for cid, c in _controls().items():
        usados += [i["assertion"] for i in c["required_evidence"]["all_of"] if "assertion" in i]
    checks = [c["id"] for c in MANIFEST["capabilities"]]
    pse_usados = [u for u in usados if u in checks]
    assert sorted(pse_usados) == sorted(checks)  # 58, sem repetição, sem falta


def test_controle_active_so_com_assertions_implemented():
    lifecycle = {a["id"]: a["lifecycle"] for a in MAPPING["assertions"]}
    for cid, c in _controls().items():
        asserts = [i["assertion"] for i in c["required_evidence"]["all_of"] if "assertion" in i]
        todas_impl = all(lifecycle[a] == "implemented" for a in asserts)
        assert (c["lifecycle"] == "active") == todas_impl, cid
    assert _controls()["CTRL-DEP-001"]["lifecycle"] == "planned"


def test_so_passed_satisfaz_e_politica_fecha():
    for cid, c in _controls().items():
        assert all(i["expected_status"] == "passed" for i in c["required_evidence"]["all_of"])
        assert set(c["evaluation"].values()) == {"not_satisfied"}, cid


def test_evidencia_organizacional_vem_do_projeto():
    c = _controls()
    esperado = {"CTRL-INV-001": "privacy/ropa.yaml", "CTRL-BAS-001": "privacy/legal-basis-opinion.yaml",
                "CTRL-CON-001": "privacy/consent-notice.yaml", "CTRL-RET-001": "privacy/retention-schedule.yaml",
                "CTRL-CRY-001": "security/key-management-policy.yaml", "CTRL-ACC-001": "security/access-review.yaml",
                "CTRL-TPR-001": "privacy/dpa-register.yaml", "CTRL-XFR-001": "privacy/international-transfer-basis.yaml",
                "CTRL-TIT-001": "privacy/data-subject-procedure.yaml", "CTRL-AIE-001": "ai/impact-assessment.yaml",
                "CTRL-AIS-001": "ai/ai-use-policy.yaml"}
    for cid, art in esperado.items():
        proj = [i for i in c[cid]["required_evidence"]["all_of"] if i["source"] == "project"]
        assert [i["artifact"] for i in proj] == [art], cid
        assert proj[0]["validator"]
    for cid in set(PSE_CTRL_IDS) - set(esperado):
        assert all(i["source"] == "pse-suite" for i in c[cid]["required_evidence"]["all_of"]), cid


def test_catalogo_e_compatibilidade_reais_fecham():
    code, f = vc.validate_directory(REPO)
    assert code == 0, [str(x) for x in f]
    code, f = vsc.validate_directory(REPO)
    assert code == 0, [str(x) for x in f]


def test_relatorio_nomeia_checks_sem_controle():
    docs = _controls()
    docs = {k: {"control": v} for k, v in docs.items()}
    info = {a["id"]: {"lifecycle": a["lifecycle"]} for a in MAPPING["assertions"]}
    usado, sem = gcc.checks_por_controle(docs, info)
    assert sem == []  # os 58 estão cobertos; PSE-DEP-* é planned, não conta


# -------------------------------------------------------------- mutação
def test_mutacao_remover_check_de_controle_deixa_check_sem_controle(tmp_path):
    repo = _clone(tmp_path)
    _edit(repo / "controls/data-minimization.yaml",
          "      - source: pse-suite\n        assertion: P-05\n        expected_status: passed\n        freshness_days: 30\n", "")
    docs = {}
    for c in yaml.safe_load((repo / "catalog.yaml").read_text())["catalog"]["controls"]:
        docs[c["id"]] = yaml.safe_load((repo / c["path"]).read_text())
    info = {a["id"]: {"lifecycle": a["lifecycle"]} for a in MAPPING["assertions"]}
    _, sem = gcc.checks_por_controle(docs, info)
    assert sem == ["P-05"]


def test_mutacao_assertion_planejada_em_controle_active_reprova(tmp_path):
    repo = _clone(tmp_path)
    _edit(repo / "mappings/pse-suite.yaml",
          "    - id: P-04\n      capability: privacy.data-catalog-liveness\n"
          , "    - id: P-04\n      capability: privacy.data-catalog-liveness\n")
    # rebaixa P-04 para planned (exige requires_adapter e blocking false)
    t = (repo / "mappings/pse-suite.yaml").read_text(encoding="utf-8")
    i = t.index("    - id: P-04\n")
    j = t.index("    - id: ", i + 10)
    bloco = t[i:j].replace("lifecycle: implemented", "lifecycle: planned").replace(
        "blocking_eligible: true",
        "blocking_eligible: false\n      requires_adapter:\n        source_schema: laudo-pse-1.0\n        target_contract: evidence-bundle/v1")
    (repo / "mappings/pse-suite.yaml").write_text(t[:i] + bloco + t[j:], encoding="utf-8")
    code, f = vsc.validate_directory(repo)
    assert code != 0
    assert any(x.code == "ACTIVE-CONTROL-DEPENDS-ON-PLANNED" for x in f)


def test_mutacao_status_inseguro_em_evidencia_reprova(tmp_path):
    repo = _clone(tmp_path)
    _edit(repo / "controls/real-anonymization-pseudonymization.yaml",
          "assertion: P-09\n        expected_status: passed", "assertion: P-09\n        expected_status: skipped")
    code, f = vc.validate_directory(repo)
    assert code != 0


def test_mutacao_assertion_fora_do_manifesto_reprova(tmp_path):
    repo = _clone(tmp_path)
    _edit(repo / "suites/pse-suite/v0.22.1.yaml",
          "    - {id: S-14, kind: check, status: implemented, capability: security.prod-dump-restore}\n", "")
    code, f = vsc.validate_directory(repo)
    assert code != 0
    assert any(x.code == "ASSERTION-NOT-IN-MANIFEST" for x in f)


def test_mutacao_controle_sem_politica_de_falha_fechada_reprova(tmp_path):
    repo = _clone(tmp_path)
    _edit(repo / "controls/secure-ai.yaml", "skipped_evidence: not_satisfied", "skipped_evidence: satisfied")
    code, f = vc.validate_directory(repo)
    assert code != 0


def test_mutacao_manifesto_nao_verificado_reprova(tmp_path):
    repo = _clone(tmp_path)
    _edit(repo / "suites/pse-suite/v0.22.1.yaml", "\n  release_verified: true\n", "\n  release_verified: false\n")
    code, f = vsc.validate_directory(repo)
    assert code != 0
