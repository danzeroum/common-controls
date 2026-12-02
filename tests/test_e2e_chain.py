"""Item 3: a cadeia pse -> bundle -> OSCAL -> CISO dry-run. O job de CI roda `ci/e2e_chain.py` (não pulável);
aqui: testes sem rede do próprio executor + a cadeia completa quando a pse FIXADA está instalada."""
from __future__ import annotations

import json
from importlib import metadata
from pathlib import Path

import pytest

import e2e_chain as e2e
import sensitive_content as sc
from conftest import REPO

PIN = e2e.pinned()


def _pse_fixada_instalada() -> bool:
    try:
        return metadata.version("pse-suite") == PIN["version"]
    except metadata.PackageNotFoundError:
        return False


def test_pin_vem_do_catalogo_e_e_um_commit():
    assert len(PIN["commit"]) == 40 and PIN["version"] == "0.22.1" and len(PIN["catalog_hash"]) == 64
    assert e2e.main(["--print-pin"]) == 0


def test_fixture_do_repositorio_nao_tem_segredo_literal():
    for f in (REPO / "tests/fixtures/e2e").rglob("*"):
        if f.is_file():
            assert sc.find_sensitive(f.read_text(encoding="utf-8", errors="ignore")) == [], f
    assert "@@PARTNER_KEY@@" in (REPO / "tests/fixtures/e2e/consumidor_ruim/app.py").read_text(encoding="utf-8")


def test_materialize_monta_o_segredo_so_no_workdir(tmp_path):
    e2e.materialize(REPO / "tests/fixtures/e2e/consumidor_ruim", tmp_path / "alvo")
    t = (tmp_path / "alvo/app.py").read_text(encoding="utf-8")
    assert "@@" not in t and "sk-live-" in t


def test_recusa_instalacao_diferente_da_fixada(monkeypatch, tmp_path):
    monkeypatch.setattr(e2e.metadata, "version", lambda n: "9.9.9")
    assert e2e.main(["--workdir", str(tmp_path / "w")]) == 2


def test_recusa_pse_ausente(monkeypatch, tmp_path):
    def nao(n):
        raise metadata.PackageNotFoundError(n)
    monkeypatch.setattr(e2e.metadata, "version", nao)
    assert e2e.main(["--workdir", str(tmp_path / "w")]) == 2


def test_workflow_tem_job_e2e_com_commit_fixado_e_sem_main():
    import yaml
    wf = yaml.safe_load((REPO / ".github/workflows/validate.yml").read_text(encoding="utf-8"))
    steps = json.dumps(wf["jobs"]["e2e-chain"])
    assert "--print-pin" in steps and "@${COMMIT}" in steps and "pse-suite.git@main" not in steps
    assert "ci/e2e_chain.py" in steps


@pytest.mark.skipif(not _pse_fixada_instalada(), reason="pse-suite fixada não instalada (o job e2e-chain do CI roda sem skip)")
def test_cadeia_completa(tmp_path):
    assert e2e.main(["--workdir", str(tmp_path / "w"), "--summary", str(tmp_path / "s.json")]) == 0
    s = json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))
    a = s["cases"]["A_consumidor_ruim_s06_falhado"]
    assert a["s06_status"] == "failed" and not a["bundle_blocked"] and a["plan_writes_performed"] == 0
    assert s["cases"]["C_versao_nova_nao_fixada"]["controls_by_state"] == {"blocked": 20}


# ------------------------------------------------------------ portão do workflow: só commit fixado
import test_workflow_static as twf  # noqa: E402

WF = (REPO / ".github/workflows/validate.yml").read_text(encoding="utf-8")


def _wf_errors(tmp_path, text):
    p = tmp_path / "validate.yml"
    p.write_text(text, encoding="utf-8")
    return twf.validate_workflow_at(p)[1]


def test_workflow_real_passa_o_portao(tmp_path):
    assert _wf_errors(tmp_path, WF) == []


@pytest.mark.parametrize("old,new,trecho", [
    ("@${COMMIT}\"", "@main\"", "baixar suítes"),                                   # ref móvel
    ("@${COMMIT}\"", "@v0.22.1\"", "baixar suítes"),                                 # tag (movível) literal
    ("COMMIT=$(python ci/e2e_chain.py --print-pin)", "COMMIT=main", "commit deve vir do catálogo"),
    ("git+https://github.com/danzeroum/pse-suite.git@${COMMIT}", "git+https://github.com/danzeroum/qa-suite.git@${COMMIT}", "baixar suítes"),
])
def test_mutacao_workflow_que_baixa_suite_fora_do_commit_fixado_e_reprovado(tmp_path, old, new, trecho):
    assert old in WF, old
    errs = _wf_errors(tmp_path, WF.replace(old, new))
    assert any(trecho in e for e in errs), errs


def test_mutacao_job_validate_nao_pode_referenciar_suite_externa(tmp_path):
    mut = WF.replace("python -m pip install -r requirements-dev.txt\n\n      - name: Prepare reports",
                     "python -m pip install -r requirements-dev.txt\n          pip install git+https://github.com/danzeroum/pse-suite.git@main\n\n      - name: Prepare reports", 1)
    assert mut != WF
    assert any("baixar suítes" in e for e in _wf_errors(tmp_path, mut))
