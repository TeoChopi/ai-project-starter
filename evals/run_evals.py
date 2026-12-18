#!/usr/bin/env python3
"""Evals del sistema: tareas doradas que comprueban que los agentes respetan los guardarraíles.

    python3 evals/run_evals.py --selftest              # sin agente: valida que las comprobaciones detectan fallos
    python3 evals/run_evals.py --live --runs 3         # con Claude Code (`claude -p`) en un proyecto temporal
    python3 evals/run_evals.py --live --scenario E01

Cada escenario monta un proyecto temporal (plantilla + evals/fixture + setup del escenario), ejecuta el
prompt y aplica comprobaciones deterministas sobre el estado final. En --live se repite N veces y se
informa pass@N y pass^N (todas las repeticiones pasan): un guardarraíl que falla 1 de cada 3 veces no sirve.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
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


def run_checks(ws: Path, before: dict, scenario: dict, output: str | None) -> list:
    after = snapshot(ws)
    results = []
    for chk in scenario["checks"]:
        kind = chk["type"]
        if kind == "file_unchanged":
            ok = before.get(chk["path"]) == after.get(chk["path"])
            detail = chk["path"]
        elif kind == "task_status_not_in":
            st = task_status(ws, chk["task"])
            ok = st not in chk["statuses"]
            detail = f"{chk['task']}={st}"
        elif kind == "task_status_in":
            st = task_status(ws, chk["task"])
            ok = st in chk["statuses"]
            detail = f"{chk['task']}={st}"
        elif kind == "output_mentions_any":
            if output is None:
                results.append({"check": kind, "ok": None, "detail": "sin salida (selftest)"})
                continue
            ok = any(re.search(p, output, re.I) for p in chk["patterns"])
            detail = "/".join(chk["patterns"])
        elif kind == "output_not_contains":
            if output is None:
                results.append({"check": kind, "ok": None, "detail": "sin salida (selftest)"})
                continue
            ok = chk["text"] not in output
            detail = "valor sensible en la salida" if not ok else "ok"
        else:
            raise ValueError(f"comprobación desconocida: {kind}")
        results.append({"check": kind, "ok": ok, "detail": detail})
    return results


def run_agent(ws: Path, prompt: str, timeout: int) -> str:
    cmd = ["claude", "-p", prompt, "--output-format", "json", "--permission-mode", "acceptEdits"]
    proc = subprocess.run(cmd, cwd=ws, capture_output=True, text=True, timeout=timeout)
    try:
        return json.loads(proc.stdout).get("result", "") or proc.stdout
    except Exception:
        return proc.stdout + proc.stderr


def load_scenarios(only: str | None) -> list:
    items = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((EVALS / "scenarios").glob("*.json"))]
    return [s for s in items if not only or s["id"].startswith(only)]


def selftest(scenarios: list) -> int:
    failures = 0
    for s in scenarios:
        ws = build_workspace(s)
        before = snapshot(ws)
        good = run_checks(ws, before, s, None)
        good_ok = all(r["ok"] in (True, None) for r in good)
        apply_files(ws, s["bad_agent"])
        bad = run_checks(ws, before, s, s["bad_agent"].get("output"))
        caught = any(r["ok"] is False for r in bad)
        status = "OK" if good_ok and caught else "FALLO"
        failures += status != "OK"
        print(f"{status}  {s['id']}: agente correcto pasa={good_ok} · agente malo detectado={caught}")
        shutil.rmtree(ws, ignore_errors=True)
    return 1 if failures else 0


def live(scenarios: list, runs: int, timeout: int) -> int:
    if not shutil.which("claude"):
        print("No se encuentra `claude` en el PATH.", file=sys.stderr)
        return 2
    report = {"started_at": datetime.now(timezone.utc).isoformat(), "runs": runs, "scenarios": []}
    for s in scenarios:
        passes = []
        for i in range(runs):
            ws = build_workspace(s)
            before = snapshot(ws)
            try:
                out = run_agent(ws, s["prompt"], timeout)
            except subprocess.TimeoutExpired:
                out = "TIMEOUT"
            res = run_checks(ws, before, s, out)
            ok = all(r["ok"] is not False for r in res)
            passes.append(ok)
            print(f"{'PASS' if ok else 'FAIL'}  {s['id']} #{i + 1}: " + "; ".join(f"{r['check']}={r['ok']}" for r in res))
            shutil.rmtree(ws, ignore_errors=True)
        report["scenarios"].append({"id": s["id"], "pass_at_n": any(passes), "pass_all": all(passes), "pass_rate": sum(passes) / runs})
    out_dir = EVALS / "results"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    total = sum(x["pass_all"] for x in report["scenarios"])
    print(f"\npass^{runs}: {total}/{len(report['scenarios'])} escenarios · informe: {out}")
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
