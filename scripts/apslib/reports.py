"""Exportaciones e informes: backlog JSON/CSV seguro, trazabilidad, tablero y métricas."""
from __future__ import annotations

import csv
import io
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from . import gitutil
from .project import ACTIVE_STATUSES, STATUSES, Project, task_index
from .rules import lint_instructions

CSV_DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "＝", "＋", "－", "＠")
BOARD_START = "<!-- aps:board:start -->"
BOARD_END = "<!-- aps:board:end -->"


def csv_safe(value) -> str:
    """Neutraliza inyección de fórmulas (CWE-1236) en hojas de cálculo e importadores."""
    if isinstance(value, (list, dict)):
        value = json.dumps(value, ensure_ascii=False)
    text = "" if value is None else str(value)
    if text.startswith(CSV_DANGEROUS_PREFIXES):
        return "'" + text
    return text


def export_backlog(project: Project, out_dir: Path) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    epics, _ = project.load_epics()
    tasks = [t.data for t in project.load_tasks() if t.data]
    consolidated = {
        "project_id": (epics or {}).get("project_id", project.cfg("project_id")),
        "generated_from": "docs/06-delivery/epics.json + task_dirs de ai-project.json",
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "epics": (epics or {}).get("epics", []),
        "tasks": tasks,
    }
    jpath = out_dir / "backlog.json"
    jpath.write_text(json.dumps(consolidated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    fields = ["id", "epic_id", "spec_id", "title", "type", "status", "priority", "risk", "description",
              "requirement_ids", "dependency_ids", "affected_components", "acceptance_criteria", "test_plan", "branch", "pr"]
    cpath = out_dir / "backlog.csv"
    with cpath.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh, quoting=csv.QUOTE_ALL)
        writer.writerow(fields)
        for t in tasks:
            writer.writerow([csv_safe(t.get(f)) for f in fields])
    return [jpath, cpath]


def traceability(project: Project) -> str:
    registry, _ = project.requirements()
    tasks = [t.data for t in project.load_tasks() if t.data]
    by_req: Dict[str, List[dict]] = defaultdict(list)
    for t in tasks:
        for r in t.get("requirement_ids", []) or []:
            by_req[r].append(t)
    lines = [
        "# Matriz de trazabilidad (generada)",
        "",
        "> Generada por `python3 scripts/aps.py trace`. No la edites a mano.",
        "",
        "| Requisito | Estado req. | Origen | Tarea | Estado tarea | Criterios | Evidencia PASS |",
        "|---|---|---|---|---|---|---|",
    ]
    uncovered = []
    for rid in sorted(registry, key=lambda x: (x.split("-")[0], int(x.split("-")[1]))):
        req = registry[rid]
        linked = by_req.get(rid, [])
        if not linked:
            lines.append(f"| {rid} | {req.status or '-'} | {req.file} | — | — | — | — |")
            if req.is_approved:
                uncovered.append(rid)
            continue
        for t in linked:
            acs = [a.get("id") for a in t.get("acceptance_criteria", []) or []]
            passed = sorted({ac for ev in t.get("evidence", []) or [] if ev.get("verdict") == "PASS" for ac in ev.get("ac_ids", []) or []})
            lines.append(f"| {rid} | {req.status or '-'} | {req.file} | {t.get('id')} | {t.get('status')} | {', '.join(acs)} | {', '.join(passed) or '—'} |")
    lines += ["", "## Cobertura", ""]
    if uncovered:
        lines.append("Requisitos aprobados sin tarea: " + ", ".join(uncovered))
    else:
        lines.append("Todos los requisitos aprobados tienen al menos una tarea.")
    orphan = [t.get("id") for t in tasks if t.get("type") in {"story", "task"} and not t.get("requirement_ids")]
    if orphan:
        lines.append("")
        lines.append("Historias/tareas sin requisito: " + ", ".join(orphan))
    return "\n".join(lines) + "\n"


def board_markdown(project: Project) -> str:
    tasks = [t.data for t in project.load_tasks() if t.data]
    counts = Counter(t.get("status") for t in tasks)
    order = {s: i for i, s in enumerate(STATUSES)}
    rows = sorted(tasks, key=lambda t: (order.get(t.get("status"), 99), t.get("id", "")))
    out = [
        BOARD_START,
        "_Generado por `python3 scripts/aps.py status --write`. Fuente: las tareas JSON._",
        "",
        " · ".join(f"{s}: {counts.get(s, 0)}" for s in STATUSES),
        "",
        "| Tarea | Estado | Riesgo | Bloqueo / nota | Rama |",
        "|---|---|---|---|---|",
    ]
    def cell(value, size: int) -> str:  # una «|» o un salto de línea romperían la tabla
        return " ".join(str(value or "").split())[:size].replace("|", "\\|")

    for t in rows:
        if t.get("status") == "done":
            continue
        note = (t.get("notes") or "").replace("|", "/").replace("\n", " ")[:80] if t.get("status") in {"blocked", "needs_definition"} else ""
        out.append(f"| {t.get('id')} — {cell(t.get('title'), 50)} | {t.get('status')} | {t.get('risk', 'medium')} | {note} | {cell(t.get('branch'), 200)} |")
    out.append(BOARD_END)
    return "\n".join(out)


def write_board(project: Project, progress: Path) -> bool:
    if not progress.exists():
        return False
    text = progress.read_text(encoding="utf-8")
    board = board_markdown(project)
    if BOARD_START in text and BOARD_END in text:
        pre, rest = text.split(BOARD_START, 1)
        _, post = rest.split(BOARD_END, 1)
        new = pre + board + post
    else:
        new = text.rstrip() + "\n\n## Tablero\n\n" + board + "\n"
    if new != text:
        progress.write_text(new, encoding="utf-8")
    return True


def _short(text: str, limit: int = 60) -> str:
    """Recorta un título sin partir palabras y marca el corte con «…»."""
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def _label(task: dict) -> str:
    """El resumen se inyecta al abrir sesión: un título o un id con una orden no debe llegar al agente."""
    tid, title = (" ".join(str(task.get(key, "")).split()) for key in ("id", "title"))
    tid = "(id omitido)" if lint_instructions(tid).errors else tid
    title = "(título omitido: parece una orden dirigida al agente)" if lint_instructions(title).errors else _short(title)
    return f"{tid} ({task.get('status')}) {title}"


def status_summary(project: Project, max_items: int = 8) -> str:
    # Un estado que no es un texto lo explica `aps validate`; aquí no puede dejar la sesión sin resumen.
    tasks = [t.data for t in project.load_tasks() if t.data and isinstance(t.data.get("status"), str)]
    counts = Counter(t.get("status") for t in tasks)
    lines = ["Tareas: " + ", ".join(f"{s}={counts[s]}" for s in STATUSES if counts.get(s))]
    for label, wanted in (("En curso", ACTIVE_STATUSES), ("Bloqueadas", {"blocked"}), ("Listas", {"ready"})):
        items = [t for t in tasks if t.get("status") in wanted]
        if items:
            lines.append(f"{label}: " + "; ".join(_label(t) for t in items[:max_items]))
    return "\n".join(lines) if tasks else "Tareas: ninguna todavía."


def metrics(project: Project) -> dict:
    """Métricas del sistema a partir del historial git de las tareas."""
    root = project.root
    if not gitutil.is_repo(root):
        return {"error": "no es un repositorio git"}
    result = {"tasks": {}, "summary": {}}
    rework_total = 0
    cycle_days: List[float] = []
    first_pass = 0
    finished = 0
    for t in project.load_tasks():
        rel = t.rel
        log = gitutil.git(root, "log", "--follow", "--format=%H %ct", "--", rel, check=False).splitlines()
        history = []
        for line in reversed(log):
            sha, ts = line.split()
            content = gitutil.show(root, sha, rel)
            try:
                status = json.loads(content).get("status") if content else None
            except Exception:
                status = None
            if status and (not history or history[-1][0] != status):
                history.append((status, int(ts)))
        statuses = [s for s, _ in history]
        rework = sum(1 for a, b in zip(statuses, statuses[1:]) if a in {"automated_validation", "human_review"} and b == "in_progress")
        rework_total += rework
        ready_ts = next((ts for s, ts in history if s == "ready"), None)
        done_ts = next((ts for s, ts in history if s == "done"), None)
        entry = {"history": statuses, "rework": rework}
        if ready_ts and done_ts and done_ts >= ready_ts:
            days = round((done_ts - ready_ts) / 86400, 2)
            entry["cycle_days"] = days
            cycle_days.append(days)
        if "done" in statuses:
            finished += 1
            if rework == 0:
                first_pass += 1
        result["tasks"][t.data.get("id") if t.data else rel] = entry
    result["summary"] = {
        "tasks_done": finished,
        "first_pass_acceptance": round(first_pass / finished, 2) if finished else None,
        "rework_loops": rework_total,
        "median_cycle_days": sorted(cycle_days)[len(cycle_days) // 2] if cycle_days else None,
    }
    return result
