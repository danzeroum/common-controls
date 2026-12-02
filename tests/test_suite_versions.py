"""Item 2 (ADR-007): o catálogo aceita uma LISTA explícita de versões verificadas da pse-suite."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml

import oscal_assessment_results as oar
import validate_suite_compatibility as vsc
from conftest import REPO
from test_oscal_ar import NOW, bundle, project_ev, pv

MAPPING = yaml.safe_load((REPO / "mappings/pse-suite.yaml").read_text(encoding="utf-8"))["suite_mapping"]


def man(v):
    return yaml.safe_load((REPO / f"suites/pse-suite/v{v}.yaml").read_text(encoding="utf-8"))["suite"]


def clone(tmp: Path) -> Path:
    for d in ("controls", "mappings", "suites", "schemas", "profiles"):
        shutil.copytree(REPO / d, tmp / d)
    shutil.copy(REPO / "catalog.yaml", tmp / "catalog.yaml")
    return tmp


def states(ar):
    return {pv(f, "control-id")[0]: pv(f, "evaluation-state")[0] for f in ar["assessment-results"]["results"][0]["findings"]
            if pv(f, "kind") == ["common-control"]}


# ------------------------------------------------------------ positivo
def test_lista_de_versoes_aceitas_e_o_manifesto_de_cada_uma():
    assert MAPPING["accepted_suite_versions"] == ["0.21.0", "0.22.0", "0.22.1"] and MAPPING["suite_version"] == "0.22.1"
    base = man("0.21.0")
    for v in MAPPING["accepted_suite_versions"]:
        m = man(v)
        assert m["version"] == v and len(m["commit"]) == 40 and m["release_verified"] is True
        assert m["catalog_hash"] == base["catalog_hash"] and m["capabilities"] == base["capabilities"]
    assert man("0.22.0")["commit"] == "a98220b8ca6ff94edf32d74a52971f87235f4ec5"


@pytest.mark.parametrize("v", ["0.21.0", "0.22.0", "0.22.1"])
def test_bundle_de_versao_aceita_nao_sai_bloqueado(v):
    m = man(v)
    ar, blocked = oar.build(REPO, bundle(suite_version=v, suite_commit=m["commit"]), NOW, project_ev(), None)
    assert blocked is False
    assert "blocked" not in set(states(ar).values())


def test_bundle_real_0_22_1_congelado_nao_sai_bloqueado():
    doc = json.loads((REPO / "tests/fixtures/pse-0.22.1/bundle.json").read_text(encoding="utf-8"))
    laudo = json.loads((REPO / "tests/fixtures/pse-0.22.1/laudo-consumidor-ruim.json").read_text(encoding="utf-8"))
    ar, blocked = oar.build(REPO, doc, NOW, project_ev(), laudo)
    assert blocked is False
    st = states(ar)
    assert "blocked" not in st.values() and len(st) == 20
    assert st["CTRL-LOG-001"] == "not_satisfied"  # P-01 falhou no consumidor_ruim: o estado real, não "blocked"


def test_validador_real_fecha():
    assert vsc.validate_directory(REPO)[0] == 0


# ------------------------------------------------------------ negativo + mutação
@pytest.mark.parametrize("v,commit", [("0.22.2", "f" * 40), ("0.3.0", "6dad2fd7ce93262e7f5aa449fafbc3891dfbf038"), ("1.0.0", "a" * 40)])
def test_versao_nao_listada_continua_bloqueada(v, commit):
    ar, blocked = oar.build(REPO, bundle(suite_version=v, suite_commit=commit), NOW, project_ev(), None)
    assert blocked is True
    assert set(states(ar).values()) == {"blocked"}


def test_versao_listada_com_commit_diferente_do_fixado_e_bloqueada():
    ar, blocked = oar.build(REPO, bundle(suite_version="0.22.1", suite_commit="f" * 40), NOW, project_ev(), None)
    assert blocked is True


def test_mutacao_remover_versao_da_lista_bloqueia_o_bundle(tmp_path):
    repo = clone(tmp_path)
    p = repo / "mappings/pse-suite.yaml"
    p.write_text(p.read_text(encoding="utf-8").replace('["0.21.0", "0.22.0", "0.22.1"]', '["0.21.0", "0.22.1"]'), encoding="utf-8")
    m = man("0.22.0")
    ar, blocked = oar.build(repo, bundle(suite_version="0.22.0", suite_commit=m["commit"]), NOW, project_ev(), None)
    assert blocked is True


def _edit(path, old, new):
    t = path.read_text(encoding="utf-8")
    assert old in t, old
    path.write_text(t.replace(old, new, 1), encoding="utf-8")


def _codes(repo):
    return {f.code for f in vsc.validate_directory(repo)[1]}


def test_mutacao_versao_aceita_sem_manifesto(tmp_path):
    repo = clone(tmp_path)
    (repo / "suites/pse-suite/v0.22.0.yaml").unlink()
    assert "ACCEPTED-VERSION-MANIFEST-MISSING" in _codes(repo)


def test_mutacao_versao_aceita_nao_verificada(tmp_path):
    repo = clone(tmp_path)
    _edit(repo / "suites/pse-suite/v0.22.0.yaml", "\n  release_verified: true\n", "\n  release_verified: false\n")
    assert "ACCEPTED-VERSION-NOT-VERIFIED" in _codes(repo)


def test_mutacao_versao_aceita_perde_uma_capability(tmp_path):
    repo = clone(tmp_path)
    _edit(repo / "suites/pse-suite/v0.22.0.yaml", "    - {id: S-14, kind: check, status: implemented, capability: security.prod-dump-restore}\n", "")
    assert "ACCEPTED-VERSION-CAPABILITY-DRIFT" in _codes(repo)


def test_mutacao_capability_renomeada_numa_versao_aceita(tmp_path):
    repo = clone(tmp_path)
    _edit(repo / "suites/pse-suite/v0.22.1.yaml", "capability: security.prod-dump-restore}", "capability: security.outra-coisa}")
    assert "ACCEPTED-VERSION-CAPABILITY-DRIFT" in _codes(repo)


def test_mutacao_versao_corrente_fora_da_lista(tmp_path):
    repo = clone(tmp_path)
    _edit(repo / "mappings/pse-suite.yaml", '["0.21.0", "0.22.0", "0.22.1"]', '["0.21.0", "0.22.0"]')
    assert "ACCEPTED-VERSIONS-WITHOUT-PRIMARY" in _codes(repo)
