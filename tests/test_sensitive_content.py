"""Item 1: o filtro detecta VALOR de segredo/PII, não o NOME do conceito — em fonte única.

Os segredos de teste são MONTADOS em tempo de execução: nenhum literal de credencial fica no código.
"""
from __future__ import annotations

import random
import string

import pytest

import control_assessment_builder as cab
import normalize_pse_evidence_bundle as npb
import oscal_assessment_results as oar
import sensitive_content as sc
from conftest import REPO

RNG = random.Random(20261202)


def tok(n=40):
    return "".join(RNG.choice(string.ascii_letters + string.digits) for _ in range(n))


def cpf_valido(base="123456789"):
    d = [int(c) for c in base]
    for n in (9, 10):
        d.append((sum(d[i] * (n + 1 - i) for i in range(n)) * 10 % 11) % 10)
    s = "".join(map(str, d))
    return f"{s[:3]}.{s[3:6]}.{s[6:9]}-{s[9:]}"


SEGREDOS = {
    "aws-key": lambda: "AK" + "IA" + "".join(RNG.choice(string.ascii_uppercase + string.digits) for _ in range(16)),
    "sk-key": lambda: "sk" + "-" + tok(32),
    "github-token": lambda: "gh" + "p_" + tok(36),
    "slack-token": lambda: "xo" + "xb-" + tok(20),
    "jwt": lambda: "ey" + "J" + tok(12) + ".ey" + "J" + tok(12) + "." + tok(16),
    "bearer": lambda: "Bear" + "er " + tok(30),
    "private-key": lambda: "-----BEGIN " + "RSA PRIVATE" + " KEY-----",
    "ssh-key": lambda: "ssh" + "-rsa " + "AAAA" + tok(30),
    "email": lambda: "pessoa" + "@" + "empresa-ficticia.com.br",
    "cpf": lambda: cpf_valido(),
    "high-entropy-token": lambda: tok(40),
    "assigned-secret": lambda: "api_key = " + tok(24),
}

# títulos/descrições REAIS do catálogo da pse-suite que o filtro antigo derrubava
FALSOS_POSITIVOS = [
    "API key / token de parceiro em texto claro",
    "Token sensivel persistido no cliente",
    "Credencial servida ao cliente em JS ou JSON de origem",
    "Credencial hardcoded: irrevogavel sem novo deploy e compartilhada por todo consumidor do codigo",
    "Chave/segredo em texto claro no codigo",
    "Chave de pseudonimizacao ou segredo hardcoded — vazamento do repositorio revela os dados",
    "Cookie de sessao sem HttpOnly, Secure ou SameSite",
    "secret: ***  token = ****…  api_key = AKIA...XXXX (mascarados pela suite)",
    "commit " + "a" * 40 + " hash sha256:" + "b" * 64,  # hash hexadecimal não é segredo
    "CPF 111.111.111-11 e 123.456.789-00 (dígitos verificadores inválidos)",
]


@pytest.mark.parametrize("texto", FALSOS_POSITIVOS)
def test_nome_do_conceito_nao_e_segredo(texto):
    assert sc.find_sensitive(texto) == [], texto
    assert sc.check_sensitive_content(texto) is False


@pytest.mark.parametrize("kind", sorted(SEGREDOS))
def test_valor_de_segredo_e_barrado(kind):
    valor = SEGREDOS[kind]()
    assert kind in sc.find_sensitive(f"achado em config: {valor} fim"), kind
    assert sc.check_sensitive_content(valor)


def test_find_sensitive_nunca_devolve_o_valor():
    v = SEGREDOS["sk-key"]()
    assert v not in "".join(sc.find_sensitive(v))


def test_fonte_unica_nos_tres_caminhos():
    assert cab.check_sensitive_content is sc.check_sensitive_content
    assert npb.check_sensitive_content is sc.check_sensitive_content
    assert oar.check_sensitive_content is sc.check_sensitive_content


# ------------------------------------------------------------ mutação: continua barrado nos TRÊS caminhos
@pytest.mark.parametrize("kind", ["aws-key", "github-token", "private-key", "cpf", "email", "high-entropy-token"])
def test_mutacao_segredo_barrado_no_builder(kind):
    with pytest.raises(cab.BuilderError):
        cab.sanitize_string(f"descricao {SEGREDOS[kind]()}", "finding.descricao")


@pytest.mark.parametrize("kind", ["aws-key", "github-token", "private-key", "cpf", "email", "high-entropy-token"])
def test_mutacao_segredo_barrado_no_normalizador(kind):
    with pytest.raises(npb.AdapterError):
        npb.sanitize_string(f"descricao {SEGREDOS[kind]()}", "finding.descricao")


@pytest.mark.parametrize("kind", ["aws-key", "github-token", "private-key", "cpf", "email", "high-entropy-token"])
def test_mutacao_segredo_barrado_no_oscal(kind):
    from test_oscal_ar import bundle
    import canonical_evidence as ce
    b = bundle({"S-07": "skipped"})
    for a in b["evidence_bundle"]["assertions"]:
        if a["id"] == "S-07":
            a["reason"] = f"motivo {SEGREDOS[kind]()}"
    b["evidence_bundle"]["integrity"]["canonical_hash"] = ce.compute_canonical_hash(b)
    from test_oscal_ar import NOW, project_ev
    with pytest.raises(oar.ArError):
        oar.build(REPO, b, NOW, project_ev(), None)
    # e no details.summary de um failed
    b2 = bundle({"S-06": "failed"})
    for a in b2["evidence_bundle"]["assertions"]:
        if a["id"] == "S-06":
            a["details"]["summary"] = f"resumo {SEGREDOS[kind]()}"
    b2["evidence_bundle"]["integrity"]["canonical_hash"] = ce.compute_canonical_hash(b2)
    with pytest.raises(oar.ArError):
        oar.build(REPO, b2, NOW, project_ev(), None)


def test_oscal_aceita_o_titulo_real_do_s06_falhado():
    """O caso que abortava a exportação: S-06 failed com o título do próprio catálogo."""
    from test_oscal_ar import NOW, bundle, project_ev
    import canonical_evidence as ce
    b = bundle({"S-06": "failed", "S-09": "failed"})
    for a in b["evidence_bundle"]["assertions"]:
        if a["id"] == "S-06":
            a["details"]["summary"] = "API key / token de parceiro em texto claro"
            a["reason"] = "Credencial hardcoded: irrevogavel sem novo deploy"
        if a["id"] == "S-09":
            a["details"]["summary"] = "Token sensivel persistido no cliente"
    b["evidence_bundle"]["integrity"]["canonical_hash"] = ce.compute_canonical_hash(b)
    ar, blocked = oar.build(REPO, b, NOW, project_ev(), None)
    assert blocked is False


# ------------------------------------------------------------ regressão com laudo REAL da pse-suite 0.22.1
def test_laudo_real_com_s06_falhado_exporta_oscal_sem_erro():
    """Bundle congelado de `pse` sobre tests/fixtures/consumidor_ruim (pse-suite 0.22.1): o título do S-06 contém
    "API key / token". O filtro antigo abortava com 'conteúdo sensível … S-06.details.summary'."""
    import json
    d = REPO / "tests/fixtures/pse-0.22.1"
    doc = json.loads((d / "bundle.json").read_text(encoding="utf-8"))
    s06 = next(a for a in doc["evidence_bundle"]["assertions"] if a["id"] == "S-06")
    assert s06["status"] == "failed" and "token" in s06["details"]["summary"].lower()
    laudo = json.loads((d / "laudo-consumidor-ruim.json").read_text(encoding="utf-8"))
    from test_oscal_ar import NOW, project_ev
    ar, _ = oar.build(REPO, doc, NOW, project_ev(), laudo)  # não levanta ArError
    assert ar["assessment-results"]["results"][0]["findings"]


def test_o_filtro_antigo_derrubaria_a_mesma_exportacao(monkeypatch):
    """Prova de que a regressão morde: com o filtro por NOME (o antigo) o mesmo bundle aborta."""
    import json
    import re
    antigo = lambda t: bool(t) and any(re.search(p, t.lower()) for p in (r"api[_-]?key", r"secret", r"token", r"password"))
    monkeypatch.setattr(oar, "check_sensitive_content", antigo)
    doc = json.loads((REPO / "tests/fixtures/pse-0.22.1/bundle.json").read_text(encoding="utf-8"))
    from test_oscal_ar import NOW, project_ev
    with pytest.raises(oar.ArError):
        oar.build(REPO, doc, NOW, project_ev(), None)
