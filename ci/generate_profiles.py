#!/usr/bin/env python3
"""Gera profiles/*.yaml a partir da sugestão do analista + universos + controles comuns.

Entradas (profiles/_source/):
  analyst-suggestion.yaml   check da pse-suite -> itens normativos (ISO/NIST; LGPD/OWASP extraídos de base_legal)
  universe-*.yaml           universo de cada referencial (IDs; títulos curtos em redação própria)
  controls/*.yaml + catalog.yaml   qual controle comum exige cada check

Saída: um perfil por referencial. Invariantes DESTE gerador:
  - coverage é `technical-partial` ou `none`. Nunca há "full"/"satisfied".
  - requires_human_review é sempre true.
  - o perfil nunca decide conformidade; é uma tradução fato -> controle comum -> item normativo.
  - NÃO reproduz texto de norma: só ID e título curto em redação própria.

Uso:
  python ci/generate_profiles.py            # grava profiles/*.yaml
  python ci/generate_profiles.py --check    # falha (exit 1) se divergir do commitado

Exit codes: 0 ok · 1 divergente (--check) · 2 erro de execução
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "profiles" / "_source"

POLICY = {
    "max_coverage": "technical-partial",
    "requires_human_review": True,
    "satisfying_status": ["passed"],
    "states_carried_unchanged": ["failed", "skipped", "errored", "not_assessed",
                                 "auditado_parcial", "fora_de_alcance"],
    "rule": ("Ausência de achado não é conformidade. Só `passed` satisfaz evidência de um controle comum; "
             "indeterminado (errored), pulado, não avaliado, AUDITADO PARCIAL e FORA DE ALCANCE "
             "devem chegar ao item normativo como estão, nunca promovidos."),
    "never": ["conformidade", "certificação", "percentual de conformidade"],
}

# id do perfil -> (chave na sugestão, arquivo de universo, metadados)
PROFILES = {
    "iso-27001-2022": ("iso27001", "universe-iso-27001-2022.yaml"),
    "iso-27701-2025": ("iso27701", "universe-iso-27701-2025.yaml"),
    "nist-privacy-framework-1.0": ("nist_pf", "universe-nist-privacy-framework-1.0.yaml"),
    "nist-csf-2.0": ("nist_csf", "universe-nist-csf-2.0.yaml"),
    "owasp": ("owasp", "universe-owasp.yaml"),
    "lgpd": ("lgpd", "universe-lgpd.yaml"),
}


class GenError(Exception):
    pass


def _yaml(path: Path):
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise GenError(f"não consegui ler {path}: {e}")


def natural_key(s: str):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s)]


def check_to_control(repo: Path) -> dict[str, str]:
    """assertion (check) -> controle comum que a exige. Exatamente um por check."""
    cat = _yaml(repo / "catalog.yaml")["catalog"]
    out: dict[str, str] = {}
    for entry in cat["controls"]:
        ctrl = _yaml(repo / entry["path"])["control"]
        for item in ctrl["required_evidence"]["all_of"]:
            a = item.get("assertion")
            if a and re.fullmatch(r"[PSE]-\d\d", a):
                if a in out:
                    raise GenError(f"check {a} exigido por mais de um controle: {out[a]} e {ctrl['id']}")
                out[a] = ctrl["id"]
    return out


def build(repo: Path = REPO) -> dict[str, str]:
    """Retorna {nome do arquivo: conteúdo}."""
    sug = _yaml(repo / "profiles/_source/analyst-suggestion.yaml")["analyst_suggestion"]
    c2c = check_to_control(repo)
    checks = sug["checks"]
    missing = sorted(set(checks) - set(c2c))
    if missing:
        raise GenError(f"checks da sugestão sem controle comum: {missing}")
    out: dict[str, str] = {}
    for pid, (key, uni_file) in PROFILES.items():
        uni = _yaml(repo / "profiles/_source" / uni_file)["universe"]
        by_item: dict[str, set] = {}
        for cid, row in checks.items():
            for it in row.get(key, []) or []:
                by_item.setdefault(it, set()).add(cid)
        known = {i["id"]: i for i in uni["items"]}
        enumerated = uni.get("enumerated", True) and uni.get("size") is not None
        if enumerated:
            unknown = sorted(set(by_item) - set(known), key=natural_key)
            if unknown:
                raise GenError(f"{pid}: itens da sugestão fora do universo: {unknown}")
        ids = sorted(set(known) | set(by_item), key=natural_key)
        items = []
        for i in ids:
            vias = sorted(by_item.get(i, ()), key=lambda c: ({"P": 0, "S": 1, "E": 2}[c[0]], c))
            ctrls = sorted({c2c[c] for c in vias})
            entry = {"id": i, "title": (known.get(i) or {}).get("title")}
            if "list" in (known.get(i) or {}):
                entry["list"] = known[i]["list"]
            entry.update({
                "coverage": "technical-partial" if vias else "none",
                "requires_human_review": True,
                "common_controls": ctrls,
                "via_checks": vias,
            })
            items.append(entry)
        prof = {"profile": {
            "id": pid,
            "framework": uni["framework"],
            "status": "staging — sugestão de analista, a revisar",
            "source": {"analyst_suggestion": "profiles/_source/analyst-suggestion.yaml",
                       "universe": f"profiles/_source/{uni_file}",
                       "suite_basis": sug["suite"]},
            "titles": uni.get("titles"),
            "universe": {k: uni[k] for k in ("size", "sections", "enumerated", "nota", "versions") if k in uni},
            "assessment_policy": POLICY,
            "items": items,
        }}
        prof["profile"]["universe"].setdefault("enumerated", enumerated)
        header = (f"# Perfil {pid} — GERADO por ci/generate_profiles.py; não editar à mão.\n"
                  "# Corrija profiles/_source/ e regenere. coverage: technical-partial | none.\n"
                  "# NUNCA é conformidade: toda ligação exige revisão humana.\n")
        out[f"{pid}.yaml"] = header + yaml.safe_dump(prof, allow_unicode=True, sort_keys=False, width=100)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    try:
        files = build()
    except GenError as e:
        print(f"✗ gerador de perfis: {e}", file=sys.stderr)
        return 2
    bad = 0
    for name, content in files.items():
        p = REPO / "profiles" / name
        if args.check:
            if not p.exists() or p.read_text(encoding="utf-8") != content:
                print(f"✗ {p} desatualizado — rode: python ci/generate_profiles.py", file=sys.stderr)
                bad = 1
        else:
            p.write_text(content, encoding="utf-8")
    if args.check:
        if not bad:
            print(f"✓ {len(files)} perfis em dia.")
        return bad
    print(f"✓ gerados {len(files)} perfis em profiles/")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
