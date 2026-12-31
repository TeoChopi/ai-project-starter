"""Utilidades de test: crea proyectos temporales a partir de la plantilla real."""
from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

from apslib import __version__  # noqa: E402


def isolate_git() -> None:
    """Que git no dependa de la máquina ni, sobre todo, toque el repositorio de verdad.

    Al hacer commit, git da a sus hooks (y pre-commit, a estos tests) variables como GIT_DIR o GIT_INDEX_FILE. Con
    ellas, un `git add` en un proyecto temporal prepara sus ficheros en el repositorio de quien hace el commit.
    """
    for name in subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True, check=True).stdout.split():
        os.environ.pop(name, None)
    os.environ.update(GIT_CONFIG_GLOBAL=str(Path(__file__).parent / "fixtures/gitconfig"), GIT_CONFIG_NOSYSTEM="1")


isolate_git()
# Lo que cada persona tiene en su .claude y no está en el repositorio.
PERSONAL = ("settings.local.json", "worktrees", "*.log")

BASE_TASK = {
    "schema_version": 2,
    "id": "TASK-001",
    "epic_id": "EP-001",
    "title": "Mostrar el calendario",
    "type": "task",
    "status": "backlog",
    "priority": "medium",
    "risk": "low",
    "description": "Mostrar el calendario de actividades del club.",
    "requirement_ids": ["FR-101"],
    "dependency_ids": [],
    "affected_components": ["calendar"],
    "acceptance_criteria": [{"id": "AC-001", "given": "hay actividades", "when": "abro la app", "then": "veo la lista"}],
    "test_plan": ["Test de la lista con datos y vacía."],
    "execution": {
        "agent_role": "developer",
        "instructions": "Implementa la lista de actividades según el plan.",
        "allowed_scope": ["src/calendar/**"],
        "forbidden_scope": ["Contratos públicos"],
    },
    "definition_of_done": ["Criterios con evidencia."],
}


def task(**overrides) -> dict:
    t = copy.deepcopy(BASE_TASK)
    for k, v in overrides.items():
        if v is None and k in t:
            del t[k]
        else:
            t[k] = v
    return t


def default_config() -> dict:
    """La configuración con la que nace un proyecto.

    No vale el ai-project.json del repositorio: estos tests también se ejecutan en los proyectos, y cada uno lo adapta.
    """
    config = json.loads((Path(__file__).parent / "fixtures/ai-project.json").read_text(encoding="utf-8"))
    return {**config, "template_version": __version__}


class TempProject:
    """Proyecto mínimo: config, esquemas, épicas, un requisito aprobado y git opcional."""

    def __init__(self, git: bool = False, req_status: str = "Aprobado"):
        self.dir = Path(tempfile.mkdtemp(prefix="aps-test-"))
        for rel in ["schemas", "scripts", ".claude"]:
            shutil.copytree(REPO / rel, self.dir / rel, ignore=shutil.ignore_patterns("__pycache__", "tests", *PERSONAL))
        self.write_json("ai-project.json", default_config())
        (self.dir / "docs/06-delivery/tasks").mkdir(parents=True)
        (self.dir / "docs/02-product").mkdir(parents=True)
        self.write_json("docs/06-delivery/epics.json", {"project_id": "TEST", "epics": [{"id": "EP-001", "title": "Calendario", "status": "approved"}]})
        self.write(
            "docs/02-product/functional-requirements.md",
            "# Requisitos\n\n| ID | Requisito | Prioridad | Estado |\n|---|---|---|---|\n"
            f"| FR-101 | Cuando el socio abre la app, la app deberá mostrar las actividades | Must | {req_status} |\n",
        )
        if git:
            self.git("init", "-q", "-b", "main")
            self.git("add", "-A")
            self.git("commit", "-qm", "base")

    # -- utilidades --------------------------------------------------------
    def path(self, rel: str) -> Path:
        return self.dir / rel

    def write(self, rel: str, text: str) -> Path:
        p = self.path(rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def write_json(self, rel: str, data) -> Path:
        return self.write(rel, json.dumps(data, ensure_ascii=False, indent=2) + "\n")

    def write_task(self, data: dict, folder: str = "docs/06-delivery/tasks") -> Path:
        return self.write_json(f"{folder}/{data['id']}.json", data)

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(self.dir), *args],
            capture_output=True, text=True, check=True,
        ).stdout

    def commit_all(self, msg: str = "cambio") -> None:
        self.git("add", "-A")
        self.git("commit", "-qm", msg)

    def cleanup(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)
