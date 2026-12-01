"""Fase 6: conector piloto CISO Assistant — SOMENTE dry-run. Positivo, negativo e mutação."""
from __future__ import annotations

import ast
import copy
import json
from pathlib import Path

import pytest

import ciso_assistant_connector as cac
import oscal_assessment_results as oar
from conftest import REPO
from test_oscal_ar import NOW, bundle, project_ev

SUBSET = json.loads((REPO / "ci/grc/ciso_assistant_api_subset.json").read_text(encoding="utf-8"))


def ar_bytes(b=None, pe="default"):
    pe = project_ev() if pe == "default" else pe
    ar, _ = oar.build(REPO, b or bundle(), NOW, pe, None)
    return ar, json.dumps(ar, sort_keys=True).encode()


def plan(**kw):
    ar, raw = ar_bytes(**kw)
    return cac.build_plan(ar, raw)


# ------------------------------------------------------------ positivo
def test_plano_confere_com_a_api_da_instancia():
    p = plan()
    assert p["mode"] == "dry-run" and p["writes_performed"] == 0
    assert cac.check_against_api(p) == []
    posts = [r for r in p["requests"] if r["method"] == "POST"]
    assert len(posts) == 60  # 20 controles x (applied control, evidência, revisão)
    assert {r["path"] for r in p["requests"]} == {"/api/folders/", "/api/applied-controls/", "/api/evidences/", "/api/evidence-revisions/"}
    assert p["api_checked_against"]["api_version"] == "v4.3.5" and p["api_checked_against"]["image_digest"].startswith("sha256:")


def test_nunca_declara_controle_ativo_nem_aprova_evidencia():
    p = plan()
    for r in p["requests"]:
        b = r.get("body") or {}
        if r["path"] == "/api/applied-controls/":
            assert "status" not in b  # o estado técnico vai na descrição, não no status do controle
            assert "revisão humana" in b["description"] and "não é conformidade" in b["description"]
        if r["path"] == "/api/evidences/":
            assert b["status"] == "in_review"
        if r["path"] == "/api/evidence-revisions/":
            assert b["review_status"] == "pending"
    reqs = json.dumps(p["requests"])
    assert "approved" not in reqs and '"active"' not in reqs


def test_estados_parcial_indeterminado_e_bloqueado_sobrevivem_ao_plano():
    p = plan(b=bundle({"P-04": "skipped", "S-07": "skipped"}))
    d = {r["body"]["ref_id"]: r["body"]["description"] for r in p["requests"] if r["path"] == "/api/applied-controls/"}
    assert "partially_satisfied" in d["CTRL-INV-001"] and "indeterminate" in d["CTRL-FIN-001"]
    assert "satisfied;" not in d["CTRL-INV-001"].replace("partially_satisfied", "")
    ar, blocked = oar.build(REPO, {"evidence_bundle": {"schema_version": "x"}}, NOW, project_ev(), None)
    assert blocked
    pb = cac.build_plan(ar, json.dumps(ar).encode())
    acs = [r for r in pb["requests"] if r["path"] == "/api/applied-controls/"]
    assert len(acs) == 20 and all("blocked" in r["body"]["description"] for r in acs)
    assert pb["source"]["bundle_blocked"] == "true"


def test_itens_de_perfil_nao_sao_escritos_ficam_adiados():
    p = plan()
    assert p["deferred_profile_items"]["count"] > 100
    assert all("NÃO escrito" in i["action"] for i in p["deferred_profile_items"]["items"])
    assert not any(r["path"] == "/api/requirement-assessments/" for r in p["requests"])


def test_plano_deterministico():
    assert json.dumps(plan(), sort_keys=True) == json.dumps(plan(), sort_keys=True)


# ------------------------------------------------------------ sem rede / sem credencial
def test_modulo_sem_codigo_de_rede_nem_credencial():
    src = (REPO / "ci/ciso_assistant_connector.py").read_text(encoding="utf-8")
    mods = {n.module.split(".")[0] if isinstance(n, ast.ImportFrom) else a.name.split(".")[0]
            for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.Import, ast.ImportFrom))
            for a in (n.names if isinstance(n, ast.Import) else [n])}
    assert not mods & {"requests", "urllib", "http", "socket", "httpx", "aiohttp", "ssl", "os"}, mods
    plan_txt = json.dumps(plan())
    assert "Authorization" not in plan_txt and "Token " not in plan_txt


def test_cli_exige_dry_run_e_nao_escreve(tmp_path):
    ar, raw = ar_bytes()
    (tmp_path / "ar.json").write_bytes(raw)
    out = tmp_path / "plan.json"
    assert cac.main(["--ar", str(tmp_path / "ar.json"), "--output", str(out)]) == 2 and not out.exists()
    assert cac.main(["--dry-run", "--ar", str(tmp_path / "ar.json"), "--output", str(out)]) == 0
    assert json.loads(out.read_text())["writes_performed"] == 0


def test_cli_ar_invalido_e_recusado(tmp_path):
    ar, _ = ar_bytes()
    del ar["assessment-results"]["import-ap"]
    (tmp_path / "ar.json").write_text(json.dumps(ar), encoding="utf-8")
    assert cac.main(["--dry-run", "--ar", str(tmp_path / "ar.json"), "--output", str(tmp_path / "p.json")]) == 2
    assert cac.main(["--dry-run", "--ar", str(tmp_path / "nao.json"), "--output", str(tmp_path / "p.json")]) == 2


# ------------------------------------------------------------ mutação: o conferidor morde
def _mut(fn):
    p = copy.deepcopy(plan())
    fn(p)
    return cac.check_against_api(p)


def _first(p, path):
    return next(r for r in p["requests"] if r["path"] == path)


@pytest.mark.parametrize("fn,trecho", [
    (lambda p: _first(p, "/api/applied-controls/")["body"].update(campo_inventado="x"), "não existe no schema"),
    (lambda p: _first(p, "/api/evidences/")["body"].update(status="approved"), "proibido"),
    (lambda p: _first(p, "/api/evidences/")["body"].update(status="aprovada"), "fora do enum"),
    (lambda p: _first(p, "/api/applied-controls/")["body"].update(status="active"), "proibido"),
    (lambda p: _first(p, "/api/evidence-revisions/")["body"].update(review_status="approved"), "proibido"),
    (lambda p: _first(p, "/api/evidences/").update(path="/api/inexistente/"), "não existe na API"),
    (lambda p: _first(p, "/api/folders/").update(method="DELETE"), "não existe na API"),
    (lambda p: _first(p, "/api/evidences/")["body"].update(applied_controls=["${ac:CTRL-ZZZ-999}"]), "sem produtor"),
])
def test_mutacao_plano_fora_da_api_ou_inseguro_e_reprovado(fn, trecho):
    probs = _mut(fn)
    assert probs and any(trecho in x for x in probs), probs


def test_build_plan_recusa_plano_que_nao_confere(monkeypatch):
    ar, raw = ar_bytes()
    monkeypatch.setattr(cac, "check_against_api", lambda plan, subset=None: ["falha simulada"])
    with pytest.raises(cac.PlanError):
        cac.build_plan(ar, raw)


def test_subconjunto_da_api_tem_proveniencia_e_os_endpoints_usados():
    assert SUBSET["_provenance"]["api_version"] == "v4.3.5"
    for path in ("/api/applied-controls/", "/api/evidences/", "/api/evidence-revisions/", "/api/folders/"):
        assert "post" in SUBSET["paths"][path] or "get" in SUBSET["paths"][path]
    assert set(SUBSET["schemas"]["EvidenceWriteStatusEnum"]["enum"]) >= {"in_review", "approved"}
