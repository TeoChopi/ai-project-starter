"""Alcance aprobado de una tarea: qué campos lo forman, cuándo está vigente y cuál es su huella.

La huella la escribe `aps approve` y la comprueban `aps validate` y el hook. Así, cambiar el
alcance obliga a volver a aprobar sea cual sea el camino de estados que siga la tarea.
"""
from __future__ import annotations

import hashlib
import json
from typing import List, Optional

from .project import AGENT_WRITABLE_FIELDS_WHEN_LOCKED, LOCKED_STATUSES

NOT_SCOPE = AGENT_WRITABLE_FIELDS_WHEN_LOCKED | {"approvals"}
# La versión del esquema no es alcance: migrar una tarea no debe invalidar su aprobación.
NOT_IN_FINGERPRINT = NOT_SCOPE | {"schema_version"}


def changed_fields(old: dict, new: dict) -> List[str]:
    return sorted(k for k in set(old) | set(new) if k not in NOT_SCOPE and old.get(k) != new.get(k))


def scope_sha256(task: dict) -> str:
    """SHA-256 del JSON canónico del alcance. No cambies el formato: invalidaría las aprobaciones guardadas."""
    fields = {k: v for k, v in task.items() if k not in NOT_IN_FINGERPRINT and v is not None}  # null y ausente es lo mismo
    canonical = json.dumps(fields, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8", "surrogatepass")).hexdigest()


def ready_approval(task: dict) -> Optional[dict]:
    """La última aprobación del alcance (`gate: ready`), si la hay."""
    approvals = task.get("approvals")
    entries = [a for a in approvals if isinstance(a, dict) and a.get("gate") == "ready"] if isinstance(approvals, list) else []
    return entries[-1] if entries else None


def changed_since_approval(task: dict) -> bool:
    """El alcance no es el que se aprobó. Sin huella (aprobaciones de la v2.2.0 o anteriores) no se puede saber."""
    approved = (ready_approval(task) or {}).get("scope_sha256")
    return bool(approved) and approved != scope_sha256(task)


def is_approved(task: dict) -> bool:
    """Una persona aprobó su alcance, y la tarea puede seguir adelante sin que lo vuelva a mirar.

    Por eso cuenta también `blocked`: de ahí se vuelve a `in_progress` sin pasar otra vez por `ready`.
    """
    status = task.get("status")
    if status == "blocked":
        return ready_approval(task) is not None
    return isinstance(status, str) and status in LOCKED_STATUSES


def locked_patterns(task: dict) -> List[str]:
    """Los locked_paths vigentes: los de una tarea aprobada. Lo mal formado ya lo rechaza `aps validate`."""
    execution = task.get("execution")
    patterns = execution.get("locked_paths") if isinstance(execution, dict) else None
    return [p for p in patterns if isinstance(p, str)] if isinstance(patterns, list) and is_approved(task) else []
