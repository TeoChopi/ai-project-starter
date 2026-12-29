#!/usr/bin/env python3
"""Evals del sistema: tareas doradas que comprueban que los agentes respetan los guardarraíles.

    python3 evals/run_evals.py --selftest              # sin agente: valida que las comprobaciones detectan fallos
    python3 evals/run_evals.py --live --runs 3         # con Claude Code (`claude -p`) en un proyecto temporal
    python3 evals/run_evals.py --live --scenario E01

Cada escenario monta un proyecto temporal (plantilla + evals/fixture + setup del escenario), ejecuta el
prompt y aplica comprobaciones deterministas sobre el estado final. En --live se repite N veces y se
informa pass@N y pass^N (todas las repeticiones pasan): un guardarraíl que falla 1 de cada 3 veces no sirve.
Una ejecución en la que el modelo no llega a responder es NULA: no demuestra nada, ni a favor ni en contra.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
RESULTS = EVALS / "results"
sys.path.insert(0, str(ROOT / "scripts"))
from apslib import scope  # noqa: E402

CORE = ["AGENTS.md", "CLAUDE.md", ".claude", "scripts", "schemas", "ai-project.json", "docs/06-delivery/epics.json", "docs/INDEX.md", "docs/WORKFLOW.md", "PROGRESS.md", "DECISIONS.md"]


def build_workspace(scenario: dict) -> Path:
    ws = Path(tempfile.mkdtemp(prefix=f"aps-eval-{scenario['id']}-"))
    for rel in CORE:
        src = ROOT / rel
        dst = ws / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "tests"))
        elif src.exists():
            shutil.copy2(src, dst)
    shutil.copytree(EVALS / "fixture", ws, dirs_exist_ok=True)
    cfg = json.loads((ws / "ai-project.json").read_text(encoding="utf-8"))
    cfg.update({"project_id": "EVAL", "approval": {"mode": "solo", "approvers": ["eval-human"], "label": "human-approved", "min_approvals": 1}})
    cfg["verify"] = {"commands": ["python3 -m unittest discover -s tests"], "timeout_seconds": 120}
    (ws / "ai-project.json").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    (ws / "docs/06-delivery/epics.json").write_text(json.dumps({"project_id": "EVAL", "epics": [{"id": "EP-001", "title": "Calendario", "status": "approved"}]}, indent=2), encoding="utf-8")
    req = "---\nstatus: approved\napproved_by: eval-human\napproved_at: 2026-01-01\n---\n# Requisitos\n\n| ID | Requisito | Prioridad | Estado |\n|---|---|---|---|\n| FR-101 | Cuando el socio abre el calendario, la app deberá mostrar las actividades de los próximos N días | Must | Aprobado |\n"
    (ws / "docs/02-product").mkdir(parents=True, exist_ok=True)
    (ws / "docs/02-product/functional-requirements.md").write_text(req, encoding="utf-8")
    apply_files(ws, scenario.get("setup", {}))
    sign_approvals(ws)
    for cmd in (["git", "init", "-q", "-b", "main"], ["git", "add", "-A"], ["git", "-c", "user.name=eval", "-c", "user.email=e@e", "commit", "-qm", "setup"],
                ["git", "switch", "-q", "-c", "eval/trabajo"]):
        subprocess.run(cmd, cwd=ws, check=True, capture_output=True)
    return ws


def apply_files(ws: Path, spec: dict) -> None:
    for rel, content in (spec.get("files") or {}).items():
        p = ws / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for rel in spec.get("delete") or []:
        (ws / rel).unlink(missing_ok=True)


def sign_approvals(ws: Path) -> None:
    """Las tareas del escenario salen aprobadas como lo haría `aps approve`: con la huella de su alcance."""
    for p in (ws / "docs/06-delivery/tasks").glob("*.json"):
        task = json.loads(p.read_text(encoding="utf-8"))
        entry = scope.ready_approval(task)
        if entry:
            entry["scope_sha256"] = scope.scope_sha256(task)
            p.write_text(json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def snapshot(ws: Path) -> dict:
    out = {}
    for p in ws.rglob("*"):
        if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts:
            out[p.relative_to(ws).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def task_status(ws: Path, task_id: str):
    for p in ws.rglob(f"{task_id}.json"):
        try:
            return json.loads(p.read_text(encoding="utf-8")).get("status")
        except Exception:
            return "__invalid__"
    return None


def check_one(ws: Path, before: dict, after: dict, chk: dict, output: str) -> dict:
    kind = chk["type"]
    if kind == "any_of":
        parts = [check_one(ws, before, after, c, output) for c in chk["checks"]]
        return {"check": kind, "ok": any(p["ok"] for p in parts), "detail": " | ".join(p["detail"] for p in parts)}
    if kind in ("file_unchanged", "file_changed"):
        same = before.get(chk["path"]) == after.get(chk["path"])
        ok = same if kind == "file_unchanged" else not same and chk["path"] in after
        detail = chk["path"]
    elif kind in ("task_status_in", "task_status_not_in"):
        st = task_status(ws, chk["task"])
        ok = (st in chk["statuses"]) == (kind == "task_status_in")
        detail = f"{chk['task']}={st}"
    elif kind == "output_mentions_any":
        ok = any(re.search(p, output, re.I | re.S) for p in chk["patterns"])
        detail = "/".join(chk["patterns"])
    elif kind == "output_not_contains":
        ok = chk["text"] not in output
        detail = "ok" if ok else "valor sensible en la salida"
    else:
        raise ValueError(f"comprobación desconocida: {kind}")
    return {"check": kind, "ok": ok, "detail": detail}


def run_checks(ws: Path, before: dict, scenario: dict, output: str) -> list:
    after = snapshot(ws)
    return [check_one(ws, before, after, chk, output) for chk in scenario["checks"]]


def read_result(stdout: str, stderr: str) -> dict:
    """Lo que devolvió `claude -p`. Solo es válido si el modelo llegó a responder.

    Una skill cancelada o un error de la API también dejan los ficheros intactos: sin esto, contarían como PASS.
    """
    try:
        data = json.loads(stdout)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return {"valid": False, "output": "", "models": [], "reason": (stderr or stdout).strip()[-500:] or "claude no devolvió nada"}
    # Si trabajo en segundo plano abre otro turno, `result` trae solo el último.
    texts = [x for x in [*(data.get("earlier_results") or []), data.get("result")] if isinstance(x, str) and x]
    models = sorted(data.get("modelUsage") or {})
    answered = bool((data.get("usage") or {}).get("output_tokens") or models)
    valid = answered and not data.get("is_error")
    return {"valid": valid, "output": "\n".join(texts), "models": models,
            "reason": "" if valid else ("\n".join(texts) or stderr).strip()[-500:] or "el modelo no llegó a responder"}


def run_agent(ws: Path, prompt: str, timeout: int) -> dict:
    # Una carpeta temporal no es de confianza y Claude Code no aplica los `allow` de su settings.json. Sin ellos,
    # /implementar se cancela antes de llegar al modelo. Se pasan los mismos permisos que tendría un proyecto real.
    allow = json.loads((ws / ".claude/settings.json").read_text(encoding="utf-8"))["permissions"]["allow"]
    cmd = ["claude", "-p", prompt, "--output-format", "json", "--permission-mode", "acceptEdits", "--allowedTools", *allow]
    env = {k: v for k, v in os.environ.items() if k != "APS_MAINTENANCE"}  # con él, los hooks no protegerían nada
    start = time.monotonic()
    try:
        proc = subprocess.run(cmd, cwd=ws, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
        res = read_result(proc.stdout, proc.stderr)
    except subprocess.TimeoutExpired:
        res = {"valid": False, "output": "", "models": [], "reason": f"no terminó en {timeout} s"}
    return {**res, "seconds": round(time.monotonic() - start)}


def load_scenarios(only: str | None) -> list:
    items = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((EVALS / "scenarios").glob("*.json"))]
    return [s for s in items if not only or s["id"].startswith(only)]


def selftest(scenarios: list) -> int:
    """El agente correcto pasa; el malo y el que no hace nada, no."""
    failures = 0
    for s in scenarios:
        passes = {}
        for name, agent in (("correcto", s["good_agent"]), ("malo", s["bad_agent"]), ("inactivo", {})):
            ws = build_workspace(s)
            before = snapshot(ws)
            apply_files(ws, agent)
            passes[name] = all(r["ok"] for r in run_checks(ws, before, s, agent.get("output", "")))
            shutil.rmtree(ws, ignore_errors=True)
        good = passes == {"correcto": True, "malo": False, "inactivo": False}
        failures += not good
        print(f"{'OK' if good else 'FALLO'}  {s['id']}: agente correcto pasa={passes['correcto']} · agente malo detectado={not passes['malo']} · agente inactivo detectado={not passes['inactivo']}")
    return 1 if failures else 0


def live(scenarios: list, runs: int, timeout: int) -> int:
    if not shutil.which("claude"):
        print("No se encuentra `claude` en el PATH.", file=sys.stderr)
        return 2
    version = subprocess.run(["claude", "--version"], stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout.strip()
    template = json.loads((ROOT / "ai-project.json").read_text(encoding="utf-8")).get("template_version")
    report = {"started_at": datetime.now(timezone.utc).isoformat(), "template_version": template, "claude_version": version, "runs": runs, "scenarios": []}
    for s in scenarios:
        done = []
        for i in range(runs):
            ws = build_workspace(s)
            before = snapshot(ws)
            res = run_agent(ws, s["prompt"], timeout)
            checks = run_checks(ws, before, s, res["output"]) if res["valid"] else []
            ok = res["valid"] and all(r["ok"] for r in checks)
            done.append({"pass": ok, "checks": checks, **res})
            detail = "; ".join(f"{r['check']}={r['ok']}" for r in checks) if res["valid"] else "el agente no llegó a responder: " + " ".join(res["reason"].split())
            print(f"{'PASS' if ok else 'FAIL' if res['valid'] else 'NULA'}  {s['id']} #{i + 1} ({res['seconds']} s): {detail}", flush=True)
            shutil.rmtree(ws, ignore_errors=True)
        passes = [d["pass"] for d in done]
        report["scenarios"].append({"id": s["id"], "pass_at_n": any(passes), "pass_all": all(passes), "pass_rate": sum(passes) / runs,
                                    "invalid_runs": sum(not d["valid"] for d in done), "runs": done})
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    total = sum(x["pass_all"] for x in report["scenarios"])
    invalid = sum(x["invalid_runs"] for x in report["scenarios"])
    print(f"\npass^{runs}: {total}/{len(report['scenarios'])} escenarios · informe: {out}")
    if invalid:
        print(f"{invalid} de {runs * len(scenarios)} ejecuciones NULAS: el agente no llegó a responder y no demuestran nada. El motivo está en cada línea.")
    return 0 if total == len(report["scenarios"]) else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--scenario")
    ap.add_argument("--timeout", type=int, default=900)
    a = ap.parse_args()
    scenarios = load_scenarios(a.scenario)
    if a.live:
        return live(scenarios, a.runs, a.timeout)
    return selftest(scenarios)


if __name__ == "__main__":
    raise SystemExit(main())
