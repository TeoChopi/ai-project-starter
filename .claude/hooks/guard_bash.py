#!/usr/bin/env python3
"""PreToolUse (Bash): push forzado o a ramas protegidas, saltarse hooks, aprobar o
fusionar PR, ejecutar scripts remotos, leer secretos, escribir rutas protegidas,
borrar tests, publicar y la puerta de dependencias."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bootstrap as b  # noqa: E402

try:
    payload = b.read_payload()
    root = b.project_root(payload)
    b.import_apslib(root)
    from apslib.policy import decide_bash  # noqa: E402
    from apslib.project import Project  # noqa: E402

    decision = decide_bash(Project.load(root), (payload.get("tool_input") or {}).get("command", ""), cwd=payload.get("cwd"))
except SystemExit:
    raise
except Exception as exc:  # pragma: no cover - ruta de error
    b.fail_closed(f"{type(exc).__name__}: {exc}")
b.emit(decision)
