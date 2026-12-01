#!/usr/bin/env python3
"""Relatório de cobertura por perfil: docs/generated/profile-coverage.md (--check no CI).

Dois números por perfil: itens TOCADOS por evidência técnica parcial e itens SEM evidência técnica,
estes listados nominalmente quando o universo é enumerado. "Tocado" NÃO é satisfeito, e muito menos
conforme: nenhum percentual é apresentado como conformidade (nenhum percentual é apresentado).

Exit: 0 ok · 1 divergente (--check) · 2 erro
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "docs" / "generated" / "profile-coverage.md"
VERSION = "0.1.0"

ORDER = ["iso-27001-2022", "iso-27701-2025", "nist-privacy-framework-1.0", "nist-csf-2.0", "owasp", "lgpd"]


def section(profile_id: str, item: dict) -> str:
    i = item["id"]
    if profile_id == "iso-27001-2022":
        return {"5": "5 Organizacionais", "6": "6 Pessoas", "7": "7 Físicos", "8": "8 Tecnológicos"}[i.split(".")[0]]
    if profile_id == "iso-27701-2025":
        return ".".join(i.split(".")[:2])
    if profile_id.startswith("nist"):
        return i.split(".")[0]
    if profile_id == "owasp":
        return item.get("list", "?")
    return "Artigos citados"


def render(repo: Path = REPO) -> str:
    L = ["# Cobertura por perfil — relatório gerado", "",
         "> **Gerado** por `ci/generate_profile_coverage.py`. Nunca editar à mão.",
         f"> Versão do gerador: {VERSION}", "",
         "**Leia assim.** *Tocado* = há ao menos um controle comum cuja evidência técnica (checks da pse-suite) "
         "se relaciona com o item, segundo uma sugestão de analista **a revisar**. Isso **não** é item satisfeito, "
         "**não** é conformidade e **não** é certificação. Todo vínculo é `technical-partial` e exige revisão humana; "
         "evidência organizacional (política, DPA, RIPD, treinamento) vem do projeto (`source: project`). "
         "Ausência de achado não é conformidade: só `passed` satisfaz, e os estados AUDITADO PARCIAL, FORA DE ALCANCE "
         "e indeterminado precisam chegar ao perfil como estão. Nenhum percentual é apresentado.", ""]
    for pid in ORDER:
        p = yaml.safe_load((repo / "profiles" / f"{pid}.yaml").read_text(encoding="utf-8"))["profile"]
        items = p["items"]
        uni = p["universe"]
        touched = [i for i in items if i["coverage"] == "technical-partial"]
        none = [i for i in items if i["coverage"] == "none"]
        L += [f"## {pid}", "", f"*{p['framework']}*", ""]
        secs: dict[str, list] = {}
        for it in items:
            secs.setdefault(section(pid, it), []).append(it)
        if uni.get("enumerated"):
            L += [f"- Universo: {len(items)} itens (enumerado)."]
            L += [f"- Tocados: **{len(touched)} de {len(items)}**; sem evidência técnica: **{len(none)}**."]
            L += ["", "| Seção | Tocados | Universo |", "|---|---:|---:|"]
            for s, its in secs.items():
                L.append(f"| {s} | {sum(1 for i in its if i['coverage'] == 'technical-partial')} | {len(its)} |")
            L += ["", "**Sem evidência técnica (nominal):**", ""]
            L += ([", ".join(f"`{i['id']}`" + (f" {i['title']}" if i.get("title") else "") for i in none)] if none else ["_nenhum_"])
        else:
            size = uni.get("size")
            if size:
                secsz = uni.get("sections", {})
                L += [f"- Universo declarado: {size} itens ({', '.join(f'{k}: {v}' for k, v in secsz.items())}); "
                      f"**não enumerado** neste repositório."]
                L += [f"- Tocados: **{len(touched)} de {size}**."]
                L += ["", "| Seção | Tocados | Universo | Sem evidência técnica (contagem) |", "|---|---:|---:|---:|"]
                for s, n in secsz.items():
                    t = sum(1 for i in touched if section(pid, i) == s)
                    L.append(f"| {s} | {t} | {n} | {n - t} |")
                L += ["", f"**Sem evidência técnica (nominal):** _indisponível_ — {uni.get('nota', '')}"]
            else:
                L += [f"- Itens do perfil: {len(items)}, todos tocados — universo **não enumerado** "
                      f"({uni.get('nota', '')}). Não há lista de itens sem evidência."]
        L += ["", "<details><summary>Itens tocados → controles comuns (via checks)</summary>", "",
              "| Item | Controles comuns | Via checks |", "|---|---|---|"]
        for it in touched:
            L.append(f"| `{it['id']}` | {', '.join(it['common_controls'])} | {', '.join(it['via_checks'])} |")
        L += ["", "</details>", ""]
    L += ["## Como regenerar", "", "```bash", "python ci/generate_profiles.py", "python ci/generate_profile_coverage.py", "```", ""]
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        txt = render()
    except (OSError, KeyError, yaml.YAMLError) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    if a.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != txt:
            print(f"✗ {OUT} desatualizado — rode: python ci/generate_profile_coverage.py", file=sys.stderr)
            return 1
        print(f"✓ {OUT} em dia.")
        return 0
    OUT.write_text(txt, encoding="utf-8")
    print(f"✓ gerado: {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
