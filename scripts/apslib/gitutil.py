"""Utilidades mínimas de git (sin dependencias)."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple


class GitError(RuntimeError):
    pass


def _text(raw: bytes) -> str:
    """Decodifica sin fallar ni perder nada: un solo fichero en Latin-1 no puede tumbar la puerta."""
    return raw.decode("utf-8", "surrogateescape")


def _content(raw: bytes) -> str:
    """Contenido de un fichero con los saltos de línea que ve el resto del sistema al leerlo del disco (`read_text`)."""
    return _text(raw).replace("\r\n", "\n").replace("\r", "\n")


def git(root: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if check and proc.returncode != 0:
        raise GitError(f"git {' '.join(args)}: {_text(proc.stderr).strip()}")
    return _text(proc.stdout)


def is_repo(root: Path) -> bool:
    try:
        return git(root, "rev-parse", "--is-inside-work-tree", check=False).strip() == "true"
    except FileNotFoundError:
        return False


def github_repos(root: Path) -> List[str]:
    """owner/repo de cada remoto que está en GitHub, en minúsculas: en un fork, también el original."""
    try:
        out = git(root, "remote", "-v", check=False)
    except FileNotFoundError:
        return []
    return sorted({f"{m[1]}/{m[2]}".lower() for m in re.finditer(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?(?=\s)", out)})


def merge_base(root: Path, base: str, head: str = "HEAD") -> str:
    return git(root, "merge-base", base, head).strip()


def commit_id(root: Path, ref: str) -> str:
    return git(root, "rev-parse", "--verify", f"{ref}^{{commit}}").strip()


MERGE_TREE_VERSION = (2, 38)  # la primera con `git merge-tree --write-tree`


def version() -> Tuple[int, int]:
    """Versión de git instalada; (0, 0) si no se puede saber."""
    try:
        out = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout
    except FileNotFoundError:
        return (0, 0)
    m = re.search(r"(\d+)\.(\d+)", out)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def merged_tree(root: Path, base: str, head: str) -> Tuple[Optional[str], List[str]]:
    """(árbol que quedaría al fusionar head en base, []), o (None, ficheros en conflicto). No toca ninguna rama."""
    args = ["merge-tree", "--write-tree", "--no-messages", "--name-only", "-z", base, head]
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if proc.returncode not in (0, 1):  # 1 = hay conflictos
        if version() < MERGE_TREE_VERSION:
            raise GitError("para analizar una rama que no está al día hace falta git 2.38 o posterior. Actualiza git, o fusiona la rama base en esta")
        raise GitError(f"git {' '.join(args)}: {_text(proc.stderr).strip()}")
    oid, *conflicts = [field for field in _text(proc.stdout).split("\0") if field]
    return (oid, []) if proc.returncode == 0 else (None, conflicts or ["(sin fichero concreto)"])


SUBMODULE = "160000"
LINK_MODES = {"120000": "enlace simbólico", SUBMODULE: "submódulo"}


class Change(NamedTuple):
    code: str                # A, M, D, R, C o T, como en `git diff --name-status`
    path: str
    old_path: Optional[str]  # solo en renombrados y copias
    mode: str                # el nuevo: 100644, 120000 (enlace simbólico), 160000 (submódulo)…


def changed_files(root: Path, old: str, new: str) -> List[Change]:
    """Lo que cambia entre dos commits o árboles.

    Con -z las rutas llegan tal cual, separadas por NUL. Sin -z, git entrecomilla y codifica las
    que tienen tildes, ñ, tabuladores o comillas, y ninguna regla de la puerta las reconocería.
    Sin --ignore-submodules=none, un `ignore = all` en .gitmodules quita el submódulo de la lista.
    """
    fields = iter(git(root, "diff", "--raw", "-z", "-M", "--ignore-submodules=none", old, new).split("\0"))
    result = []
    for meta in fields:
        if not meta:
            continue  # tras el último NUL
        _, mode, _, _, status = meta.split()
        code, path = status[0], next(fields)
        old_path, path = (path, next(fields)) if code in "RC" else (None, path)  # renombrado o copia: ruta anterior y nueva
        result.append(Change(code, path, old_path, mode))
    return result


def show(root: Path, ref: str, path: str) -> Optional[str]:
    proc = subprocess.run(["git", "-C", str(root), "show", f"{ref}:{path}"], capture_output=True)
    return _content(proc.stdout) if proc.returncode == 0 else None


def tree(root: Path, ref: str) -> Dict[str, str]:
    """{ruta: id del objeto} de todos los ficheros de ref."""
    entries = (e.split("\t", 1) for e in git(root, "ls-tree", "-r", "-z", ref).split("\0") if e)
    return {path: meta.split()[2] for meta, path in entries}


def branch_trees(root: Path) -> List[Dict[str, str]]:
    """El `tree` de las ramas sin fusionar que se conocen aquí: las locales y las que trajo el último `git fetch`. No usa la red.

    Como mucho, las 200 con cambios más recientes: cada una es un proceso.
    """
    query = ["for-each-ref", "--no-merged=HEAD", "--sort=-committerdate", "--count=200", "--format=%(tree)", "refs/heads", "refs/remotes"]
    try:
        return [tree(root, oid) for oid in dict.fromkeys(git(root, *query, check=False).split())]
    except (FileNotFoundError, GitError):
        return []


def blobs(root: Path, oids: List[str]) -> List[str]:
    """Contenido de varios objetos con un solo proceso: un `git show` por tarea tarda demasiado con cientos.

    Vacío si el objeto no está: el commit de un submódulo pertenece a otro repositorio.
    """
    if not oids:
        return []
    proc = subprocess.run(["git", "-C", str(root), "cat-file", "--batch"], input="\n".join(oids).encode() + b"\n", capture_output=True)
    if proc.returncode != 0:
        raise GitError(f"git cat-file --batch: {_text(proc.stderr).strip()}")
    out, pos = [], 0
    for _ in oids:  # cada objeto: «id tipo tamaño», salto de línea, contenido y salto de línea
        start = proc.stdout.index(b"\n", pos) + 1
        if proc.stdout[pos:start].split()[1:] == [b"missing"]:
            out.append("")
            pos = start
            continue
        end = start + int(proc.stdout[pos:start].split()[2])
        out.append(_content(proc.stdout[start:end]))
        pos = end + 1
    return out


def added_lines(root: Path, old: str, path: str, new: str) -> List[str]:
    # --text y --no-*: .gitattributes no puede dejar el diff vacío. --literal-pathspecs: «:(glob)x» es una ruta, no un patrón.
    out = git(root, "--literal-pathspecs", "diff", "-U0", "--text", "--no-textconv", "--no-ext-diff", old, new, "--", path, check=False)
    added: List[str] = []
    for diff in ("\n" + out).split("\ndiff --git "):  # un cambio de tipo son dos diffs seguidos
        _, *hunks = diff.split("\n@@ ")  # antes del primer @@ va la cabecera, con la ruta
        added += [line[1:] for hunk in hunks for line in hunk.split("\n") if line.startswith("+")]
    return added


def commits_touching(root: Path, old: str, new: str, paths: List[str]) -> List[str]:
    """Commits de old..new que tocan alguna de las rutas, del más antiguo al más nuevo."""
    out = git(root, "--literal-pathspecs", "rev-list", "--reverse", f"{old}..{new}", "--", *paths, check=False)
    return [c for c in out.split() if c]


def current_branch(root: Path) -> str:
    return git(root, "rev-parse", "--abbrev-ref", "HEAD", check=False).strip() or "?"


def short_status(root: Path) -> List[str]:
    return [l for l in git(root, "status", "--porcelain", check=False).splitlines() if l.strip()]


def files(root: Path) -> List[str]:
    """Ficheros del proyecto, con los nuevos y sin los que git ignora. Vacío si no es un repositorio."""
    return [f for f in git(root, "ls-files", "-z", "-co", "--exclude-standard", check=False).split("\0") if f]


def is_ignored(root: Path, rel: str) -> bool:
    """Lo ignora git y no está en el repositorio, como los informes de build/."""
    try:
        proc = subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", rel], capture_output=True)
    except OSError:
        return False
    return proc.returncode == 0 and not git(root, "--literal-pathspecs", "ls-files", "-z", "--", rel, check=False)


def recent_log(root: Path, n: int = 8) -> List[str]:
    return git(root, "log", f"-{n}", "--oneline", "--no-decorate", check=False).splitlines()
