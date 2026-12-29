"""Comprueba los enlaces internos de la documentación (ficheros y anclas)."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Dict, List, Set

from .project import read_document

LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
DEFAULT_GLOBS = ["README.md", ".github/README.md", "docs/INDEX.md", "docs/WORKFLOW.md", "docs/guia/*.md"]


def github_slug(heading: str) -> str:
    """Aproxima el ancla que GitHub genera para un título."""
    text = re.sub(r"`([^`]*)`", r"\1", heading).strip().lower()
    out = []
    for ch in text:
        cat = unicodedata.category(ch)
        if ch in " -":
            out.append("-" if ch == " " else ch)
        elif ch == "_" or cat[0] in ("L", "N") or cat == "Mn":
            out.append(ch)
    return "".join(out)


def _anchors(path: Path, cache: Dict[Path, Set[str]]) -> Set[str]:
    if path not in cache:
        seen: Dict[str, int] = {}
        anchors = set()
        in_code = False
        for line in (read_document(path)[0] or "").splitlines():
            if line.strip().startswith("```"):
                in_code = not in_code
                continue
            m = None if in_code else HEADING_RE.match(line)
            if m:
                slug = github_slug(m.group(2))
                n = seen.get(slug, 0)
                anchors.add(slug if n == 0 else f"{slug}-{n}")
                seen[slug] = n + 1
        cache[path] = anchors
    return cache[path]


def check(root: Path, globs: List[str] = None) -> List[str]:
    root = Path(root).resolve()
    problems: List[str] = []
    cache: Dict[Path, Set[str]] = {}
    files = sorted({p for g in (globs or DEFAULT_GLOBS) for p in root.glob(g) if p.is_file()})
    for f in files:
        in_code = False
        text, why = read_document(f)
        if text is None:
            problems.append(f"{f.relative_to(root).as_posix()}: {why}")
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if line.strip().startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            for target in LINK_RE.findall(re.sub(r"`[^`]*`", "", line)):
                if re.match(r"^[a-z][a-z0-9+.-]*:", target):
                    continue  # http, https, mailto…
                path_part, _, anchor = target.partition("#")
                if path_part:
                    dest = (root / path_part.lstrip("/")) if path_part.startswith("/") else (f.parent / path_part)
                    dest = dest.resolve()
                else:
                    dest = f
                rel = f.relative_to(root).as_posix()
                if not dest.exists():
                    problems.append(f"{rel}:{n}: enlace roto → {target}")
                    continue
                if anchor and dest.suffix == ".md" and anchor not in _anchors(dest, cache):
                    problems.append(f"{rel}:{n}: ancla inexistente → {target}")
    return problems
