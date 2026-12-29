"""Cómo se lee el resultado de los comandos del producto (`verify.commands`).

Las tareas de tests van primero y se fusionan en rojo: hasta que se implementa lo que piden, el producto falla
a propósito. Sin distinguirlo, un check obligatorio impediría fusionarlas.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

FINISHED = {"automated_validation", "human_review", "done"}  # quien la hizo dice que ya funciona


def finished(tasks: List[dict]) -> List[str]:
    return [str(t.get("id")) for t in tasks if t.get("status") in FINISHED]


def _delivered_red(task: dict) -> bool:
    """Una tarea de tests terminada cuya evidencia es el rojo. El veredicto de un revisor no cuenta."""
    evidence = [e for e in task.get("evidence") or [] if isinstance(e, dict) and e.get("type") != "review"]
    return task.get("type") == "test" and task.get("status") in FINISHED and any(e.get("verdict") == "FAIL" for e in evidence)


def explain_failure(tasks: List[dict], only_last_failed: bool) -> Tuple[bool, str]:
    """(si el fallo es el esperado, qué decirle a la persona). Los tests van en el último comando.

    Cuenta cualquier tarea sin terminar que dependa de los tests, aprobada o no: la segunda de dos implementaciones
    encadenadas no se puede aprobar hasta que se fusione la primera, y esta no se fusionaría con el check en rojo.
    """
    waiting: Dict[str, List[str]] = {}
    orphans = []
    for test in filter(_delivered_red, tasks):
        dependents = [t for t in tasks if test.get("id") in (t.get("dependency_ids") or [])]
        pending = [str(t.get("id")) for t in dependents if t.get("status") not in FINISHED]
        if pending:
            waiting[str(test.get("id"))] = pending
        elif not dependents:
            orphans.append(str(test.get("id")))
    if waiting:
        why = "; ".join(f"los tests de {test} esperan a {', '.join(pending)}" for test, pending in waiting.items())
        if not only_last_failed:
            return False, f"Hay tests en rojo a propósito ({why}), pero solo se acepta que falle el último comando de verify.commands, y sin agotar su tiempo. Pon ahí los tests. Si lo que falla antes también mira los tests (tsc, mypy), únelo al último con &&."
        claims = [str(t.get("id")) for t in tasks if t.get("status") in FINISHED - {"done"} and not _delivered_red(t)]
        text = f"Han fallado los tests y se acepta porque {why}. Comprueba en el log que solo fallan esos."
        return True, text + "".join(f" {task} dice que ha terminado: comprueba que no falla nada suyo." for task in claims)
    if orphans:
        return False, " ".join(f"{test} entregó tests en rojo y ninguna tarea depende de ella: añade su ID a dependency_ids en la que debe hacerlos pasar." for test in orphans)
    return False, ""
