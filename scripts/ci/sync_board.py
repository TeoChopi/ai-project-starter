#!/usr/bin/env python3
"""Lleva las tareas al tablero externo. Lo ejecuta `.github/workflows/board.yml`, siempre con el código de la rama principal."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from apslib import board, gate, rules  # noqa: E402
from apslib.project import Project  # noqa: E402


def main() -> int:
    project = Project.load(ROOT)
    rep = rules.Report()
    if project.config_error:
        rep.err(project.config_error)
    project = rules.validate_config(project, rep)
    if rep.errors:
        print("\n".join(f"::error::{gate.printable(e)}" for e in rep.errors))
        return 1
    config = project.cfg("board")
    if not config["connector"]:
        print("No hay ningún tablero configurado (ai-project.json → board.connector).")
        return 0
    link = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ['GITHUB_REPOSITORY']}/blob/HEAD/"
    try:
        cards, notes = board.cards(project)
        done = board.load_connector(ROOT, config["connector"])(cards, config["columns"], config["url"], link, os.environ)
    except board.BoardError as exc:
        print(f"::error::Tablero sin actualizar: {gate.printable(str(exc))}")
        return 1
    for line in [*(f"AVISO: {n}" for n in notes), *done, f"{len(cards)} tarea(s), {len(done)} cambio(s) en el tablero."]:
        print(gate.printable(line))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
