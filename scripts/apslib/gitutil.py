"""Utilidades mínimas de git (sin dependencias)."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import List, Optional, Tuple


class GitError(RuntimeError):
    pass


def git(root: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8")
    if check and proc.returncode != 0:
        raise GitError(f"git {' '.join(args)}: {proc.stderr.strip()}")
    return proc.stdout


def is_repo(root: Path) -> bool:
    try:
        return git(root, "rev-parse", "--is-inside-work-tree", check=False).strip() == "true"
    except FileNotFoundError:
        return False


def merge_base(root: Path, base: str, head: str = "HEAD") -> str:
    return git(root, "merge-base", base, head).strip()


def changed_files(root: Path, base: str, head: str = "HEAD") -> List[Tuple[str, str, Optional[str]]]:
    """Lista (estado, ruta, ruta_anterior) entre merge-base(base, head) y head.

    Con -z las rutas llegan tal cual, separadas por NUL. Sin -z, git entrecomilla y codifica las
    que tienen tildes, ñ, tabuladores o comillas, y ninguna regla de la puerta las reconocería.
    """
    mb = merge_base(root, base, head)
    fields = iter(git(root, "diff", "-z", "--name-status", "-M", mb, head).split("\0"))
    result = []
    for status in fields:
        if not status:
            continue  # tras el último NUL
        code, path = status[0], next(fields)
        if code in "RC":  # renombrado o copia: ruta anterior y ruta nueva
            result.append((code, next(fields), path))
        else:
            result.append((code, path, None))
    return result


def show(root: Path, ref: str, path: str) -> Optional[str]:
    proc = subprocess.run(["git", "-C", str(root), "show", f"{ref}:{path}"], capture_output=True, text=True)
    return proc.stdout if proc.returncode == 0 else None


def added_lines(root: Path, base: str, path: str, head: str = "HEAD") -> List[str]:
    mb = merge_base(root, base, head)
    out = git(root, "diff", "-U0", mb, head, "--", path, check=False)
    return [l[1:] for l in out.splitlines() if l.startswith("+") and not l.startswith("+++")]


def commits_touching(root: Path, base: str, head: str, paths: List[str]) -> List[str]:
    """Commits de merge-base(base, head)..head que tocan alguna de las rutas, del más antiguo al más nuevo."""
    mb = merge_base(root, base, head)
    out = git(root, "rev-list", "--reverse", f"{mb}..{head}", "--", *paths, check=False)
    return [c for c in out.split() if c]


def current_branch(root: Path) -> str:
    return git(root, "rev-parse", "--abbrev-ref", "HEAD", check=False).strip() or "?"


def short_status(root: Path) -> List[str]:
    return [l for l in git(root, "status", "--porcelain", check=False).splitlines() if l.strip()]


def recent_log(root: Path, n: int = 8) -> List[str]:
    return git(root, "log", f"-{n}", "--oneline", "--no-decorate", check=False).splitlines()
