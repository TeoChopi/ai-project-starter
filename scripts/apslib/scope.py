"""Alcance aprobado de una tarea: qué campos lo forman, cuándo está vigente y cuál es su huella.

Las huellas las escribe `aps approve`. La del alcance la comprueban `aps validate` y el hook: cambiarlo
obliga a volver a aprobar sea cual sea el camino de estados. La de los tests bloqueados la compara la
puerta de CI, que avisa a la persona.
"""
from __future__ import annotations

import hashlib
import json
from typing import Dict, List, Optional

from .project import AGENT_WRITABLE_FIELDS_WHEN_LOCKED, LOCKED_STATUSES, fold, match_glob

DRAFT_STATUSES = {"backlog", "needs_definition"}  # se está definiendo: para trabajar en ella falta aprobarla
NOT_SCOPE = AGENT_WRITABLE_FIELDS_WHEN_LOCKED | {"approvals"}
# El esquema y su versión no son alcance: migrar una tarea no debe invalidar su aprobación.
NOT_IN_FINGERPRINT = NOT_SCOPE | {"$schema", "schema_version"}


def _canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def changed_fields(old: dict, new: dict) -> List[str]:
    # Se compara el texto, como hace la huella: para Python, 1, 1.0 y True son iguales.
    return sorted(k for k in set(old) | set(new) if k not in NOT_SCOPE and _canonical(old.get(k)) != _canonical(new.get(k)))


def scope_sha256(task: dict) -> str:
    """SHA-256 del JSON canónico del alcance. No cambies el formato: invalidaría las aprobaciones guardadas."""
    fields = {k: v for k, v in task.items() if k not in NOT_IN_FINGERPRINT and v is not None}  # null y ausente es lo mismo
    return hashlib.sha256(_canonical(fields).encode("utf-8", "surrogatepass")).hexdigest()


def _last_approval(task: dict, gate: str) -> Optional[dict]:
    approvals = task.get("approvals")
    entries = [a for a in approvals if isinstance(a, dict) and a.get("gate") == gate] if isinstance(approvals, list) else []
    return entries[-1] if entries else None


def ready_approval(task: dict) -> Optional[dict]:
    """La última aprobación del alcance (`gate: ready`), si la hay."""
    return _last_approval(task, "ready")


def done_approval(task: dict) -> Optional[dict]:
    """El último cierre (`gate: done`), si lo hay."""
    return _last_approval(task, "done")


def evidence_sha256(task: dict) -> str:
    """Huella de la evidencia con la que se cerró la tarea. No cambies el formato: invalidaría los cierres guardados."""
    return hashlib.sha256(_canonical(task.get("evidence") or []).encode("utf-8", "surrogatepass")).hexdigest()


# Quien trabaja en la tarea: lo que firman es suyo, no de una persona. Son los nombres de .claude/agents/.
AGENTS = {"architect", "claude", "claude-code", "code-reviewer", "developer", "general-purpose", "planner", "product-analyst", "qa", "security-reviewer", "test-author", "ux-designer"}


def is_person(name, approval: dict) -> bool:
    """¿Es alguien que aprueba, o que aprobaba? Sin lista de aprobadores (modo equipo), cualquiera que no sea un agente."""
    if not isinstance(name, str) or not name.strip():
        return False
    current = approvers(approval)
    return fold(name) in {fold(p) for p in current + approvers(approval, "former_approvers")} if current else fold(name) not in AGENTS


def approvers(approval: dict, key: str = "approvers") -> List[str]:
    """La lista, sin lo que esté mal escrito: eso lo dice `aps validate`, y aquí no puede tumbar el hook."""
    names = approval.get(key) if isinstance(approval, dict) else None
    return [n for n in names if isinstance(n, str)] if isinstance(names, list) else []


def new_human_evidence(old: dict, new: dict, approval: dict) -> List[dict]:
    """Evidencia que no estaba y que firma una persona. Las tareas de riesgo critical dependen de que la haya escrito ella."""
    before, after = ([e for e in task.get("evidence") if isinstance(e, dict)] if isinstance(task.get("evidence"), list) else [] for task in (old, new))
    # Sin lista de aprobadores no se sabe quién es quién: solo cuenta la comprobación manual, que es la que se exige.
    return [e for e in after if e not in before and is_person(e.get("by"), approval) and (approvers(approval) or e.get("type") == "manual_check")]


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


def locked_paths(task: dict):
    """El valor tal como está escrito, válido o no."""
    execution = task.get("execution")
    return execution.get("locked_paths") if isinstance(execution, dict) else None


def _patterns(task: dict) -> List[str]:
    patterns = locked_paths(task)
    return [p for p in patterns if isinstance(p, str)] if isinstance(patterns, list) else []


def locked_patterns(task: dict) -> List[str]:
    """Los locked_paths vigentes: los de una tarea aprobada. Lo mal formado ya lo rechaza `aps validate`."""
    return _patterns(task) if is_approved(task) else []


def tests_sha256(task: dict, tree: Dict[str, str]) -> Optional[str]:
    """Huella de los tests de locked_paths en un árbol de git ({ruta: id del objeto}). None si no bloquea ninguno."""
    patterns = _patterns(task)
    if not patterns:
        return None
    files = sorted(f"{oid} {path}" for path, oid in tree.items() if any(match_glob(path, p) for p in patterns))
    return hashlib.sha256("\n".join(files).encode("utf-8", "surrogateescape")).hexdigest()
