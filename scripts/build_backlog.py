#!/usr/bin/env python3
"""Compatibilidad con v1: equivale a `aps.py validate` + `aps.py export`.

Usa directamente `python3 scripts/aps.py` en proyectos nuevos.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aps import main  # noqa: E402

if __name__ == "__main__":
    print("build_backlog.py está obsoleto; usa `python3 scripts/aps.py export`.", file=sys.stderr)
    raise SystemExit(main(["export"]))
