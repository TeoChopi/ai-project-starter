#!/usr/bin/env python3
"""Genera un proyecto con Copier y ejecuta en él los tests del sistema. Lo usa .github/workflows/plantilla.yml.

    python3 .template/probar_proyecto.py nuevo       # tal como sale de Copier, en modo solo
    python3 .template/probar_proyecto.py adaptado    # en modo equipo, con su configuración y sus documentos

Los tests viajan a cada proyecto, donde forman parte de un check obligatorio: si dependen de algo que el proyecto puede
cambiar, dejan en rojo todas sus PR. Aquí, en la plantilla, eso no se ve. En el adaptado se ejecutan como lo hace
pre-commit: dentro de un `git commit`, desde un worktree y con los ficheros personales de Claude Code.

Lo lanza una persona o CI: Copier ejecuta `aps.py init`, que se niega en la sesión de un agente.
"""
from __future__ import annotations

import json
import os
import pty
import select
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASK = {
    "schema_version": 2, "id": "TASK-001", "epic_id": "EP-001", "title": "Ver el calendario", "type": "spike", "status": "backlog", "priority": "medium", "risk": "low",
    "description": "Comprobar cómo se muestra el calendario.", "requirement_ids": [], "dependency_ids": [], "affected_components": ["calendar"],
    "acceptance_criteria": [{"id": "AC-001", "given": "hay actividades", "when": "abro la app", "then": "veo la lista"}], "test_plan": ["Lista con datos."],
    "execution": {"agent_role": "developer", "instructions": "Prueba dos formas de mostrarlo.", "allowed_scope": ["src/calendar/**"], "forbidden_scope": ["Contratos"]},
    "definition_of_done": ["Conclusión escrita."],
}


def adapt(root: Path) -> None:
    """Lo que un equipo cambia en las primeras semanas."""
    path = root / "ai-project.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    config["protected_paths"].append("infra/**")
    config["secret_globs"].append("*.secreto")
    config.update(test_globs=["app/src/test/**"], skip_markers=["@Ignore"], dependency_files=["build.gradle.kts"], design_files=[], verify={"commands": ["true"]})
    config["risk_policy"]["low"]["required_reviews"] = []
    path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    path = root / ".claude/settings.json"
    settings = json.loads(path.read_text(encoding="utf-8"))
    settings["permissions"]["deny"].insert(0, "Read(*.secreto)")
    path.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
    texts = {
        "README.md": "# Mi app\n", "CHANGELOG.md": "# Cambios\n", "DECISIONS.md": "# Decisiones\n", "LICENSE": "Todos los derechos reservados.\n", "VERSION": "0.1.0\n",
        ".github/workflows/product.yml": "name: product\non: [pull_request]\njobs:\n  product:\n    runs-on: ubuntu-24.04\n    steps:\n      - run: ./gradlew check\n",
        "docs/06-delivery/epics.json": json.dumps({"project_id": config["project_id"], "epics": [{"id": "EP-001", "title": "Calendario", "status": "proposed"}]}),
        "docs/06-delivery/tasks/TASK-001.json": json.dumps(TASK, ensure_ascii=False),
    }
    for name, text in texts.items():
        (root / name).write_text(text, encoding="utf-8")


def copy_by_hand(command: "list[str]", answers: "list[tuple[str, str]]", env: "dict[str, str]") -> int:
    """Contesta a las preguntas de Copier en una terminal, como una persona: con `-d` no se ejecuta ese camino.

    `answers` son pares (texto que tiene que salir, teclas).
    """
    pid, terminal = pty.fork()
    if pid == 0:
        os.chdir(REPO)
        os.execvpe(command[0], command, {**env, "TERM": "xterm", "COLUMNS": "200", "LINES": "50"})
    print("$", " ".join(command), "(contestando a mano)", flush=True)
    seen, pending, limit = "", list(answers), time.monotonic() + 180
    while time.monotonic() < limit:
        if pending and pending[0][0] in seen:
            seen = seen.split(pending[0][0], 1)[1]
            time.sleep(0.5)  # lo que tarda en dibujar la pregunta
            os.write(terminal, pending.pop(0)[1].encode())
        try:
            text = os.read(terminal, 65536).decode("utf-8", "replace") if select.select([terminal], [], [], 0.5)[0] else ""
        except OSError:  # en Linux, la terminal se cierra así al acabar el programa
            break
        if "\x1b[6n" in text:  # pregunta dónde está el cursor
            os.write(terminal, b"\x1b[1;1R")
        seen += text
        sys.stdout.write(text)
    else:
        os.kill(pid, signal.SIGKILL)
    code = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
    print("\x1b[0m")
    if pending:
        print(f"Copier no ha llegado a preguntar: {[question for question, _ in pending]}")
    return code or len(pending)


def commit_with_tests(root: Path, tests: "list[str]", env: "dict[str, str]") -> int:
    """Hace un commit cuyo hook ejecuta los tests, y comprueba que no han tocado el repositorio."""
    copy, hooks, personal = root.parent / "copia", root.parent / "hooks", root.parent / "config"
    git = ["git", "-c", "user.name=ci", "-c", "user.email=ci@example.com", "-c", f"core.hooksPath={hooks}"]
    subprocess.run([*git, "worktree", "add", "-q", "-b", "rama", str(copy)], cwd=root, check=True)
    (copy / ".claude/settings.local.json").write_text("{}\n", encoding="utf-8")
    (personal / "git").mkdir(parents=True)
    (personal / "git/ignore").write_text("**/.claude/settings.local.json\n", encoding="utf-8")
    hooks.mkdir()
    (hooks / "pre-commit").write_text("#!/bin/sh\n[ -z \"$HOOK_DE_PROBAR_PROYECTO\" ] || exit 1\nexport HOOK_DE_PROBAR_PROYECTO=1\nexec " + shlex.join([sys.executable, *tests]) + "\n", encoding="utf-8")
    (hooks / "pre-commit").chmod(0o755)
    with (copy / "scripts/README.md").open("a", encoding="utf-8") as readme:
        readme.write("\nCambio.\n")
    print("$ git commit (con los tests como hook)", flush=True)
    code = subprocess.run([*git, "commit", "-qam", "cambio"], cwd=copy, env={**env, "XDG_CONFIG_HOME": str(personal)}).returncode
    changed = subprocess.run(["git", "diff", "--name-only", "main", "rama"], cwd=root, capture_output=True, text=True, check=True).stdout.split()
    pending = subprocess.run(["git", "status", "--porcelain"], cwd=copy, capture_output=True, text=True, check=True).stdout
    if code == 0 and (changed != ["scripts/README.md"] or pending):
        print(f"Los tests han tocado el repositorio: {changed} {pending}")
        return 1
    return code


def main() -> int:
    if sys.argv[1:] not in (["nuevo"], ["adaptado"]):
        print(__doc__)
        return 2
    adapted = sys.argv[1] == "adaptado"
    # `_work` es la carpeta de los runners propios de GitHub, y macOS también usa temporales que empiezan por `_`.
    work = Path(tempfile.mkdtemp()) / "_work"
    tmp, root = work / "tmp", work / "proyecto"
    tmp.mkdir(parents=True)
    env = {**os.environ, "TMPDIR": str(tmp), "PYTHONSAFEPATH": "1", "PYTHONDONTWRITEBYTECODE": "1"}

    def run(*args: str) -> int:
        print("$", " ".join(args), flush=True)
        return subprocess.run(args, cwd=root if root.exists() else REPO, env=env).returncode

    copy = ["copier", "copy", "--trust", "--vcs-ref", "HEAD"]
    if adapted:
        enter, down, clear = "\r", "\x1b[B", "\x15"
        failed = copy_by_hand([*copy, str(REPO), str(root)], [
            ("Clave del proyecto", "DEMO" + enter), ("Quién aprueba", down + enter), ("Logins de GitHub", "ana,luis" + enter), ("tablero externo", down + enter),
            ("Dirección del tablero", "trello.com/b/AbCd1234" + enter), ("Pega la direcci", clear + "https://trello.com/b/AbCd1234/demo" + enter)], env)
    else:
        failed = run(*copy, "--defaults", "-d", "project_id=DEMO", "-d", "approvers=ana", str(REPO), str(root))
    if failed:
        return 1
    config = json.loads((root / "ai-project.json").read_text(encoding="utf-8"))
    expected = ("team", ["ana", "luis"], "https://trello.com/b/AbCd1234/demo") if adapted else ("solo", ["ana"], "")
    if (config["approval"]["mode"], config["approval"]["approvers"], config["board"]["url"]) != expected:
        print(f"Las respuestas no han llegado a ai-project.json: {config['approval']} {config['board']}")
        return 1
    if (root / ".github/workflows/board.yml").exists() != adapted:
        print("El workflow del tablero tiene que estar solo si se ha elegido uno.")
        return 1
    if adapted:
        adapt(root)
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["-c", "user.name=ci", "-c", "user.email=ci@example.com", "commit", "-qm", "proyecto"]):
        if run("git", *args):
            return 1
    python = sys.executable
    tests = ["-m", "unittest", "discover", "-s", "scripts/tests", "-t", "scripts/tests"]
    failed = ["tests"] if (commit_with_tests(root, tests, env) if adapted else run(python, *tests)) else []
    failed += [name for name, args in {
        "evals en seco": ["evals/run_evals.py", "--selftest"],
        "validate": ["scripts/aps.py", "validate"],
        "enlaces": ["scripts/aps.py", "links"],
        "ejemplo": ["scripts/aps.py", "--root", "examples/rafal-running", "validate"],
    }.items() if run(python, *args)]
    print("Fallan en el proyecto generado: " + ", ".join(failed) if failed else "OK: el proyecto generado pasa sus propios checks.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
