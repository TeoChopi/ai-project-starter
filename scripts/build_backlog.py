#!/usr/bin/env python3
"""Validate task JSON files and export a consolidated JSON + CSV backlog."""
from __future__ import annotations
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DELIVERY = ROOT / "docs" / "06-delivery"
TASK_DIR = DELIVERY / "tasks"
EPICS_FILE = DELIVERY / "epics.json"
OUT_DIR = ROOT / "build"
ID_RE = re.compile(r"^[A-Z][A-Z0-9_-]*-[0-9]{3,}$")
STATUSES = {"backlog", "needs_definition", "ready", "in_progress", "automated_validation", "human_review", "done", "blocked"}
PRIORITIES = {"critical", "high", "medium", "low"}
TYPES = {"story", "task", "bug", "spike", "test", "chore"}
REQUIRED = ["id", "epic_id", "title", "type", "status", "priority", "description", "requirement_ids", "dependency_ids", "affected_components", "acceptance_criteria", "test_plan", "execution", "definition_of_done"]


def error(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)


def main() -> int:
    if not TASK_DIR.exists():
        error(f"No existe el directorio de tareas: {TASK_DIR}")
        return 2
    try:
        epic_data = json.loads(EPICS_FILE.read_text(encoding="utf-8"))
        epics = epic_data.get("epics", [])
        epic_ids = {e.get("id") for e in epics}
    except Exception as exc:
        error(f"No se puede leer epics.json: {exc}")
        return 2

    tasks = []
    problems = []
    for path in sorted(TASK_DIR.glob("*.json")):
        if path.name == "TASK-000-template.json":
            continue
        try:
            task = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            problems.append(f"{path.relative_to(ROOT)}: JSON inválido: {exc}")
            continue
        if not isinstance(task, dict):
            problems.append(f"{path.name}: el contenido debe ser un objeto JSON")
            continue
        for key in REQUIRED:
            if key not in task:
                problems.append(f"{path.name}: falta el campo obligatorio '{key}'")
        task_id = task.get("id")
        if task_id and path.stem != task_id:
            problems.append(f"{path.name}: el nombre del archivo debe coincidir con el ID '{task_id}.json'")
        if task_id and not ID_RE.match(task_id):
            problems.append(f"{path.name}: ID no válido '{task_id}' (ejemplo: TASK-001)")
        if task.get("type") not in TYPES:
            problems.append(f"{path.name}: type debe ser uno de {sorted(TYPES)}")
        if task.get("status") not in STATUSES:
            problems.append(f"{path.name}: status debe ser uno de {sorted(STATUSES)}")
        if task.get("priority") not in PRIORITIES:
            problems.append(f"{path.name}: priority debe ser uno de {sorted(PRIORITIES)}")
        if task.get("epic_id") not in epic_ids:
            problems.append(f"{path.name}: epic_id '{task.get('epic_id')}' no existe en epics.json")
        for field in ("requirement_ids", "dependency_ids", "affected_components", "acceptance_criteria", "test_plan", "definition_of_done"):
            if field in task and not isinstance(task[field], list):
                problems.append(f"{path.name}: '{field}' debe ser una lista")
        if isinstance(task.get("acceptance_criteria"), list) and not task["acceptance_criteria"]:
            problems.append(f"{path.name}: acceptance_criteria no puede estar vacía")
        if isinstance(task.get("test_plan"), list) and not task["test_plan"]:
            problems.append(f"{path.name}: test_plan no puede estar vacío")
        if isinstance(task.get("execution"), dict):
            for k in ("agent_role", "instructions", "allowed_scope", "forbidden_scope"):
                if k not in task["execution"]:
                    problems.append(f"{path.name}: falta execution.{k}")
        elif "execution" in task:
            problems.append(f"{path.name}: execution debe ser un objeto")
        if task.get("status") == "ready":
            if not task.get("acceptance_criteria") or not task.get("test_plan") or not task.get("execution", {}).get("instructions"):
                problems.append(f"{path.name}: una tarea ready necesita criterios, plan de pruebas e instrucciones")
        tasks.append(task)

    ids = [t.get("id") for t in tasks if t.get("id")]
    seen = set()
    for task_id in ids:
        if task_id in seen:
            problems.append(f"ID duplicado: {task_id}")
        seen.add(task_id)
    task_ids = set(ids)
    graph = {}
    for task in tasks:
        tid = task.get("id")
        deps = task.get("dependency_ids", [])
        graph[tid] = deps if isinstance(deps, list) else []
        for dep in graph[tid]:
            if dep not in task_ids:
                problems.append(f"{tid}: dependencia inexistente '{dep}'")
            if dep == tid:
                problems.append(f"{tid}: una tarea no puede depender de sí misma")

    # Detect dependency cycles (DFS).
    visiting, visited = set(), set()
    def visit(node):
        if node in visiting:
            return True
        if node in visited:
            return False
        visiting.add(node)
        for nxt in graph.get(node, []):
            if nxt in graph and visit(nxt):
                return True
        visiting.remove(node)
        visited.add(node)
        return False
    for node in graph:
        if visit(node):
            problems.append("Se ha detectado un ciclo en las dependencias del backlog")
            break

    if problems:
        for p in problems:
            error(p)
        print(f"Validación fallida: {len(problems)} problema(s).", file=sys.stderr)
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    consolidated = {
        "project_id": epic_data.get("project_id", "PROJECT-KEY"),
        "generated_from": "docs/06-delivery/epics.json + docs/06-delivery/tasks/*.json",
        "epics": epics,
        "tasks": tasks,
    }
    (OUT_DIR / "backlog.json").write_text(json.dumps(consolidated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    fields = ["id", "epic_id", "title", "type", "status", "priority", "description", "requirement_ids", "dependency_ids", "affected_components", "acceptance_criteria", "test_plan"]
    with (OUT_DIR / "backlog.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for task in tasks:
            row = dict(task)
            for key in ("requirement_ids", "dependency_ids", "affected_components", "acceptance_criteria", "test_plan"):
                row[key] = json.dumps(row.get(key, []), ensure_ascii=False)
            writer.writerow(row)
    print(f"OK: {len(epics)} épica(s), {len(tasks)} tarea(s).")
    print(f"Generado: {OUT_DIR / 'backlog.json'}")
    print(f"Generado: {OUT_DIR / 'backlog.csv'}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
