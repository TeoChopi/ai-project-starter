"""Requisitos y épicas: qué cambios de un texto a otro solo puede decidir una persona.

Es la definición común del hook (`policy.py`) y de la puerta de CI (`gate.py`). Si cada capa
tuviera la suya, lo que una deja pasar tampoco lo vería la otra.
"""
from __future__ import annotations

import json
from typing import Dict, List, Set

from .project import read_requirements

# Un requisito aprobado puede volver aquí sin aviso: ninguna tarea avanza con él hasta que se apruebe otra vez.
PENDING_REQUIREMENT = {"propuesto", "propuesta", "proposed", "pendiente", "borrador", "draft", "en revisión", "in_review"}
UNAPPROVED_EPIC = {"proposed", "dropped"}


def requirement_changes(old_text: str, new_text: str) -> Dict[str, List[str]]:
    """IDs afectados por cada tipo de cambio (solo los tipos con alguno):

    - approved: pasa a aprobado o nace así.
    - unmarked: se queda sin columna Estado. `aps validate` lo admite, así que contaría como aprobado.
    - edited: cambia un requisito aprobado sin devolverlo a Propuesto.
    - withdrawn: un requisito aprobado desaparece o pasa a un estado final.
    """
    old = [r for r in read_requirements(old_text) if not r.is_placeholder]
    new = [r for r in read_requirements(new_text) if not r.is_placeholder]
    approved = {r.id for r in old if r.is_approved}
    approved_rows = {(r.id, r.text) for r in old if r.is_approved}
    unmarked = {r.id for r in old if r.status is None}

    changes: Dict[str, Set[str]] = {"approved": set(), "unmarked": set(), "edited": set(), "withdrawn": set(approved)}
    for r in new:
        if r.is_approved or r.status is None or r.status.strip().lower() in PENDING_REQUIREMENT:
            changes["withdrawn"].discard(r.id)
        if r.id in approved:
            if (r.is_approved or r.status is None) and (r.id, r.text) not in approved_rows:
                changes["edited"].add(r.id)
        elif r.is_approved:
            changes["approved"].add(r.id)
        elif r.status is None and r.id not in unmarked:
            changes["unmarked"].add(r.id)
    return {kind: sorted(ids) for kind, ids in changes.items() if ids}


def _live_epics(text: str) -> Set[str]:
    """IDs de las épicas con las que ya se puede trabajar. Lo que no sea válido lo rechaza `aps validate`."""
    try:
        epics = json.loads(text)["epics"]
    except (ValueError, KeyError, TypeError):
        return set()
    return {str(e.get("id")) for e in epics if isinstance(e, dict) and e.get("status") not in UNAPPROVED_EPIC}


def approved_epics(old_text: str, new_text: str) -> List[str]:
    """Épicas que pasan a aprobadas, nacen así o empiezan sin que nadie las haya aprobado."""
    return sorted(_live_epics(new_text) - _live_epics(old_text))
