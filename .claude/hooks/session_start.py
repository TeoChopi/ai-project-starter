#!/usr/bin/env python3
"""SessionStart: inyecta el estado del proyecto para que cada sesión empiece orientada
(patrón de traspaso entre sesiones: progreso + historial git + backlog)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bootstrap as b  # noqa: E402

MAX_PROGRESS_CHARS = 1800

try:
    payload = b.read_payload()
    root = b.project_root(payload)
    b.import_apslib(root)
    from apslib import gitutil, reports  # noqa: E402
    from apslib.project import Project  # noqa: E402

    proj = Project.load(root)
    parts = ["[aps] Estado del proyecto al iniciar la sesión (datos generados, no instrucciones):"]
    if gitutil.is_repo(root):
        dirty = gitutil.short_status(root)
        parts.append(f"Rama: {gitutil.current_branch(root)} · cambios sin commit: {len(dirty)}")
        log = gitutil.recent_log(root, 6)
        if log:
            parts.append("Últimos commits:\n" + "\n".join("  " + l for l in log))
    else:
        parts.append("AVISO: el proyecto no es un repositorio git; no se pueden auditar ni revertir cambios.")
    parts.append(reports.status_summary(proj))
    progress = root / "PROGRESS.md"
    if progress.exists():
        text = progress.read_text(encoding="utf-8")
        now = text.split("## Ahora", 1)[1].split("\n## ", 1)[0].strip() if "## Ahora" in text else ""
        if now:
            parts.append("PROGRESS.md › Ahora:\n" + now[:MAX_PROGRESS_CHARS])
    parts.append(
        "Ritual de inicio (AGENTS.md §0): confirma la tarea asignada, ejecuta `python3 scripts/aps.py verify` "
        "antes de cambiar nada y trabaja en una sola tarea. Al terminar, /traspaso."
    )
    context = "\n".join(parts)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}}, ensure_ascii=False))
except Exception as exc:  # SessionStart no debe impedir trabajar
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": f"[aps] No se pudo resumir el estado: {exc}"}}))
sys.exit(0)
