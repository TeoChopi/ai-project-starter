"""Arranque común de los hooks: localiza el proyecto e importa scripts/apslib."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def project_root(payload: dict) -> Path:
    start = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()).resolve()
    for candidate in [start, *start.parents]:
        if (candidate / "ai-project.json").exists():
            return candidate
    return start


def read_payload() -> dict:
    raw = sys.stdin.read()
    return json.loads(raw) if raw.strip() else {}


def import_apslib(root: Path) -> None:
    sys.path.insert(0, str(root / "scripts"))


def fail_closed(message: str) -> None:
    """Un hook de guarda que falla bloquea la acción (exit 2) en lugar de dejarla pasar."""
    print(
        f"[aps] El hook de políticas ha fallado y bloquea la acción por seguridad: {message}. "
        "No intentes rodearlo: informa a la persona responsable.",
        file=sys.stderr,
    )
    sys.exit(2)


def emit(decision) -> None:
    if decision is not None:
        print(json.dumps(decision.to_hook_output()))  # en ASCII: si no se pudiera imprimir, el hook fallaría sin bloquear
    sys.exit(0)
