"""Fase 4: perfis de tradução. Positivo, negativo e mutação para cada gate.

Invariantes: coverage só technical-partial|none; revisão humana sempre; estados inseguros
(errored/skipped/not_assessed/AUDITADO PARCIAL/FORA DE ALCANCE) declarados no perfil; sem texto de norma.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest
import yaml

import generate_profile_coverage as gpc
import generate_profiles as gp
import validate_profiles as vp
from conftest import REPO

PROFILES = ["iso-27001-2022", "iso-27701-2025", "nist-privacy-framework-1.0", "nist-csf-2.0", "owasp", "lgpd"]


def load(pid, repo=REPO):
    return yaml.safe_load((repo / "profiles" / f"{pid}.yaml").read_text(encoding="utf-8"))["profile"]


def clone(tmp_path: Path) -> Path:
    for d in ("controls", "profiles", "schemas"):
        shutil.copytree(REPO / d, tmp_path / d)
    shutil.copy(REPO / "catalog.yaml", tmp_path / "catalog.yaml")
    return tmp_path


def rewrite(repo: Path, pid: str, fn):
    p = repo / "profiles" / f"{pid}.yaml"
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    fn(doc["profile"])
    p.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")


# ------------------------------------------------------------ positivo
def test_perfis_reais_validam_e_estao_em_dia():
    code, f = vp.validate_directory(REPO)
    assert code == 0, [str(x) for x in f]
    assert gp.build(REPO) == {f"{p}.yaml": (REPO / "profiles" / f"{p}.yaml").read_text(encoding="utf-8") for p in PROFILES}
    assert gpc.render(REPO) == (REPO / "docs/generated/profile-coverage.md").read_text(encoding="utf-8")


def test_contagens_do_iso_27701_2025_batem_com_o_analista():
    p = load("iso-27701-2025")
    t = [i for i in p["items"] if i["coverage"] == "technical-partial"]
    por = lambda s: sum(1 for i in t if i["id"].startswith(s + "."))
    assert len(t) == 38 and (por("A.1"), por("A.2"), por("A.3")) == (26, 0, 12)
    assert p["universe"]["sections"] == {"A.1": 31, "A.2": 18, "A.3": 29} and p["universe"]["size"] == 78
    assert p["universe"]["enumerated"] is False  # buraco honesto: universo não fornecido
    assert all(i["title"] is None for i in p["items"])  # títulos não verificados não são inventados


def test_iso_27001_enumera_93_e_nomeia_os_sem_evidencia():
    p = load("iso-27001-2022")
    assert len(p["items"]) == 93
    none = [i["id"] for i in p["items"] if i["coverage"] == "none"]
    assert len(none) == 61 and "6.1" in none and "7.1" in none
    assert "5.34" not in none
    md = (REPO / "docs/generated/profile-coverage.md").read_text(encoding="utf-8")
    assert "`6.1` " in md and "Sem evidência técnica (nominal)" in md


def test_todo_vinculo_e_parcial_e_com_revisao_humana():
    for pid in PROFILES:
        p = load(pid)
        assert p["assessment_policy"]["max_coverage"] == "technical-partial"
        for i in p["items"]:
            assert i["coverage"] in ("technical-partial", "none")
            assert i["requires_human_review"] is True
            assert (i["coverage"] == "none") == (not i["common_controls"] and not i["via_checks"])


def test_estados_inseguros_declarados_no_perfil():
    for pid in PROFILES:
        st = load(pid)["assessment_policy"]["states_carried_unchanged"]
        assert {"errored", "skipped", "not_assessed", "auditado_parcial", "fora_de_alcance"} <= set(st)
        assert load(pid)["assessment_policy"]["satisfying_status"] == ["passed"]


def test_todo_check_alcanca_algum_item_ou_e_declarado_none():
    """58 checks: cada um mapeia a ao menos um item em ISO 27001 ou LGPD/OWASP (sem check órfão)."""
    vias = set()
    for pid in PROFILES:
        for i in load(pid)["items"]:
            vias |= set(i["via_checks"])
    assert len(vias) == 58


def test_sem_percentual_de_conformidade_no_relatorio():
    md = (REPO / "docs/generated/profile-coverage.md").read_text(encoding="utf-8")
    assert "%" not in md
    assert re.search(r"não é conformidade", md)


def test_owasp_so_com_citacoes_explicitas_do_catalogo():
    t = {i["id"]: i["via_checks"] for i in load("owasp")["items"] if i["coverage"] == "technical-partial"}
    assert t == {"API1": ["S-01"], "API4": ["S-02"], "A07": ["S-09"], "A05": ["S-17"], "LLM01": ["S-10"], "LLM02": ["S-11"]}


def test_titulos_curtos_sem_texto_de_norma():
    for pid in PROFILES:
        for i in load(pid)["items"]:
            assert i["title"] is None or len(i["title"]) <= 80


# ------------------------------------------------------------ negativo + mutação
def _codes(repo):
    return {f.code for f in vp.validate_directory(repo)[1]}


@pytest.mark.parametrize("mut,codigo", [
    (lambda p: p["items"][0].update(coverage="satisfied"), "SCHEMA-VIOLATION"),
    (lambda p: p["items"][0].update(coverage="full"), "SCHEMA-VIOLATION"),
    (lambda p: p["items"][0].update(requires_human_review=False), "SCHEMA-VIOLATION"),
    (lambda p: p["assessment_policy"].update(max_coverage="full"), "SCHEMA-VIOLATION"),
    (lambda p: p["assessment_policy"]["states_carried_unchanged"].remove("fora_de_alcance"), "SCHEMA-VIOLATION"),
    (lambda p: p["assessment_policy"]["states_carried_unchanged"].remove("auditado_parcial"), "SCHEMA-VIOLATION"),
    (lambda p: p["assessment_policy"].update(satisfying_status=["passed", "skipped"]), "SCHEMA-VIOLATION"),
    (lambda p: p["items"][0].update(title="x" * 200), "SCHEMA-VIOLATION"),
])
def test_mutacao_overclaim_e_reprovado(tmp_path, mut, codigo):
    repo = clone(tmp_path)
    rewrite(repo, "iso-27001-2022", mut)
    assert codigo in _codes(repo)


def _first(p, cov):
    return next(i for i in p["items"] if i["coverage"] == cov)


def test_mutacao_controle_inexistente(tmp_path):
    repo = clone(tmp_path)
    rewrite(repo, "iso-27001-2022", lambda p: _first(p, "technical-partial")["common_controls"].append("CTRL-ZZZ-999"))
    assert "PROFILE-UNKNOWN-CONTROL" in _codes(repo)


def test_mutacao_parcial_sem_controle(tmp_path):
    repo = clone(tmp_path)
    def m(p):
        i = _first(p, "technical-partial"); i["common_controls"] = []; i["via_checks"] = []
    rewrite(repo, "iso-27001-2022", m)
    assert "PROFILE-PARTIAL-WITHOUT-CONTROL" in _codes(repo)


def test_mutacao_none_com_controle(tmp_path):
    repo = clone(tmp_path)
    rewrite(repo, "iso-27001-2022", lambda p: _first(p, "none")["common_controls"].append("CTRL-INV-001"))
    assert "PROFILE-NONE-WITH-CONTROL" in _codes(repo)


def test_mutacao_check_que_nenhum_controle_exige(tmp_path):
    repo = clone(tmp_path)
    rewrite(repo, "iso-27001-2022", lambda p: _first(p, "technical-partial")["via_checks"].append("S-14"))
    assert "PROFILE-VIA-CHECK-NOT-IN-CONTROL" in _codes(repo)


def test_mutacao_controle_deixa_de_exigir_o_check(tmp_path):
    """Remover um check do controle faz o perfil apontar para evidência que não existe mais."""
    repo = clone(tmp_path)
    ctrl = repo / "controls/live-personal-data-inventory.yaml"
    t = ctrl.read_text(encoding="utf-8")
    ctrl.write_text(t.replace("      - source: pse-suite\n        assertion: S-12\n        expected_status: passed\n        freshness_days: 30\n", ""), encoding="utf-8")
    assert "PROFILE-VIA-CHECK-NOT-IN-CONTROL" in _codes(repo)


def test_mutacao_controle_planejado_nao_sustenta_vinculo(tmp_path):
    repo = clone(tmp_path)
    c = repo / "controls/data-minimization.yaml"
    c.write_text(c.read_text(encoding="utf-8").replace("lifecycle: active", "lifecycle: planned"), encoding="utf-8")
    assert "PROFILE-INACTIVE-CONTROL" in _codes(repo)


def test_mutacao_item_duplicado_e_fora_do_universo(tmp_path):
    repo = clone(tmp_path)
    rewrite(repo, "iso-27001-2022", lambda p: p["items"].append(dict(p["items"][0])))
    assert "PROFILE-DUPLICATE-ITEM" in _codes(repo)
    repo2 = clone(tmp_path / "b")
    def m(p):
        i = dict(_first(p, "none")); i["id"] = "9.99"; p["items"].append(i)
    rewrite(repo2, "iso-27001-2022", m)
    assert "PROFILE-ITEM-NOT-IN-UNIVERSE" in _codes(repo2)


def test_gerador_recusa_check_sem_controle(tmp_path):
    repo = clone(tmp_path)
    shutil.copytree(REPO / "profiles/_source", repo / "profiles/_source", dirs_exist_ok=True)
    c = repo / "controls/test-without-production-data.yaml"
    c.write_text(c.read_text(encoding="utf-8").replace("assertion: S-14", "assertion: PSE-DEP-INVENTORY-MATCH"), encoding="utf-8")
    with pytest.raises(gp.GenError):
        gp.build(repo)


def test_check_do_gerador_morde_quando_o_perfil_e_editado_a_mao(tmp_path):
    repo = clone(tmp_path)
    shutil.copytree(REPO / "profiles/_source", repo / "profiles/_source", dirs_exist_ok=True)
    rewrite(repo, "lgpd", lambda p: p["items"][0].update(title="editado à mão"))
    assert gp.build(repo)["lgpd.yaml"] != (repo / "profiles/lgpd.yaml").read_text(encoding="utf-8")
