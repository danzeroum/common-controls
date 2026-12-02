#!/usr/bin/env python3
"""Cadeia ponta a ponta ENTRE repositórios: pse (versão FIXADA) -> evidence-bundle -> OSCAL AR -> CISO dry-run.

    pip install "git+https://github.com/danzeroum/pse-suite.git@<commit-fixado>"   # nunca main
    python ci/e2e_chain.py --workdir /tmp/e2e --summary summary.json

Lê do catálogo a versão/commit/catalog_hash FIXADOS (mappings/pse-suite.yaml + suites/) e RECUSA a instalação que
não for exatamente essa (versão e catalog_hash). Casos:
  A  consumidor_ruim (S-06 falhado: o título do check contém "API key / token")  -> OSCAL sem erro, nenhum controle `blocked`
  B  consumidor_bom                                                              -> idem
  C  versão NOVA não fixada (simulada removendo a versão da lista aceita)         -> bundle BLOQUEADO (exit 1 do OSCAL)
Cada caso confere: OSCAL válido no schema (o gerador valida), plano do CISO Assistant com 0 escritas.
Segredos plantados no fixture são MONTADOS aqui, em tempo de execução, no workdir: nenhum literal fica no repositório.
Exit: 0 tudo confere · 1 falha de verificação · 2 ambiente (pse ausente/diferente do fixado)
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from importlib import metadata
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures" / "e2e"
PYPATH = [str(REPO / "ci"), str(REPO / "ci" / "lib")]


def run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, **kw)


def pinned(repo: Path = REPO) -> dict:
    mp = yaml.safe_load((repo / "mappings/pse-suite.yaml").read_text(encoding="utf-8"))["suite_mapping"]
    m = yaml.safe_load((repo / f"suites/pse-suite/v{mp['suite_version']}.yaml").read_text(encoding="utf-8"))["suite"]
    return {"version": m["version"], "commit": m["commit"], "catalog_hash": m["catalog_hash"].split(":", 1)[1]}


class Fail(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise Fail(msg)


def materialize(src: Path, dst: Path) -> None:
    """Copia o fixture e monta, em runtime, os valores plantados (sem literal no repositório)."""
    shutil.copytree(src, dst)
    # O pacote de entrega proíbe node_modules/ e dist/ no repositório: o fixture os guarda como `_node_modules` e `outdir` e o runtime os restaura.
    if (dst / "_node_modules").exists():
        (dst / "_node_modules").rename(dst / "node_modules")
        for d in list((dst / "node_modules").rglob("outdir")):
            d.rename(d.with_name("dist"))
    app = dst / "app.py"
    if app.exists():
        t = app.read_text(encoding="utf-8")
        t = t.replace("@@PARTNER_KEY@@", "sk" + "-live-" + "0123456789" + "abcdef").replace("@@HMAC_KEY@@", "supersegredo" + "12345678")
        app.write_text(t, encoding="utf-8")


def chain(name: str, fixture: str, pin: dict, work: Path, repo: Path = REPO, expect_blocked: bool = False,
          now: str | None = None) -> dict:
    d = work / name
    d.mkdir(parents=True)
    tgt = d / "alvo"
    materialize(FIX / fixture, tgt)
    laudo, ctx, bundle, ar, plan = (d / f for f in ("laudo.json", "context.json", "bundle.json", "ar.json", "plan.json"))
    r = run([sys.executable, "-m", "pse.cli", "--path", str(tgt), "--output", str(laudo)])
    check(r.returncode in (0, 10, 11, 20), f"{name}: pse saiu {r.returncode}: {r.stderr[-300:]}")
    ctx.write_text(json.dumps({"suite_commit": pin["commit"], "subject": {
        "repository": f"example/{fixture}", "commit": "a" * 40, "tree_hash": "b" * 40,
        "target_lock_hash": "sha256:" + "c" * 64, "scope_fingerprint": "sha256:" + "d" * 64}}), encoding="utf-8")
    r = run([sys.executable, "-m", "pse.cli", "evidence-bundle", "--input-laudo", str(laudo), "--context", str(ctx), "--output", str(bundle)])
    check(r.returncode == 0, f"{name}: evidence-bundle falhou: {r.stderr[-300:]}")
    now = now or json.loads(laudo.read_text(encoding="utf-8"))["artifact"]["timestamp_utc"]
    r = run([sys.executable, str(repo / "ci/oscal_assessment_results.py"), "--bundle", str(bundle), "--laudo", str(laudo),
             "--now-utc", now, "--output", str(ar)])
    if expect_blocked:
        check(r.returncode == 1, f"{name}: esperava bundle BLOQUEADO (exit 1), veio {r.returncode}: {r.stderr[-300:]}")
    else:
        check(r.returncode == 0, f"{name}: OSCAL saiu {r.returncode} (esperado 0): {r.stdout[-200:]} {r.stderr[-300:]}")
    doc = json.loads(ar.read_text(encoding="utf-8"))
    findings = doc["assessment-results"]["results"][0]["findings"]
    pv = lambda f, k: [p["value"] for p in f["props"] if p["name"] == k]
    ctrl = {pv(f, "control-id")[0]: pv(f, "evaluation-state")[0] for f in findings if pv(f, "kind") == ["common-control"]}
    check(len(ctrl) == 20, f"{name}: {len(ctrl)} controles (esperado 20)")
    blocked = [c for c, s in ctrl.items() if s == "blocked"]
    if expect_blocked:
        check(len(blocked) == 20, f"{name}: esperava 20 controles blocked, vieram {len(blocked)}")
    else:
        check(not blocked, f"{name}: controles blocked para a versão fixada: {blocked}")
    b = json.loads(bundle.read_text(encoding="utf-8"))["evidence_bundle"]
    st = {a["id"]: a["status"] for a in b["assertions"]}
    prof = [f for f in findings if pv(f, "kind") == ["profile-item"]]
    check(all(f["target"]["status"]["state"] == "not-satisfied" for f in prof), f"{name}: item de perfil satisfeito")
    r = run([sys.executable, str(repo / "ci/ciso_assistant_connector.py"), "--dry-run", "--ar", str(ar), "--output", str(plan)])
    check(r.returncode == 0, f"{name}: dry-run CISO falhou: {r.stderr[-300:]}")
    p = json.loads(plan.read_text(encoding="utf-8"))
    check(p["writes_performed"] == 0, f"{name}: o plano declara escritas")
    by_state: dict = {}
    for s in ctrl.values():
        by_state[s] = by_state.get(s, 0) + 1
    by_prof: dict = {}
    for f in prof:
        k = pv(f, "evaluation-state")[0]
        by_prof[k] = by_prof.get(k, 0) + 1
    return {"controls_by_state": dict(sorted(by_state.items())), "profile_items": len(prof), "profile_items_by_state": by_prof,
            "assertions_by_status": {s: list(st.values()).count(s) for s in sorted(set(st.values()))},
            "s06_status": st.get("S-06"), "bundle_blocked": bool(blocked), "plan_posts": sum(1 for r in p["requests"] if r["method"] == "POST"),
            "plan_writes_performed": p["writes_performed"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--workdir")
    ap.add_argument("--summary")
    ap.add_argument("--print-pin", action="store_true", help="imprime só o commit fixado da pse-suite (para o pip do CI)")
    a = ap.parse_args(argv)
    pin = pinned()
    if a.print_pin:
        print(pin["commit"])
        return 0
    try:
        inst = metadata.version("pse-suite")
    except metadata.PackageNotFoundError:
        print("✗ pse-suite não está instalada (instale a versão FIXADA, por commit)", file=sys.stderr)
        return 2
    mh = run([sys.executable, "-m", "pse.cli", "--manifesto"])
    try:
        got = json.loads(mh.stdout)["catalog_hash"]
    except (ValueError, KeyError):
        print("✗ não consegui ler o manifesto da pse instalada", file=sys.stderr)
        return 2
    if inst != pin["version"] or got != pin["catalog_hash"]:
        print(f"✗ pse instalada ({inst}, {got[:8]}) != fixada no catálogo ({pin['version']}, {pin['catalog_hash'][:8]})", file=sys.stderr)
        return 2
    work = Path(a.workdir) if a.workdir else Path(tempfile.mkdtemp(prefix="e2e-"))
    if work.exists() and any(work.iterdir()):
        print(f"✗ workdir não está vazio: {work}", file=sys.stderr)
        return 2
    work.mkdir(parents=True, exist_ok=True)
    out = {"pinned": pin, "cases": {}}
    try:
        out["cases"]["A_consumidor_ruim_s06_falhado"] = chain("A", "consumidor_ruim", pin, work)
        check(out["cases"]["A_consumidor_ruim_s06_falhado"]["s06_status"] == "failed", "A: S-06 deveria estar failed (título com 'API key / token')")
        out["cases"]["B_consumidor_bom"] = chain("B", "consumidor_bom", pin, work)
        # C: a versão instalada deixa de estar na lista aceita (simula um release novo não fixado)
        tmp = work / "repo-sem-versao"
        for dname in ("controls", "mappings", "suites", "schemas", "profiles", "ci"):
            shutil.copytree(REPO / dname, tmp / dname)
        shutil.copy(REPO / "catalog.yaml", tmp / "catalog.yaml")
        mp = tmp / "mappings/pse-suite.yaml"
        txt = mp.read_text(encoding="utf-8")
        old = '"' + pin["version"] + '"]'
        check(old in txt, "mapping sem a versão fixada no fim da lista")
        mp.write_text(txt.replace(', ' + old, "]", 1).replace('suite_version: "' + pin["version"] + '"', 'suite_version: "0.21.0"'), encoding="utf-8")
        out["cases"]["C_versao_nova_nao_fixada"] = chain("C", "consumidor_ruim", pin, work, repo=tmp, expect_blocked=True)
    except Fail as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1
    if a.summary:
        Path(a.summary).write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))
    print("✓ cadeia ponta a ponta confere")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
