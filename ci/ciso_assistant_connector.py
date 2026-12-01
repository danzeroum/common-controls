#!/usr/bin/env python3
"""Conector piloto -> CISO Assistant (Community): SOMENTE `--dry-run`.

Gera, a partir do OSCAL Assessment Results (Fase 5), o PLANO de requisições que um conector real faria:
applied controls + evidências (com revisão humana pendente). Nada é enviado: este módulo NÃO tem código de
rede, NÃO lê credencial e NÃO escreve em instância alguma. Executar de verdade exige autorização do dono e
uma fase própria (PAT em variável de ambiente, nunca no repositório).

Conferência: todo caminho, método e campo do plano é checado contra o subconjunto da API da PRÓPRIA instância
(v4.3.5, obtido de `GET /api/schema/` de um container local), em `ci/grc/ciso_assistant_api_subset.json`.
Plano que não confere com a API não é emitido.

Princípios (herdados do catálogo):
  - O estado técnico (`evaluation-state`) viaja na descrição e nunca vira `status` do applied control:
    o conector NÃO declara controle "active"/implementado.
  - Evidência entra `in_review` e a revisão como `pending`: nunca `approved`.
  - Itens de perfil (ISO/NIST/LGPD/OWASP) NÃO são ligados a requisitos: dependem de resolver os requisitos na
    instância; vão em `deferred`, sem escrita.

Uso:   python ci/ciso_assistant_connector.py --dry-run --ar ar.json --output plan.json [--folder "Global"]
Saída: 0 plano gerado · 2 entrada inválida / plano não confere com a API / sem --dry-run
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "ci"))
import oscal_assessment_results as oar  # noqa: E402

SUBSET = REPO / "ci" / "grc" / "ciso_assistant_api_subset.json"
PLACEHOLDER = re.compile(r"\$\{([^}]+)\}")
FORBIDDEN_VALUES = {"approved", "active"}  # o conector nunca aprova evidência nem declara controle ativo


class PlanError(Exception):
    pass


def _props(obj: dict) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for p in obj.get("props", []) or []:
        out.setdefault(p["name"], []).append(p["value"])
    return out


def build_plan(ar: dict, ar_bytes: bytes, folder: str = "Global") -> dict:
    oar.validate_ar(ar, REPO)
    res = ar["assessment-results"]["results"][0]
    rp = _props(res)
    one = lambda k: (rp.get(k) or ["?"])[0]
    sha = hashlib.sha256(ar_bytes).hexdigest()
    reqs: list[dict] = [{"step": "folders", "method": "GET", "path": "/api/folders/", "body": None,
                         "purpose": f"resolver o id do domínio {folder!r} (nome simbólico; nenhum id real é assumido)",
                         "produces": "folder"}]
    controls = [f for f in res["findings"] if _props(f).get("kind") == ["common-control"]]
    for f in sorted(controls, key=lambda x: _props(x)["control-id"][0]):
        p = _props(f)
        cid, state = p["control-id"][0], p["evaluation-state"][0]
        title = f["title"].split(" — ", 1)[-1]
        desc = (f"{title}. Estado técnico (pse-suite): {state}; evidências: {p['evidence-passed'][0]} passed, "
                f"{p['evidence-failed'][0]} failed, {p['evidence-undecided'][0]} indeterminada(s) de {p['evidence-total'][0]}. "
                f"Origem: pse-suite {one('origin.suite-version')}@{one('origin.suite-commit')[:8]}, "
                f"catalog_hash {one('origin.catalog-hash')[7:15]}, sujeito {one('subject.commit')[:8]}. "
                "Resultado automatizado PARCIAL: exige revisão humana; não é conformidade nem implementação declarada.")
        reqs.append({"step": f"ac:{cid}", "method": "POST", "path": "/api/applied-controls/",
                     "body": {"name": f"{cid} — {title}", "ref_id": cid, "description": desc, "folder": "${folder}"},
                     "produces": f"ac:{cid}", "depends_on": ["folders"]})
        reqs.append({"step": f"ev:{cid}", "method": "POST", "path": "/api/evidences/",
                     "body": {"name": f"OSCAL AR — {cid} ({one('subject.commit')[:8]})", "ref_id": f"AR-{cid}",
                              "description": f"Estado técnico: {state}. Evidência completa no anexo (OSCAL Assessment Results, sha256 {sha[:16]}…).",
                              "status": "in_review", "folder": "${folder}", "applied_controls": [f"${{ac:{cid}}}"]},
                     "produces": f"ev:{cid}", "depends_on": [f"ac:{cid}"]})
        reqs.append({"step": f"rev:{cid}", "method": "POST", "path": "/api/evidence-revisions/", "content_type": "multipart/form-data",
                     "body": {"evidence": f"${{ev:{cid}}}", "folder": "${folder}", "review_status": "pending",
                              "observation": f"OSCAL AR sha256:{sha}"},
                     "attachment": {"file": "ar.json", "sha256": f"sha256:{sha}", "note": "arquivo enviado na execução real; no dry-run só o hash"},
                     "depends_on": [f"ev:{cid}"]})
    deferred = []
    for f in res["findings"]:
        p = _props(f)
        if p.get("kind") == ["profile-item"]:
            deferred.append({"profile": p["profile"][0], "item": p["item-id"][0], "common_controls": p.get("common-control", []),
                             "evaluation_state": p["evaluation-state"][0], "coverage": p["coverage"][0],
                             "action": "NÃO escrito: requer resolver o requisito (requirement assessment) na instância e revisão humana"})
    plan = {"connector": "ciso-assistant", "mode": "dry-run", "writes_performed": 0, "folder": folder,
            "api_checked_against": json.loads(SUBSET.read_text(encoding="utf-8"))["_provenance"],
            "source": {"oscal_ar_uuid": ar["assessment-results"]["uuid"], "oscal_ar_sha256": f"sha256:{sha}",
                       "suite_commit": one("origin.suite-commit"), "subject_commit": one("subject.commit"),
                       "bundle_blocked": one("bundle-blocked")},
            "requests": reqs,
            "deferred_profile_items": {"count": len(deferred), "items": deferred},
            "notes": ["Nenhuma credencial neste plano. Execução real: PAT em variável de ambiente, fora do repositório, após autorização do dono.",
                      "O conector não define `status` do applied control e nunca usa evidência `approved`."]}
    problems = check_against_api(plan)
    if problems:
        raise PlanError("plano não confere com a API da instância: " + "; ".join(problems[:5]))
    return plan


def _flatten_enum(schema: dict, subset: dict) -> list | None:
    if "enum" in schema:
        return schema["enum"]
    if "$ref" in schema:
        return _flatten_enum(subset["schemas"].get(schema["$ref"].split("/")[-1], {}), subset)
    vals: list = []
    for o in schema.get("oneOf", []) or []:
        e = _flatten_enum(o, subset)
        if e is None:
            return None
        vals += e
    return vals or None


def check_against_api(plan: dict, subset: dict | None = None) -> list[str]:
    """Problemas do plano frente ao subconjunto da API da instância. Lista vazia = confere."""
    subset = subset or json.loads(SUBSET.read_text(encoding="utf-8"))
    probs: list[str] = []
    produced: set[str] = set()
    for r in plan["requests"]:
        m, path = r["method"].lower(), r["path"]
        ep = subset["paths"].get(path)
        if not ep or m not in ep:
            probs.append(f"{r['method']} {path} não existe na API")
            continue
        body = r.get("body")
        if m == "post":
            ref = next(iter(ep[m]["requestBody_ref"].values()), None)
            sch = subset["schemas"][ref.split("/")[-1]]["properties"]
            for k, v in (body or {}).items():
                if k not in sch:
                    probs.append(f"{path}: campo {k!r} não existe no schema")
                    continue
                enum = _flatten_enum(sch[k], subset)
                if enum is not None and isinstance(v, str) and v not in enum:
                    probs.append(f"{path}: {k}={v!r} fora do enum {enum}")
                if isinstance(v, str) and v in FORBIDDEN_VALUES and k in ("status", "review_status"):
                    probs.append(f"{path}: {k}={v!r} é proibido para este conector")
        for dep in r.get("depends_on", []) or []:
            if dep not in produced and dep != "folders":
                probs.append(f"{r['step']}: depende de {dep!r}, que não foi produzido antes")
        text = json.dumps(body or {})
        for ph in PLACEHOLDER.findall(text):
            if ph != "folder" and ph not in produced:
                probs.append(f"{r['step']}: placeholder ${{{ph}}} sem produtor anterior")
        if r.get("produces"):
            produced.add(r["produces"])
        produced.add(r["step"])
    return probs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Plano (dry-run) para o CISO Assistant a partir do OSCAL AR")
    ap.add_argument("--dry-run", action="store_true", help="obrigatório: único modo implementado")
    ap.add_argument("--ar", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--folder", default="Global")
    a = ap.parse_args(argv)
    if not a.dry_run:
        print("✗ somente --dry-run está implementado: escrita em instância exige autorização do dono.", file=sys.stderr)
        return 2
    try:
        raw = Path(a.ar).read_bytes()
        plan = build_plan(json.loads(raw), raw, a.folder)
    except (OSError, ValueError, KeyError, oar.ArError, PlanError) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    n = sum(1 for r in plan["requests"] if r["method"] == "POST")
    print(f"✓ plano (dry-run): {n} POST planejados, 0 enviados → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
