"""Cómo se lee el resultado de los comandos del producto (`verify.commands`).

Las tareas de tests van primero y se fusionan en rojo: hasta que se implementa lo que piden, el producto falla
a propósito. Sin distinguirlo, un check obligatorio impediría fusionarlas.
"""
from __future__ import annotations

from typing import Dict, List

from .scope import is_approved

FINISHED = {"automated_validation", "human_review", "done"}  # quien la hizo dice que ya funciona


def finished(tasks: List[dict]) -> List[str]:
    return [str(t.get("id")) for t in tasks if t.get("status") in FINISHED]


def expected_red(tasks: List[dict]) -> Dict[str, List[str]]:
    """{tarea de tests que se entregó en rojo: tareas que la pondrán en verde y aún no han terminado}."""
    red: Dict[str, List[str]] = {}
    for test in tasks:
        delivered_red = any(isinstance(e, dict) and e.get("verdict") == "FAIL" for e in test.get("evidence") or [])
        if test.get("type") != "test" or test.get("status") not in FINISHED or not delivered_red:
            continue
        waiting = [t for t in tasks if test.get("id") in (t.get("dependency_ids") or [])]
        pending = [t for t in waiting if t.get("status") not in FINISHED]
        if len(pending) < len(waiting):
            # Alguna ya dice que los puso en verde. Las demás solo cuentan si las ha aprobado una persona:
            # si no, bastaría con crear otra tarea que dependa de los tests para que un fallo pareciera esperado.
            pending = [t for t in pending if is_approved(t)]
        if pending:
            red[str(test.get("id"))] = [str(t.get("id")) for t in pending]
    return red
