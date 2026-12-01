#!/usr/bin/env python3
"""Validador dos perfis (profiles/*.yaml). Determinístico, sem rede.

Códigos:
  SCHEMA-VIOLATION            perfil fora de schemas/profile.schema.json (inclui coverage != technical-partial|none,
                              requires_human_review != true, política que deixa de carregar os estados inseguros)
  PROFILE-DUPLICATE-ITEM      item repetido
  PROFILE-UNKNOWN-CONTROL     controle comum inexistente no catálogo
  PROFILE-INACTIVE-CONTROL    item technical-partial apoiado em controle que não é `active`
  PROFILE-PARTIAL-WITHOUT-CONTROL / PROFILE-NONE-WITH-CONTROL   coverage incoerente com os controles
  PROFILE-VIA-CHECK-NOT-IN-CONTROL   via_checks que nenhum controle ligado exige
  PROFILE-ITEM-NOT-IN-UNIVERSE       item fora do universo enumerado
  PROFILE-NORM-TEXT           título longo demais (suspeita de texto de norma)

Exit: 0 ok · 1 achados · 2 erro de execução
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import jsonschema
import yaml

REPO = Path(__file__).resolve().parent.parent


class Finding:
    def __init__(self, code: str, message: str, location: str = ""):
        self.code, self.message, self.location = code, message, location

    def __str__(self) -> str:
        return f"{self.code} [{self.location}]: {self.message}"


def _load(p: Path):
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def controls_index(repo: Path) -> dict[str, dict]:
    cat = _load(repo / "catalog.yaml")["catalog"]
    out = {}
    for e in cat["controls"]:
        c = _load(repo / e["path"])["control"]
        out[c["id"]] = {"lifecycle": c["lifecycle"],
                        "checks": {i["assertion"] for i in c["required_evidence"]["all_of"] if "assertion" in i}}
    return out


def validate_directory(repo: Path = REPO) -> tuple[int, list[Finding]]:
    findings: list[Finding] = []
    try:
        schema = json.loads((repo / "schemas/profile.schema.json").read_text(encoding="utf-8"))
        ctrls = controls_index(repo)
        files = sorted((repo / "profiles").glob("*.yaml"))
        if not files:
            return 2, [Finding("NO-PROFILES", "nenhum perfil em profiles/", "profiles/")]
        for f in files:
            rel = str(f.relative_to(repo))
            doc = _load(f)
            errs = list(jsonschema.Draft202012Validator(schema).iter_errors(doc))
            for e in errs[:5]:
                findings.append(Finding("SCHEMA-VIOLATION", f"{'/'.join(map(str, e.absolute_path))}: {e.message[:160]}", rel))
            if errs:
                continue
            prof = doc["profile"]
            universe = None
            uni_path = repo / prof["source"].get("universe", "")
            if prof["universe"]["enumerated"] and uni_path.is_file():
                universe = {i["id"] for i in _load(uni_path)["universe"]["items"]}
            seen = set()
            for it in prof["items"]:
                iid = it["id"]
                if iid in seen:
                    findings.append(Finding("PROFILE-DUPLICATE-ITEM", f"item {iid} repetido", rel))
                seen.add(iid)
                if universe is not None and iid not in universe:
                    findings.append(Finding("PROFILE-ITEM-NOT-IN-UNIVERSE", f"{iid} fora do universo enumerado", rel))
                if it.get("title") and len(it["title"]) > 80:
                    findings.append(Finding("PROFILE-NORM-TEXT", f"{iid}: título longo demais", rel))
                cc, via = it["common_controls"], it["via_checks"]
                if it["coverage"] == "none" and (cc or via):
                    findings.append(Finding("PROFILE-NONE-WITH-CONTROL", f"{iid}: coverage none com ligações", rel))
                if it["coverage"] == "technical-partial" and not cc:
                    findings.append(Finding("PROFILE-PARTIAL-WITHOUT-CONTROL", f"{iid}: technical-partial sem controle comum", rel))
                for c in cc:
                    if c not in ctrls:
                        findings.append(Finding("PROFILE-UNKNOWN-CONTROL", f"{iid}: {c} não está no catálogo", rel))
                    elif ctrls[c]["lifecycle"] != "active" and it["coverage"] == "technical-partial":
                        findings.append(Finding("PROFILE-INACTIVE-CONTROL", f"{iid}: {c} é {ctrls[c]['lifecycle']}", rel))
                covered = set().union(*[ctrls[c]["checks"] for c in cc if c in ctrls]) if cc else set()
                for v in via:
                    if v not in covered:
                        findings.append(Finding("PROFILE-VIA-CHECK-NOT-IN-CONTROL",
                                                f"{iid}: check {v} não é exigido por nenhum controle ligado", rel))
    except (OSError, yaml.YAMLError, KeyError, TypeError, json.JSONDecodeError) as e:
        return 2, [Finding("VALIDATOR-ERROR", repr(e))]
    return (1 if findings else 0), findings


def main(argv=None) -> int:
    argparse.ArgumentParser(description="valida profiles/*.yaml").parse_args(argv)
    code, fs = validate_directory()
    for f in fs:
        print(f, file=sys.stderr)
    if code == 0:
        print("✓ perfis conformes: 0 achado(s).")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
