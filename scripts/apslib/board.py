"""Las tareas, listas para enseñarlas en un tablero externo (Trello u otro). Aquí no se sabe nada de esa herramienta.

Solo va en un sentido: del repositorio al tablero. Mover una tarjeta no cambia ni aprueba nada.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Tuple

from . import gitutil
from .project import STATUSES, Project

WORKFLOWS = (".github/workflows/board.yml", ".github/workflows/board-signal.yml")
ENVIRONMENT = "tablero"
SECRETS = ("BOARD_KEY", "BOARD_TOKEN")
# Lo que puede decir una rama sin fusionar. «Lista» y «Hecho» son decisiones de una persona: solo valen en la rama principal.
FROM_BRANCH = {"needs_definition": "needs_definition", "in_progress": "in_progress", "automated_validation": "automated_validation",
               "human_review": "human_review", "blocked": "blocked", "done": "human_review"}
# Topes para una rama hecha a propósito para atascarlo: ramas, tareas de cada una y tamaño de una tarea.
MAX_BRANCHES, MAX_TASKS, MAX_BYTES = 200, 100, 200_000


class BoardError(Exception):
    """El tablero no se ha podido actualizar. El mensaje es para la persona: nunca lleva la clave ni el token."""


@dataclass(frozen=True)
class Card:
    id: str
    title: str
    status: str
    path: str
    branch: str = ""  # la rama de la que sale el estado; vacía si es la principal

    @property
    def name(self) -> str:
        return f"{self.id} · {self.title}"


def main_ref(root: Path) -> str:
    """La rama principal de GitHub, si se conoce en este ordenador. Vacío si no: la rama actual puede ser cualquiera."""
    ref = gitutil.git(root, "symbolic-ref", "-q", "refs/remotes/origin/HEAD", check=False).strip()
    for known in (ref, "refs/remotes/origin/main", "refs/remotes/origin/master"):
        if known and gitutil.git(root, "rev-parse", "-q", "--verify", f"{known}^{{commit}}", check=False).strip():
            return known
    return ""


def _load(text: str) -> dict:
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        return {}
    return data if isinstance(data, dict) else {}


class _Late(Exception):
    pass


class _Branches:
    """Lee las ramas sin fusionar. Su contenido no es de fiar: nombres, fechas, tamaños e historia los elige quien las sube.

    Por eso a git solo se le pasan hashes, nunca nombres, y hay un plazo para todo.
    """

    def __init__(self, root: Path, main: str, seconds: float) -> None:
        self.root, self.main, self.end = root, main, time.monotonic() + seconds

    def git(self, *args: str, stdin: str = "") -> str:
        try:
            return subprocess.run(["git", "-C", str(self.root), "--literal-pathspecs", *args], input=stdin.encode(), capture_output=True,
                                  timeout=max(0.1, self.end - time.monotonic())).stdout.decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            raise _Late from None

    def heads(self) -> List[Tuple[str, str]]:
        """[(hash, nombre)] de las que tienen los cambios más recientes. Una fecha futura es falsa, y taparía a las demás para siempre."""
        out = self.git("for-each-ref", f"--no-merged={self.main}", "--sort=-committerdate", "--format=%(objectname) %(committerdate:unix) %(refname)", "refs/remotes/origin")
        rows = [line.split(" ", 2) for line in out.split("\n") if line]
        return [(sha, name[len("refs/remotes/origin/"):]) for sha, when, name in rows if when.isdigit() and int(when) <= time.time() + 3600][:MAX_BRANCHES]

    def last_change(self, path: str) -> int:
        """Cuándo cambió en la rama principal. De una en una: con varias a la vez, git cuenta también cambios que se descartaron al fusionar."""
        return int(self.git("log", "-1", "--format=%ct", self.main, "--", path).strip() or 0)

    def changes(self, sha: str, paths: List[str]) -> Dict[str, int]:
        """{tarea: cuándo la cambió por última vez} en los commits que solo tiene esa rama."""
        when, found = 0, {}
        for line in self.git("-c", "core.quotePath=false", "log", "--format=%x01%ct", "--name-only", "--no-renames", f"{self.main}..{sha}", "--", *paths).split("\n"):
            if line.startswith("\x01"):
                when = int(line[1:])
            elif line and line not in found and when <= time.time() + 3600:
                found[line] = when
        return found

    def statuses(self, wanted: List[str]) -> Dict[str, str]:
        """{«commit:ruta»: estado}. Un objeto enorme, o que no sea un fichero, no se abre."""
        lines = self.git("cat-file", "--batch-check", stdin="".join(f"{w}\n" for w in wanted)).split("\n") if wanted else []
        oids = {w: line.split()[0] for w, line in zip(wanted, lines) if re.fullmatch(r"[0-9a-f]+ blob [0-9]+", line) and int(line.split()[2]) <= MAX_BYTES}
        unique, known = list(dict.fromkeys(oids.values())), {}
        for start in range(0, len(unique), 50):
            if time.monotonic() > self.end:
                raise _Late
            part = unique[start:start + 50]
            known.update((oid, _load(text).get("status")) for oid, text in zip(part, gitutil.blobs(self.root, part)))
        return {w: known[oid] for w, oid in oids.items() if isinstance(known.get(oid), str)}


def cards(project: Project, main: str = "HEAD", seconds: float = 300) -> Tuple[List[Card], List[str]]:
    """Una tarjeta por cada tarea de la rama principal, y lo que haya que contarle a la persona.

    El título sale siempre de la rama principal: es texto revisado. De una rama sin fusionar solo cuenta el estado, y
    solo si es el cambio más reciente de esa tarea. Una tarea terminada tampoco la reabre una rama.
    """
    root = project.root
    main = gitutil.commit_id(root, main)
    tree = {path: oid for path, oid in gitutil.tree(root, main).items() if project.is_task_path(path) and "\n" not in path}
    found: Dict[str, Card] = {}
    notes: List[str] = []
    for path, text in zip(tree, gitutil.blobs(root, list(tree.values()))):
        data = _load(text)
        id_, title, status = data.get("id"), data.get("title"), data.get("status")
        if not (isinstance(id_, str) and re.fullmatch(r"[A-Z][A-Z0-9_-]*-[0-9]{3,}", id_) and isinstance(title, str) and status in STATUSES):
            notes.append(f"{path}: no es una tarea válida, así que no tiene tarjeta (python3 scripts/aps.py validate)")
        elif id_ in found:
            notes.append(f"{path}: {id_} ya está en {found[id_].path}")
        else:
            found[id_] = Card(id_, " ".join(title.split())[:200], status, path)
    try:
        for card in _in_progress(_Branches(root, main, seconds), {c.path: c for c in found.values() if c.status != "done"}):
            found[card.id] = card
    except _Late:
        notes.append("leer las ramas sin fusionar tarda demasiado: solo se enseña lo que hay en la rama principal. Borra las ramas que ya no uses")
    return sorted(found.values(), key=lambda c: c.id), notes


def _in_progress(branches: _Branches, known: Dict[str, Card]) -> List[Card]:
    if not known:
        return []
    candidates: List[Tuple[int, str, str, str]] = []  # (cuándo, tarea, commit, rama)
    for sha, name in branches.heads():
        changed = branches.changes(sha, list(known))
        candidates += [(when, path, sha, name) for path, when in sorted(changed.items(), key=lambda c: -c[1])[:MAX_TASKS] if path in known]
    if not candidates:
        return []
    newest = {path: branches.last_change(path) for path in sorted({path for _, path, _, _ in candidates})}
    statuses = branches.statuses([f"{sha}:{path}" for _, path, sha, _ in candidates])
    out: Dict[str, Card] = {}
    for when, path, sha, name in sorted(candidates):  # la última que valga es la más reciente
        status = FROM_BRANCH.get(statuses.get(f"{sha}:{path}", ""))
        if status and when > newest[path]:
            out[path] = Card(known[path].id, known[path].title, status, path, name)
    return list(out.values())


# ---------------------------------------------------------------------------
# Conectores
# ---------------------------------------------------------------------------
def connector_path(root: Path, name: str) -> Path:
    return root / "scripts" / "connectors" / f"{name}.py"


def load_connector(root: Path, name: str) -> Callable:
    """La función `sync` de scripts/connectors/<name>.py. Ver el README de esa carpeta."""
    path = connector_path(root, name)
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or not path.is_file():
        raise BoardError(f"ai-project.json → board.connector: no existe scripts/connectors/{name}.py")
    spec = importlib.util.spec_from_file_location(f"connector_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.sync
