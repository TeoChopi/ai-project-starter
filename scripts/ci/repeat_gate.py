#!/usr/bin/env python3
"""Repite el job `approval-gate` de la PR cuando cambia una revisión (modo equipo).

Lo ejecuta `.github/workflows/review.yml`. La puerta lee las revisiones al ejecutarse, así que basta con repetirla:
el resultado nuevo sustituye al anterior, porque es el mismo job de la misma ejecución.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from approval_gate import _api, _api_ok  # noqa: E402

WORKFLOW, JOB = ".github/workflows/governance.yml", "approval-gate"
WAIT_SECONDS, PAUSE_SECONDS = 15 * 60, 10


def last_run(repo: str, number: int, head_sha: str, token: str) -> Optional[dict]:
    """La última ejecución de governance para esta PR en ese commit. Dos PR pueden tener el mismo commit."""
    found = _api(f"/repos/{repo}/actions/runs?event=pull_request&head_sha={head_sha}&per_page=100", token) or {}
    runs = [r for r in found.get("workflow_runs", []) if str(r.get("path", "")).split("@")[0] == WORKFLOW
            and number in [p.get("number") for p in r.get("pull_requests") or [{"number": number}]]]  # desde un fork, la lista llega vacía
    return max(runs, key=lambda r: r.get("run_number", 0), default=None)


def main() -> int:
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    repo, token = os.environ["GITHUB_REPOSITORY"], os.environ.get("GITHUB_TOKEN", "")
    pr = event["pull_request"]
    by_hand = "Repítelo a mano: en la PR, pestaña Checks → governance → approval-gate → Re-run job."
    deadline = time.monotonic() + WAIT_SECONDS
    while True:  # GitHub no deja repetir un job mientras su ejecución está en marcha
        run = last_run(repo, pr["number"], pr["head"]["sha"], token)
        if run and run.get("status") == "completed":
            break
        if time.monotonic() > deadline:
            print(f"::error::{'governance no ha terminado' if run else 'No hay ninguna ejecución de governance en este commit'}. {by_hand}")
            return 1
        time.sleep(PAUSE_SECONDS)
    jobs = (_api(f"/repos/{repo}/actions/runs/{run['id']}/jobs?filter=latest&per_page=100", token) or {}).get("jobs", [])
    job = next((j for j in jobs if j.get("name") == JOB), None)
    if job is None or not _api_ok(f"/repos/{repo}/actions/jobs/{job['id']}/rerun", token, method="POST"):
        print(f"::error::No se ha podido repetir {JOB} (en una PR desde un fork, el token es de solo lectura). {by_hand}")
        return 1
    print(f"Repetido {JOB}: su resultado tendrá en cuenta la revisión nueva.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
