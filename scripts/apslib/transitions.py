"""Pasos entre estados de una tarea: cuáles son normales y qué hacer con un salto.

La puerta lee los estados commit a commit. Un salto no se arregla con más commits, así que solo es
inválido el que evita una aprobación humana; el resto lo puede aprobar la persona. El hook los evita antes.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

from . import gitutil
from .project import ACTIVE_STATUSES, HUMAN_ONLY_STATUSES, LOCKED_STATUSES, STATUSES
from .scope import DRAFT_STATUSES, is_approved

ALLOWED_TRANSITIONS = {
    "backlog": {"needs_definition", "ready", "blocked"},
    "needs_definition": {"backlog", "ready", "blocked"},
    "ready": {"in_progress", "needs_definition", "blocked", "backlog"},
    "in_progress": {"automated_validation", "blocked", "needs_definition", "ready"},
    "automated_validation": {"human_review", "in_progress", "blocked"},
    "human_review": {"done", "in_progress", "blocked"},
    "blocked": {"backlog", "needs_definition", "ready", "in_progress"},
    "done": {"in_progress"},
}


def is_allowed(before: str, after: str) -> bool:
    return after in ALLOWED_TRANSITIONS.get(before, set())


def skipped_approval(old: Optional[dict], past: List[str], after: str) -> Optional[str]:
    """Qué aprobación humana evita un paso, o None si no evita ninguna (como mucho, faltan estados de trabajo).

    `old` es la tarea en la base y `past`, sus estados en la rama hasta el actual.
    """
    before = past[-1]
    if is_allowed(before, after):
        # De blocked se vuelve a in_progress sin pasar por ready, pero una tarea nueva no puede estrenarse así.
        # Si ya existía sin aprobar, lo detecta `aps validate`: es un error hasta que una persona la aprueba.
        unapproved = old is None and before == "blocked" and after in ACTIVE_STATUSES and not _was_approved(old, past)
        return "nadie ha aprobado su alcance" if unapproved else None
    if before not in STATUSES or after not in STATUSES:
        return "ese estado no existe"
    if after == "done":
        return "nadie la ha dado por terminada desde human_review"
    if after in ACTIVE_STATUSES and not _was_approved(old, past):
        return "nadie ha aprobado su alcance"
    return None


def _was_approved(old: Optional[dict], past: List[str]) -> bool:
    """En `blocked` cuenta de dónde venía: se llega igual desde una tarea aprobada que desde una sin definir."""
    before = next((status for status in reversed(past) if status != "blocked"), None)
    return before in LOCKED_STATUSES if before else is_approved(old or {})


def committed_status(root: Path, rel: str, ref: str = "HEAD") -> Optional[str]:
    """Estado de la tarea en el último commit. None si no está en él, o si no se puede leer."""
    try:
        data = json.loads(gitutil.show(root, ref, f"./{rel}") or "{}")  # ./ = desde el proyecto, aunque el repositorio sea mayor
        return data.get("status")
    except (ValueError, AttributeError, OSError):
        return None


def commit_first(root: Path, rel: str, now: str, after: str) -> Optional[str]:
    """Qué falta para que el siguiente commit no registre un salto. None si no lo registraría."""
    last = committed_status(root, rel)
    if last is None:
        if after in DRAFT_STATUSES or not gitutil.is_repo(root):
            return None
        return f"aún no está en ningún commit; haz antes uno con el estado '{now}'"
    if last == after or last not in STATUSES or committed_status(root, rel, "MERGE_HEAD") == after:
        return None  # al fusionar otra rama, su estado ya está en un commit
    approval_pending = now == "ready" and last != "ready"  # `aps approve --no-commit`: sin commit, nadie verá que se aprobó
    if is_allowed(last, after) and not approval_pending:
        return None
    if now != last and is_allowed(now, after) or approval_pending:
        return f"en el último commit está en '{last}'; haz antes uno con el estado '{now}'"
    reachable = [s for s in STATUSES if is_allowed(last, s) and s not in HUMAN_ONLY_STATUSES]
    steps = [s for s in reachable if is_allowed(s, after)] or [s for s in reachable if s in ACTIVE_STATUSES]
    if not steps:
        return f"desde '{last}' no se puede llegar ahí en un paso"
    return f"desde '{last}' tiene que pasar antes por {' o '.join(steps)}, en su propio commit"
