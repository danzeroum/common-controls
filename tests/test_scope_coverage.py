"""Item 5 (ADR-008): `scope_coverage` no evidence-bundle — AUDITADO PARCIAL / FORA DE ALCANCE chegam sem `--laudo`."""
from __future__ import annotations

import copy
import json

import jsonschema
import pytest
import yaml

import canonical_evidence as ce
import oscal_assessment_results as oar
from conftest import REPO
from test_oscal_ar import NOW, bundle, project_ev, pv

SCHEMA = json.loads((REPO / "schemas/evidence-bundle-v1-draft.schema.json").read_text(encoding="utf-8"))
FIXD = REPO / "tests/fixtures/evidence-bundle-draft"
SC = {"version": "1", "partial": [{"kind": "language", "name": "Rust", "files": 3}],
      "out_of_scope": [{"kind": "language", "name": "Go", "files": 7}]}


def com_alcance(sc=SC, rehash=True, **over):
    b = bundle(**over)
    if sc is not None:
        b["evidence_bundle"]["scope_coverage"] = copy.deepcopy(sc)
    if rehash:
        b["evidence_bundle"]["integrity"]["canonical_hash"] = ce.compute_canonical_hash(b)
    return b


def result(ar):
    return ar["assessment-results"]["results"][0]


def lims(obj):
    return sorted(pv(obj, "scope-limitation"))


# ------------------------------------------------------------ esquema
def test_bundles_antigos_continuam_validos_no_esquema_novo():
    for f in sorted((FIXD / "valid").glob("*.yaml")):
        jsonschema.validate(yaml.safe_load(f.read_text(encoding="utf-8")), SCHEMA)
    assert "scope_coverage" not in SCHEMA["properties"]["evidence_bundle"]["required"]  # opcional: aditivo


def test_fixtures_validas_e_invalidas_do_alcance():
    for n in ("scope-coverage-bundle", "scope-coverage-declared-empty-bundle"):
        jsonschema.validate(yaml.safe_load((FIXD / f"valid/{n}.yaml").read_text(encoding="utf-8")), SCHEMA)
    inval = sorted((FIXD / "invalid").glob("scope-coverage-*.yaml"))
    assert len(inval) == 6
    for f in inval:
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(yaml.safe_load(f.read_text(encoding="utf-8")), SCHEMA)


def test_mutacao_sem_a_propriedade_no_esquema_a_fixture_nova_e_recusada():
    sch = copy.deepcopy(SCHEMA)
    del sch["properties"]["evidence_bundle"]["properties"]["scope_coverage"]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(yaml.safe_load((FIXD / "valid/scope-coverage-bundle.yaml").read_text(encoding="utf-8")), sch)


def test_hash_canonico_cobre_o_alcance():
    b = com_alcance()
    h = b["evidence_bundle"]["integrity"]["canonical_hash"]
    b["evidence_bundle"]["scope_coverage"]["out_of_scope"] = []
    assert ce.compute_canonical_hash(b) != h


# ------------------------------------------------------------ OSCAL sem --laudo
def test_alcance_do_bundle_chega_ao_resultado_e_aos_itens_de_perfil_sem_laudo():
    ar, blocked = oar.build(REPO, com_alcance(), NOW, project_ev(), None)
    assert blocked is False
    r = result(ar)
    assert pv(r, "scope-coverage") == ["bundle"]
    assert lims(r) == ["auditado_parcial:Rust", "fora_de_alcance:Go"]
    item = next(f for f in r["findings"] if pv(f, "kind") == ["profile-item"])
    assert lims(item) == ["auditado_parcial:Rust", "fora_de_alcance:Go"]


def test_ausencia_do_campo_nao_vira_alcance_completo():
    ar, _ = oar.build(REPO, com_alcance(sc=None), NOW, project_ev(), None)
    r = result(ar)
    assert pv(r, "scope-coverage") == ["not-declared"] and lims(r) == []


def test_declarado_vazio_e_diferente_de_nao_declarado():
    ar, _ = oar.build(REPO, com_alcance({"version": "1", "partial": [], "out_of_scope": []}), NOW, project_ev(), None)
    assert pv(result(ar), "scope-coverage") == ["bundle"] and lims(result(ar)) == []


def test_bundle_e_laudo_dizendo_a_mesma_coisa_nao_duplicam():
    laudo = {"alcance": {"alcance_parcial": [{"linguagem": "Rust", "arquivos": 3}], "fora_de_alcance": [{"linguagem": "Go", "arquivos": 7}]}}
    ar, _ = oar.build(REPO, com_alcance(), NOW, project_ev(), laudo)
    r = result(ar)
    assert pv(r, "scope-coverage") == ["bundle+laudo"] and lims(r) == ["auditado_parcial:Rust", "fora_de_alcance:Go"]


# ------------------------------------------------------------ mutação: esconder o limite não passa
def test_mutacao_remover_o_alcance_depois_do_hash_bloqueia_o_bundle():
    b = com_alcance()
    del b["evidence_bundle"]["scope_coverage"]  # esconde o limite sem recalcular o hash
    ar, blocked = oar.build(REPO, b, NOW, project_ev(), None)
    assert blocked is True and set(pv(f, "evaluation-state")[0] for f in result(ar)["findings"] if pv(f, "kind") == ["common-control"]) == {"blocked"}


def test_mutacao_alcance_fora_do_contrato_bloqueia_e_nao_e_copiado():
    sc = copy.deepcopy(SC)
    sc["out_of_scope"].append({"kind": "language", "name": "/home/u/proj/app.go", "files": 1})
    ar, blocked = oar.build(REPO, com_alcance(sc), NOW, project_ev(), None)
    assert blocked is True
    assert "/home/u" not in json.dumps(ar)


def test_alcance_de_bundle_bloqueado_nao_e_confiavel():
    ar, blocked = oar.build(REPO, com_alcance(suite_version="9.9.9"), NOW, project_ev(), None)
    assert blocked is True and pv(result(ar), "scope-coverage") == ["not-declared"]
