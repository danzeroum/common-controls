"""Detecção de VALOR sensível (segredo/PII) — fonte única para os três caminhos de emissão.

Antes havia três cópias de `check_sensitive_content` que casavam o NOME do conceito ("api key", "token",
"secret", "password"). O próprio título do check S-06 da pse-suite ("API key / token de parceiro em texto claro")
e o de S-09 ("Token sensivel persistido no cliente") disparavam o filtro: todo laudo com S-06 falhado abortava a
exportação. Falar de segredo não é vazar segredo.

Este módulo detecta o que é um segredo, não o que se chama segredo:
  - formatos conhecidos de credencial (AWS AKIA/ASIA, sk-, ghp_/gho_/ghs_/github_pat_, xox*, JWT, Bearer, PEM, chave SSH);
  - token longo de alta entropia (misto letras+dígitos); hash puramente hexadecimal (git/sha256) NÃO é segredo;
  - atribuição `chave = valor` com valor longo, não mascarado e de alta entropia;
  - e-mail;
  - CPF com dígitos verificadores válidos.
Valores já mascarados pela suíte (`*`, `…`, `...`) não casam.

Resíduo declarado: um segredo curto, de baixa entropia ou em formato desconhecido passa. Este filtro é a última
barreira; a primeira é `pse.sanitize` na origem.
"""
from __future__ import annotations

import math
import re

_KNOWN = [
    ("aws-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("sk-key", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}")),
    ("github-token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})")),
    ("slack-token", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}")),
    ("bearer", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9\-_.=]{20,}")),
    ("private-key", re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----")),
    ("ssh-key", re.compile(r"\bssh-(?:rsa|ed25519)\s+AAAA[0-9A-Za-z+/=]{20,}")),
]
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_CPF = re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)")
_LONG = re.compile(r"[A-Za-z0-9+/_\-]{32,}")
_ASSIGN = re.compile(r"(?i)\b(?:api[_-]?key|secret|token|passw(?:or)?d|passwd|credential)\b\s*[:=]\s*[\"']?([^\s\"',;]{16,})")
_HEX = re.compile(r"^[0-9a-fA-F]+$")


def _entropy(s: str) -> float:
    return -sum(s.count(c) / len(s) * math.log2(s.count(c) / len(s)) for c in set(s))


def _masked(v: str) -> bool:
    return "*" in v or "…" in v or "..." in v


def _cpf_valid(raw: str) -> bool:
    d = [int(c) for c in re.sub(r"\D", "", raw)]
    if len(d) != 11 or len(set(d)) == 1:
        return False
    for n in (9, 10):
        s = sum(d[i] * (n + 1 - i) for i in range(n))
        if (s * 10 % 11) % 10 != d[n]:
            return False
    return True


def _high_entropy_token(v: str) -> bool:
    if _HEX.match(v) or _masked(v):
        return False  # hash hexadecimal (git/sha256) não é segredo; valor mascarado idem
    return any(c.isdigit() for c in v) and any(c.isalpha() for c in v) and _entropy(v) >= 3.5


def find_sensitive(text: str) -> list[str]:
    """Tipos de valor sensível encontrados (vazio = limpo). Nunca devolve o valor."""
    if not text:
        return []
    t = str(text)
    found: list[str] = []
    for kind, rx in _KNOWN:
        if rx.search(t):
            found.append(kind)
    if _EMAIL.search(t):
        found.append("email")
    if any(_cpf_valid(m.group()) for m in _CPF.finditer(t)):
        found.append("cpf")
    if any(_high_entropy_token(m.group()) for m in _LONG.finditer(t)):
        found.append("high-entropy-token")
    for m in _ASSIGN.finditer(t):
        v = m.group(1)
        if not _masked(v) and not _HEX.match(v) and _entropy(v) >= 3.0:
            found.append("assigned-secret")
            break
    return sorted(set(found))


def check_sensitive_content(text: str) -> bool:
    """True se `text` contém VALOR de segredo ou PII."""
    return bool(find_sensitive(text))
