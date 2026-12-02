#!/usr/bin/env python3
"""assessment -> OSCAL Assessment Results (JSON, OSCAL 1.1.3).

Entradas:
  --bundle            evidence-bundle/v1-draft emitido pela pse-suite (JSON/YAML), com hash canônico
  --project-evidence  (opcional) evidência organizacional do projeto (source: project)
  --laudo             (opcional) laudo-pse-1.0: só para carregar `alcance` (AUDITADO PARCIAL / FORA DE ALCANCE)
  --now-utc           instante da avaliação (RFC 3339 UTC) — a saída é determinística dado o conjunto de entradas
  --output            arquivo .json de saída

Mapeamento:
  assertion da PSE        -> observation (método TEST) com origem (suite, versão, commit, catalog_hash, schema,
                             fingerprint, modo) e `collected` = momento da execução
  controle comum          -> finding (target objective-id = CTRL-...). `satisfied` SOMENTE se toda evidência
                             obrigatória está `passed` (e fresca). Estados explícitos em props `evaluation-state`:
                             satisfied | partially_satisfied | not_satisfied | indeterminate | blocked
  item de perfil          -> finding que NUNCA é `satisfied`: coverage é technical-partial e exige revisão humana.

OSCAL só tem `satisfied`/`not-satisfied` no alvo do finding; os estados parcial, indeterminado e bloqueado
viajam em props (namespace do common-controls) e no `reason`/`remarks`. Nada é promovido.

Códigos de saída: 0 AR gerado e válido · 1 AR gerado com bundle BLOQUEADO (integridade/contrato) · 2 erro/entrada inválida
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jsonschema
import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "ci"))
sys.path.insert(0, str(REPO / "ci" / "lib"))
import canonical_evidence as ce  # noqa: E402
from control_assessment_builder import check_sensitive_content  # noqa: E402

OSCAL_VERSION = "1.1.3"
OSCAL_SCHEMA = Path("schemas/vendor/oscal_assessment-results_schema-1.1.3.json")
NS = "https://danzeroum.github.io/common-controls/ns/oscal"
_UUID_NS = uuid.uuid5(uuid.NAMESPACE_URL, "https://danzeroum.github.io/common-controls/oscal-ar")
GENERATOR_VERSION = "0.1.0"

UNDECIDED = {"skipped", "errored", "not_assessed", "not_applicable", "missing", "expired", "planned_not_emitted", "wrong_validator",
             "rejected"}
PROFILE_ORDER = ["iso-27001-2022", "iso-27701-2025", "nist-privacy-framework-1.0", "nist-csf-2.0", "owasp", "lgpd"]


class ArError(Exception):
    """Entrada inválida: nenhum AR é produzido."""


def _uuid(*parts: str) -> str:
    return str(uuid.uuid5(_UUID_NS, "|".join(parts)))


def _yaml(p: Path):
    try:
        return yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise ArError(f"não consegui ler {p}: {e}")


def parse_utc(ts: str) -> datetime:
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        raise ArError(f"timestamp inválido: {ts!r}")
    if d.tzinfo is None:
        raise ArError(f"timestamp sem fuso: {ts!r}")
    return d.astimezone(timezone.utc)


def iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def token(s: str) -> str:
    """NCName do OSCAL (começa com letra; letras, dígitos, . - _)."""
    t = re.sub(r"[^\w.\-]+", "-", s.replace("§", "").strip()).strip("-")
    return t if re.match(r"^[^\W\d]", t) else f"x-{t}"


def prop(name: str, value, **kw) -> dict:
    d = {"name": name, "ns": NS, "value": str(value).lower() if isinstance(value, bool) else str(value)}
    d.update(kw)
    return d


# ------------------------------------------------------------------ repositório
def load_repo(repo: Path) -> dict:
    cat = _yaml(repo / "catalog.yaml")["catalog"]
    controls = {}
    for e in cat["controls"]:
        c = _yaml(repo / e["path"])["control"]
        controls[c["id"]] = c
    mapping = _yaml(repo / "mappings/pse-suite.yaml")["suite_mapping"]
    manifest = _yaml(repo / f"suites/pse-suite/v{mapping['suite_version']}.yaml")["suite"]
    # ADR-007: versões aceitas ao mesmo tempo (lista explícita); sem a lista, só a versão corrente.
    accepted = mapping.get("accepted_suite_versions") or [mapping["suite_version"]]
    manifests = {v: _yaml(repo / f"suites/pse-suite/v{v}.yaml")["suite"] for v in accepted}
    profiles = {}
    for pid in PROFILE_ORDER:
        p = repo / "profiles" / f"{pid}.yaml"
        if p.exists():
            profiles[pid] = _yaml(p)["profile"]
    return {"catalog": cat, "controls": controls, "mapping": mapping, "manifest": manifest,
            "manifests": manifests, "profiles": profiles}


# ------------------------------------------------------------------ bundle
def check_bundle(doc: dict, manifests: dict, mapping: dict, repo: Path) -> list[tuple[str, str]]:
    """Problemas de integridade/contrato. Qualquer um => controles `blocked`.

    `manifests` = {versão: manifesto} das versões ACEITAS (ADR-007)."""
    problems: list[tuple[str, str]] = []
    try:
        schema = json.loads((repo / "schemas/evidence-bundle-v1-draft.schema.json").read_text(encoding="utf-8"))
        errs = list(jsonschema.Draft202012Validator(schema).iter_errors(doc))
    except (OSError, json.JSONDecodeError) as e:
        raise ArError(f"schema do bundle ilegível: {e}")
    if errs:
        # NÃO ecoa o valor ofensor (pode ser caminho/dado): só onde e qual regra falhou.
        where = "/".join(str(x) for x in errs[0].absolute_path) or "<raiz>"
        problems.append(("contract_incompatible", f"bundle fora do schema evidence-bundle/v1-draft em {where} (regra {errs[0].validator})"))
        return problems
    if not ce.verify_canonical_hash(doc):
        problems.append(("integrity_blocked", "hash canônico do bundle não confere"))
    prod = doc["evidence_bundle"]["producer"]
    manifest = manifests.get(prod["suite_version"])
    if manifest is None:
        problems.append(("provenance_invalid",
                         f"suíte {prod['suite_id']} {prod['suite_version']} não está entre as versões aceitas "
                         f"{sorted(manifests)} (CI estrito não aceita versão não fixada)"))
        return problems
    if prod["suite_id"] != manifest["id"]:
        problems.append(("provenance_invalid", f"suite_id {prod['suite_id']!r} != manifesto {manifest['id']!r}"))
    if prod["suite_commit"] != manifest["commit"]:
        problems.append(("provenance_invalid",
                         f"suíte {prod['suite_version']}@{prod['suite_commit'][:8]} difere do commit fixado para essa versão "
                         f"({manifest['commit'][:8]})"))
    if manifest.get("catalog_hash") and prod["catalog_hash"] != manifest["catalog_hash"]:
        problems.append(("provenance_invalid", "catalog_hash do bundle difere do manifesto fixado"))
    if not manifest.get("release_verified"):
        problems.append(("provenance_invalid", "manifesto da suíte sem release_verified"))
    for a in doc["evidence_bundle"]["assertions"]:
        for fld in ("reason",):
            if check_sensitive_content(str(a.get(fld, ""))):
                raise ArError(f"conteúdo sensível em assertion {a['id']}.{fld} — falha fechada")
        if check_sensitive_content(str((a.get("details") or {}).get("summary", ""))):
            raise ArError(f"conteúdo sensível em assertion {a['id']}.details.summary — falha fechada")
    return problems


# ------------------------------------------------------------------ avaliação
def evaluate_control(control: dict, assertions: dict, lifecycles: dict, project_ev: dict, now: datetime,
                     project_rejected: str | None = None) -> dict:
    items = []
    for req in control["required_evidence"]["all_of"]:
        if "assertion" in req:
            aid = req["assertion"]
            ref, source = aid, req["source"]
            a = assertions.get(aid)
            if lifecycles.get(aid) != "implemented":
                st, why = "planned_not_emitted", "assertion planejada: a suíte não a emite"
            elif a is None:
                st, why = "missing", "assertion ausente do bundle"
            else:
                st, why = a["status"], a.get("reason", "")
                if st == "passed" and "freshness_days" in req:
                    age = (now - parse_utc(a["executed_at"])).total_seconds() / 86400
                    if age > req["freshness_days"] or age < 0:
                        st, why = "expired", f"evidência com {age:.1f} dias (limite {req['freshness_days']})"
        else:
            ref, source = req["artifact"], req["source"]
            e = project_ev.get(ref)
            if project_rejected:
                st, why = "rejected", f"evidência de projeto recusada: {project_rejected}"
            elif e is None:
                st, why = "missing", "artefato do projeto não fornecido"
            elif e.get("validator") != req.get("validator"):
                st, why = "wrong_validator", f"validador {e.get('validator')!r} != exigido {req.get('validator')!r}"
            else:
                st, why = e["status"], e.get("reason", "")
                # ADR-009: frescor vale também para artefato de projeto; sem collected_at não há idade a provar.
                if st == "passed" and "freshness_days" in req:
                    if not e.get("collected_at"):
                        st, why = "expired", "artefato sem collected_at: idade não comprovável"
                    else:
                        age = (now - parse_utc(e["collected_at"])).total_seconds() / 86400
                        if age > req["freshness_days"] or age < 0:
                            st, why = "expired", f"evidência com {age:.1f} dias (limite {req['freshness_days']})"
        items.append({"source": source, "ref": ref, "status": st, "reason": why})
    n = len(items)
    passed = sum(1 for i in items if i["status"] == "passed")
    failed = sum(1 for i in items if i["status"] == "failed")
    undecided = n - passed - failed
    if control["lifecycle"] != "active":
        state = "not_satisfied" if failed else "indeterminate"
    elif passed == n:
        state = "satisfied"
    elif failed:
        state = "not_satisfied"
    elif passed:
        state = "partially_satisfied"
    else:
        state = "indeterminate"
    return {"state": state, "items": items, "passed": passed, "failed": failed, "undecided": undecided, "total": n}


PROJECT_EVIDENCE_SCHEMA = Path("schemas/project-evidence.schema.json")


def check_project_evidence(doc: dict | None, eb: dict | None, bundle_usable: bool, repo: Path) -> tuple[str, str | None]:
    """ADR-009. Retorna (binding, motivo_de_recusa).

    binding: absent | legacy-unbound | bound | rejected. Documento versionado só vale se casar com o schema,
    tiver hash canônico íntegro e o MESMO sujeito (repositório e commit) do evidence-bundle. Qualquer falha
    recusa a evidência de projeto inteira — nunca item a item, porque um documento adulterado não tem item confiável."""
    if doc is None:
        return "absent", None
    if not isinstance(doc, dict):
        return "rejected", "documento não é objeto"
    if "schema_version" not in doc:
        return "legacy-unbound", None  # compatibilidade: sem amarração, e o AR diz isso
    schema = json.loads((repo / PROJECT_EVIDENCE_SCHEMA).read_text(encoding="utf-8"))
    errs = sorted(jsonschema.Draft202012Validator(schema).iter_errors(doc), key=lambda e: list(map(str, e.absolute_path)))
    if errs:
        return "rejected", f"fora do schema project-evidence/v0.1 em {'/'.join(map(str, errs[0].absolute_path)) or '(raiz)'}"
    try:
        if ce.compute_project_evidence_hash(doc) != doc["integrity"]["canonical_hash"]:
            return "rejected", "hash canônico não confere"
    except ce.CanonicalError as e:
        return "rejected", f"hash canônico incalculável: {e}"
    if not bundle_usable or not isinstance(eb, dict):
        return "rejected", "sujeito do bundle indisponível para a amarração"
    bs, ps = eb.get("subject", {}), doc["subject"]
    if ps["repository"] != bs.get("repository") or ps["commit"] != bs.get("commit"):
        return "rejected", "sujeito diferente do evidence-bundle (repositório/commit)"
    return "bound", None


DESC = {
    "satisfied": "Toda evidência obrigatória está `passed` e fresca.",
    "partially_satisfied": "Nenhuma evidência falhou, mas parte da obrigatória não está `passed` (indeterminada).",
    "not_satisfied": "Há evidência obrigatória `failed`, ou o controle não está ativo.",
    "indeterminate": "Nenhuma evidência obrigatória está `passed` e nenhuma falhou: não foi possível decidir.",
    "blocked": "Evidência recusada por integridade/proveniência/contrato: nenhuma avaliação é válida.",
}


# ------------------------------------------------------------------ construção
def build(repo: Path, bundle_doc: dict, now: datetime, project_ev_doc: dict | None = None, laudo: dict | None = None) -> tuple[dict, bool]:
    """Retorna (AR, bundle_bloqueado)."""
    data = load_repo(repo)
    controls, mapping, manifest = data["controls"], data["mapping"], data["manifest"]
    lifecycles = {a["id"]: a["lifecycle"] for a in mapping["assertions"]}
    problems = check_bundle(bundle_doc, data["manifests"], mapping, repo)
    blocked = bool(problems)
    eb = bundle_doc.get("evidence_bundle") if isinstance(bundle_doc, dict) else None
    if not isinstance(eb, dict) or any(c == "contract_incompatible" for c, _ in problems):
        # Bundle fora do contrato: nenhum campo dele é confiável, então nenhum é copiado para o AR.
        raw = hashlib.sha256(json.dumps(bundle_doc, sort_keys=True, default=str).encode()).hexdigest()
        na = "unavailable"
        eb = {"producer": {k: na for k in ("suite_id", "suite_version", "suite_commit", "catalog_hash", "source_schema", "execution_mode")}
              | {"local_execution": False},
              "subject": {k: na for k in ("repository", "commit", "tree_hash", "scope_fingerprint")},
              "assertions": [], "integrity": {"canonical_hash": "sha256:" + raw}}
    assertions = {} if blocked else {a["id"]: a for a in eb["assertions"]}
    subject, prod = eb["subject"], eb["producer"]

    contract_ok = isinstance(bundle_doc, dict) and isinstance(bundle_doc.get("evidence_bundle"), dict) \
        and not any(c == "contract_incompatible" for c, _ in problems)
    pe_binding, pe_rejected = check_project_evidence(project_ev_doc, eb, contract_ok, repo)
    project_ev = {}
    for e in ([] if pe_rejected else (project_ev_doc or {}).get("project_evidence", []) or []):
        if e.get("status") not in ("passed", "failed", "skipped", "errored", "not_assessed"):
            raise ArError(f"project_evidence com status inválido: {e.get('artifact')!r}")
        project_ev[e["artifact"]] = e

    key = f"{subject['commit']}|{eb['integrity']['canonical_hash']}|{iso(now)}"
    comp_uuid = _uuid("component", prod["suite_id"], prod["suite_version"], prod["suite_commit"])
    bprops = lambda: [
        prop("origin.suite-id", prod["suite_id"]), prop("origin.suite-version", prod["suite_version"]),
        prop("origin.suite-commit", prod["suite_commit"]), prop("origin.catalog-hash", prod["catalog_hash"]),
        prop("origin.source-schema", prod["source_schema"]), prop("origin.execution-mode", prod["execution_mode"]),
        prop("origin.local-execution", prod["local_execution"]),
        prop("subject.repository", subject["repository"]), prop("subject.commit", subject["commit"]),
        prop("subject.tree-hash", subject["tree_hash"]), prop("subject.scope-fingerprint", subject["scope_fingerprint"]),
        prop("bundle.canonical-hash", eb["integrity"]["canonical_hash"])]

    observations, obs_by_assertion = [], {}
    if not blocked:
        for a in sorted(eb["assertions"], key=lambda x: x["id"]):
            desc = f"{a['id']} ({a['capability']}): status {a['status']}"
            if a.get("reason"):
                desc += f" — {a['reason']}"
            ouid = _uuid("observation", a["id"], key)
            o = {"uuid": ouid, "title": f"pse-suite {a['id']}", "description": desc, "methods": ["TEST"],
                 "origins": [{"actors": [{"type": "tool", "actor-uuid": comp_uuid}]}],
                 "collected": iso(parse_utc(a["executed_at"])),
                 "props": bprops() + [prop("assertion-id", a["id"]), prop("assertion-status", a["status"]),
                                      prop("capability", a["capability"]),
                                      prop("evidence-fingerprint", a["evidence_fingerprint"])]}
            observations.append(o)
            obs_by_assertion[a["id"]] = ouid
    for ref, e in sorted(project_ev.items()):
        ouid = _uuid("observation-project", ref, key)
        observations.append({"uuid": ouid, "title": f"project {ref}",
                             "description": f"{ref}: validador {e.get('validator')} → {e['status']}", "methods": ["EXAMINE"],
                             "collected": iso(parse_utc(e.get("collected_at", iso(now)))),
                             "props": [prop("source", "project"), prop("artifact", ref), prop("validator", e.get("validator", "")),
                                       prop("assertion-status", e["status"])]})
        obs_by_assertion[f"project:{ref}"] = ouid

    findings, states = [], {}
    for cid in sorted(controls):
        c = controls[cid]
        if blocked:
            ev = {"state": "blocked", "items": [], "passed": 0, "failed": 0, "undecided": 0, "total": len(c["required_evidence"]["all_of"])}
        else:
            ev = evaluate_control(c, assertions, lifecycles, project_ev, now, pe_rejected)
        states[cid] = ev["state"]
        st = ev["state"]
        rel = []
        for i in ev["items"]:
            ref = i["ref"] if i["source"] != "project" else f"project:{i['ref']}"
            if ref in obs_by_assertion:
                rel.append({"observation-uuid": obs_by_assertion[ref]})
        f = {"uuid": _uuid("finding", cid, key), "title": f"{cid} — {c['title']}",
             "description": f"{DESC[st]} ({ev['passed']} passed, {ev['failed']} failed, {ev['undecided']} indeterminada(s) de {ev['total']} exigidas.)",
             "props": [prop("kind", "common-control"), prop("control-id", cid), prop("control-lifecycle", c["lifecycle"]),
                       prop("evaluation-state", st), prop("evidence-total", ev["total"]), prop("evidence-passed", ev["passed"]),
                       prop("evidence-failed", ev["failed"]), prop("evidence-undecided", ev["undecided"])]
                      + [prop("evidence", f"{i['source']}:{i['ref']}={i['status']}") for i in ev["items"]],
             "target": {"type": "objective-id", "target-id": token(cid), "title": c["title"],
                        "status": {"state": "satisfied" if st == "satisfied" else "not-satisfied",
                                   "reason": {"satisfied": "pass", "not_satisfied": "fail"}.get(st, "other"),
                                   "remarks": DESC[st]}}}
        if blocked:
            f["props"] += [prop("block-reason", f"{code}: {msg}") for code, msg in problems]
        if rel:
            f["related-observations"] = rel
        findings.append(f)

    sel_profiles, summary_props = [], []
    lim: list[tuple[str, str]] = []
    sources = []
    sc = None if blocked else eb.get("scope_coverage")
    if sc:  # ADR-008: alcance declarado pelo próprio bundle (coberto pelo hash canônico)
        sources.append("bundle")
        lim += [("auditado_parcial", x["name"]) for x in sc.get("partial", [])]
        lim += [("fora_de_alcance", x["name"]) for x in sc.get("out_of_scope", [])]
    if laudo:
        sources.append("laudo")
        al = laudo.get("alcance") or {}
        lim += [("auditado_parcial", x.get("linguagem")) for x in al.get("alcance_parcial") or []]
        lim += [("fora_de_alcance", x.get("linguagem")) for x in al.get("fora_de_alcance") or []]
        for s_ in laudo.get("checks_indeterminados") or []:
            lim.append(("indeterminado", s_.get("id")))
    lim = list(dict.fromkeys(lim))  # sem duplicata (bundle + laudo dizem a mesma coisa)
    # Ausência NÃO é "alcance completo": sem declaração, o AR diz que o alcance é desconhecido.
    summary_props.append(prop("scope-coverage", "+".join(sources) if sources else "not-declared"))
    summary_props.append(prop("project-evidence-binding", pe_binding))  # ADR-009
    if pe_rejected:
        summary_props.append(prop("project-evidence-rejected", pe_rejected))
    for pid, p in data["profiles"].items():
        none_n = sum(1 for i in p["items"] if i["coverage"] == "none")
        summary_props.append(prop("profile-items-without-technical-evidence", f"{pid}={none_n}"))
        touched = [i for i in p["items"] if i["coverage"] == "technical-partial"]
        for it in touched:
            cs = it["common_controls"]
            support = all(states.get(c) == "satisfied" for c in cs)
            pst = "technical-evidence-supports-pending-human-review" if support else "technical-evidence-incomplete"
            fd = {"uuid": _uuid("finding-profile", pid, it["id"], key),
                  "title": f"{pid} {it['id']}" + (f" — {it['title']}" if it.get("title") else ""),
                  "description": ("Item de perfil com cobertura technical-partial: a evidência técnica dos controles comuns "
                                  "ligados é PARCIAL por definição e exige revisão humana. Não é conformidade."),
                  "props": [prop("kind", "profile-item"), prop("profile", pid), prop("item-id", it["id"]),
                            prop("coverage", it["coverage"]), prop("requires-human-review", True), prop("evaluation-state", pst)]
                           + [prop("common-control", c) for c in cs] + [prop("via-check", v) for v in it["via_checks"]]
                           + [prop("scope-limitation", f"{s}:{l}") for s, l in lim],
                  "target": {"type": "objective-id", "target-id": token(f"{pid}.{it['id']}"),
                             "status": {"state": "not-satisfied", "reason": "other",
                                        "remarks": "Nunca satisfeito automaticamente: technical-partial exige revisão humana."}}}
            fd["related-observations"] = [{"observation-uuid": obs_by_assertion[v]} for v in it["via_checks"] if v in obs_by_assertion]
            if not fd["related-observations"]:
                del fd["related-observations"]
            findings.append(fd)
        sel_profiles.append({"description": f"Itens do perfil {pid} com cobertura technical-partial (cobertura 'none' fica fora dos findings; ver relatório de cobertura).",
                             "include-controls": [{"control-id": token(f"{pid}.{i['id']}")} for i in touched]})
    for s, l in lim:
        summary_props.append(prop("scope-limitation", f"{s}:{l}"))

    result = {
        "uuid": _uuid("result", key), "title": "Avaliação técnica por controles comuns (pse-suite)",
        "description": ("Resultado automatizado, parcial por construção. Ausência de achado não é conformidade; só `passed` satisfaz; "
                        "indeterminado, AUDITADO PARCIAL e FORA DE ALCANCE são mantidos como estão. Não é certificação."),
        "start": iso(parse_utc(min((a["executed_at"] for a in eb["assertions"]), default=iso(now)))),
        "end": iso(now),
        "props": [prop("generator", f"ci/oscal_assessment_results.py {GENERATOR_VERSION}"),
                  prop("catalog-version", data["catalog"]["version"]), prop("bundle-blocked", blocked)] + bprops() + summary_props,
        "local-definitions": {"components": [{
            "uuid": comp_uuid, "type": "tool", "title": f"{prod['suite_id']} {prod['suite_version']}",
            "description": "Suíte de evidências PSE (privacidade, segurança, ética) que emitiu o evidence-bundle.",
            "props": [prop("suite-commit", prod["suite_commit"]), prop("catalog-hash", prod["catalog_hash"])],
            "status": {"state": "operational"}}]},
        "reviewed-controls": {"control-selections": [
            {"description": "Controles comuns do common-controls avaliados.", "include-controls": [{"control-id": token(c)} for c in sorted(controls)]}]
            + sel_profiles},
        "observations": observations, "findings": findings,
    }
    if not observations:
        del result["observations"]
    ar = {"assessment-results": {
        "uuid": _uuid("ar", key),
        "metadata": {"title": "OSCAL Assessment Results — common-controls", "last-modified": iso(now),
                     "version": str(data["catalog"]["version"]), "oscal-version": OSCAL_VERSION,
                     "remarks": "Gerado por ci/oscal_assessment_results.py. Resultado técnico parcial; exige revisão humana."},
        "import-ap": {"href": "#assessment-plan-not-provided",
                      "remarks": "Não existe plano de avaliação (AP) OSCAL; a referência é declarada vazia, não inventada."},
        "results": [result]}}
    validate_ar(ar, repo)
    return ar, blocked


def _translate(rx: str) -> str:
    """O esquema OSCAL usa classes Unicode do ECMAScript (\\p{L}, \\p{N}), que `re` do Python não entende.
    Traduz só na hora de validar; o arquivo vendorizado permanece intacto."""
    return rx.replace("\\p{L}", "[^\\W\\d_]").replace("\\p{N}", "\\d")


def _pattern(validator, patrn, instance, schema):
    if validator.is_type(instance, "string") and not re.search(_translate(patrn), instance):
        yield jsonschema.ValidationError(f"{instance!r} não casa com o padrão {patrn!r}")


_OscalValidator = jsonschema.validators.extend(jsonschema.Draft7Validator, {"pattern": _pattern})


def validate_ar(doc: dict, repo: Path = REPO) -> None:
    schema = json.loads((repo / OSCAL_SCHEMA).read_text(encoding="utf-8"))
    errs = sorted(_OscalValidator(schema).iter_errors(doc), key=lambda e: list(map(str, e.absolute_path)))
    if errs:
        e = errs[0]
        raise ArError(f"AR inválido contra OSCAL {OSCAL_VERSION} em {'/'.join(map(str, e.absolute_path))}: {e.message[:200]}")


def _load_doc(p: str):
    t = Path(p).read_text(encoding="utf-8")
    return json.loads(t) if p.endswith(".json") else yaml.safe_load(t)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="assessment -> OSCAL Assessment Results")
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--project-evidence")
    ap.add_argument("--laudo")
    ap.add_argument("--now-utc", required=True)
    ap.add_argument("--output", required=True)
    a = ap.parse_args(argv)
    try:
        now = parse_utc(a.now_utc)
        ar, blocked = build(REPO, _load_doc(a.bundle), now,
                            _load_doc(a.project_evidence) if a.project_evidence else None,
                            _load_doc(a.laudo) if a.laudo else None)
    except (ArError, OSError, ValueError, KeyError, TypeError) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ar, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    print(f"✓ OSCAL AR: {out}" + (" (bundle BLOQUEADO)" if blocked else ""))
    return 1 if blocked else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
