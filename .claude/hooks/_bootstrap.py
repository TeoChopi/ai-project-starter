"""Arranque común de los hooks: localiza el proyecto e importa scripts/apslib."""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


LOG = "aps-hooks.log"
LOG_MAX_BYTES = 1_000_000
_seen = {"tool": "?", "root": None}  # lo que hace falta para el registro


def project_root(payload: dict) -> Path:
    _seen["tool"] = str(payload.get("tool_name") or payload.get("hook_event_name") or "?")
    _seen["root"] = _find_root(payload)
    return _seen["root"]


def _find_root(payload: dict) -> Path:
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


def record(decision: str, reason: str) -> None:
    """Una línea en .claude/aps-hooks.log. Sin el comando ni el contenido: podrían llevar un secreto.

    Pase lo que pase aquí, la decisión del hook no cambia.
    """
    try:
        path = _seen["root"] / ".claude" / LOG
        if path.exists() and path.stat().st_size > LOG_MAX_BYTES:
            path.replace(path.with_name("aps-hooks.old.log"))
        line = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "tool": _seen["tool"][:60], "decision": decision, "reason": reason[:200]}
        with open(path, "a", encoding="ascii") as f:
            f.write(json.dumps(line) + "\n")
    except Exception:
        pass


def fail_closed(message: str) -> None:
    """Un hook de guarda que falla bloquea la acción (exit 2) en lugar de dejarla pasar."""
    record("error", message.split(":")[0])  # solo el tipo: el detalle puede citar el contenido
    print(
        f"[aps] El hook de políticas ha fallado y bloquea la acción por seguridad: {message}. "
        "No intentes rodearlo: informa a la persona responsable.",
        file=sys.stderr,
    )
    sys.exit(2)


def emit(decision) -> None:
    if decision is not None:
        record(decision.decision, decision.reason)
        print(json.dumps(decision.to_hook_output()))  # en ASCII: si no se pudiera imprimir, el hook fallaría sin bloquear
    sys.exit(0)
