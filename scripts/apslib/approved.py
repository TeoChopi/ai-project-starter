"""Requisitos y épicas: qué cambios de un texto a otro solo puede decidir una persona.

Es la definición común del hook (`policy.py`) y de la puerta de CI (`gate.py`). Si cada capa
tuviera la suya, lo que una deja pasar tampoco lo vería la otra.
"""
from __future__ import annotations

import json
from typing import Dict, List, Set, Tuple

from .project import Requirement, read_requirements

# Un requisito aprobado puede volver aquí sin aviso: ninguna tarea avanza con él hasta que se apruebe otra vez.
PENDING_REQUIREMENT = {"propuesto", "propuesta", "proposed", "pendiente", "borrador", "draft", "en revisión", "in_review"}
UNAPPROVED_EPIC = {"proposed", "dropped"}


def _conflict_sides(text: str) -> List[str]:
    """Cómo queda el texto con cada lado de sus conflictos de fusión. Vacío si no tiene ninguno completo."""
    sides: Tuple[List[str], List[str]] = ([], [])
    where, complete = "fuera", False
    for line in text.splitlines(keepends=True):  # línea a línea: con una expresión regular, muchas marcas sin cerrar tardan minutos
        mark = line[:7]
        if mark == "<<<<<<<":
            where = "ours"
        elif mark == "|||||||" and where == "ours":
            where = "base"
        elif mark == "=======" and where in ("ours", "base"):
            where = "theirs"
        elif mark == ">>>>>>>" and where == "theirs":
            where, complete = "fuera", True
        else:
            if where in ("fuera", "ours"):
                sides[0].append(line)
            if where in ("fuera", "theirs"):
                sides[1].append(line)
    return ["".join(side) for side in sides] if complete else []


def has_conflict(text: str) -> bool:
    return bool(_conflict_sides(text))


def _before(text: str) -> List[str]:
    """Lo que ya había. Con un conflicto, sus dos lados: conservar lo aprobado en cualquiera de ellos no es aprobar nada nuevo."""
    return _conflict_sides(text) or [text]


def _after(text: str) -> List[str]:
    """Lo que queda. El texto tal cual siempre cuenta, también con marcas: es lo que lee el resto del sistema."""
    return [text] + _conflict_sides(text)


def _requirements(versions: List[str]) -> List[Requirement]:
    return [r for version in versions for r in read_requirements(version) if not r.is_placeholder]


def requirement_changes(old_text: str, new_text: str) -> Dict[str, List[str]]:
    """IDs afectados por cada tipo de cambio (solo los tipos con alguno):

    - approved: pasa a aprobado o nace así.
    - unmarked: se queda sin columna Estado. `aps validate` lo admite, así que contaría como aprobado
      y sus siguientes cambios ya no se verían como cambios en algo aprobado.
    - edited: cambia un requisito aprobado, o la cabecera de su tabla, sin devolverlo a Propuesto.
    - withdrawn: un requisito aprobado desaparece o pasa a un estado final.
    """
    old, new = _requirements(_before(old_text)), _requirements(_after(new_text))
    approved = {r.id for r in old if r.is_approved}
    approved_rows = {(r.id, r.header, r.text) for r in old if r.is_approved}
    unmarked = {r.id for r in old if r.status is None}

    changes: Dict[str, Set[str]] = {"approved": set(), "unmarked": set(), "edited": set()}
    # Lo que se lee en el texto tal cual también cuenta: si no, unas marcas de conflicto esconderían lo que se quita.
    changes["withdrawn"] = approved | {r.id for r in _requirements([old_text]) if r.is_approved}
    for r in new:
        if r.is_approved or r.status is None or r.status.strip().lower() in PENDING_REQUIREMENT:
            changes["withdrawn"].discard(r.id)
        if r.status is None:
            if r.id not in unmarked:
                changes["unmarked"].add(r.id)
        elif r.is_approved and r.id not in approved:
            changes["approved"].add(r.id)
        elif r.is_approved and (r.id, r.header, r.text) not in approved_rows:
            changes["edited"].add(r.id)
    return {kind: sorted(ids) for kind, ids in changes.items() if ids}


def _live_epics(versions: List[str]) -> Dict[str, Set[Tuple[str, str]]]:
    """Título y descripción de las épicas con las que ya se puede trabajar. Lo que no sea válido lo rechaza `aps validate`."""
    live: Dict[str, Set[Tuple[str, str]]] = {}
    for version in versions:
        try:
            epics = json.loads(version)["epics"]
        except (ValueError, KeyError, TypeError):
            continue
        for e in epics if isinstance(epics, list) else []:
            if isinstance(e, dict) and str(e.get("status")) not in UNAPPROVED_EPIC:
                live.setdefault(str(e.get("id")), set()).add((str(e.get("title")), str(e.get("description"))))
    return live


def epic_changes(old_text: str, new_text: str) -> Dict[str, List[str]]:
    """Igual que con los requisitos: approved (también si empieza sin aprobar) y edited (título o descripción)."""
    old, new = _live_epics(_before(old_text)), _live_epics(_after(new_text))
    changes = {"approved": sorted(set(new) - set(old)), "edited": sorted(i for i in new if i in old and not new[i] <= old[i])}
    return {kind: ids for kind, ids in changes.items() if ids}
