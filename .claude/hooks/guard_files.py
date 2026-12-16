#!/usr/bin/env python3
"""PreToolUse (Edit|Write|MultiEdit|NotebookEdit): rutas protegidas, secretos, estados
humanos, campos bloqueados de tareas aprobadas, documentos aprobados y tests."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bootstrap as b  # noqa: E402

try:
    payload = b.read_payload()
    root = b.project_root(payload)
    b.import_apslib(root)
    from apslib.policy import decide_file_edit  # noqa: E402
    from apslib.project import Project  # noqa: E402

    decision = decide_file_edit(Project.load(root), payload.get("tool_name", ""), payload.get("tool_input") or {})
except SystemExit:
    raise
except Exception as exc:  # pragma: no cover - ruta de error
    b.fail_closed(f"{type(exc).__name__}: {exc}")
b.emit(decision)
