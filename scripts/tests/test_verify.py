"""`aps verify`: cuándo un producto que no pasa sus pruebas es un fallo, y cuándo no hay pruebas que pasar."""
import contextlib
import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import aps  # noqa: E402
from helpers import REPO, TempProject, task  # noqa: E402

READY = [{"gate": "ready", "by": "ana", "at": "2026-12-28"}]
DONE = READY + [{"gate": "done", "by": "ana", "at": "2026-12-28", "ref": "https://github.com/ana/app/pull/1"}]
RED = {"type": "test_report", "ref": "ci://1", "summary": "Falla porque upcoming() no existe todavía", "ac_ids": ["AC-001"], "verdict": "FAIL"}
GREEN = dict(RED, summary="Pasa", verdict="PASS")
REVIEW = {"type": "review", "by": "code-reviewer", "ref": "task/x", "summary": "Sin hallazgos", "verdict": "APPROVE"}


class VerifyTest(unittest.TestCase):
    def setUp(self):
        self.p = TempProject()
        self.addCleanup(self.p.cleanup)

    def commands(self, *commands):
        cfg = json.loads(self.p.path("ai-project.json").read_text(encoding="utf-8"))
        self.p.write_json("ai-project.json", dict(cfg, verify={"commands": list(commands), "timeout_seconds": 60}))

    def task(self, number, status, kind="task", depends=(), evidence=(), approvals=None):
        if approvals is None:
            approvals = {"backlog": None, "needs_definition": None, "done": DONE}.get(status, READY)
        self.p.write_task(task(id=f"TASK-{number:03}", status=status, type=kind, branch="task/x", dependency_ids=[f"TASK-{d:03}" for d in depends],
                               evidence=[*evidence, REVIEW], **({"approvals": approvals} if approvals else {})))

    def verify(self, **env):
        """(código de salida, última línea, salida completa)"""
        clean = {k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"}
        r = subprocess.run([sys.executable, str(REPO / "scripts/aps.py"), "--root", str(self.p.dir), "verify"], capture_output=True, text=True, env={**clean, **env})
        return r.returncode, r.stdout.strip().splitlines()[-1], r.stdout + r.stderr

    # -- con comandos ------------------------------------------------------
    def test_a_broken_product_fails(self):
        self.commands("exit 0", "exit 3")
        self.assertEqual(self.verify()[:2], (1, "Resultado: FAIL"))

    def test_a_product_that_works(self):
        self.commands("exit 0")
        self.assertEqual(self.verify()[:2], (0, "Resultado: PASS"))

    def test_red_tests_waiting_for_their_implementation(self):
        self.commands("exit 1")
        for red in ("automated_validation", "human_review", "done"):
            for waiting in ("backlog", "ready", "in_progress", "blocked"):
                if waiting in ("ready", "in_progress") and red != "done":
                    continue  # no se puede: su dependencia no está terminada
                with self.subTest(f"{red}, {waiting}"):
                    self.task(1, red, "test", evidence=[RED])
                    self.task(2, waiting, depends=[1])
                    code, last, out = self.verify()
                    self.assertEqual((code, last), (0, "Resultado: ROJO ESPERADO"), out)
                    self.assertIn("los tests de TASK-001 esperan a TASK-002", out)
                    self.assertNotIn("dice que ha terminado", out, "los tests en rojo son lo que entrega")

    def test_whoever_says_it_is_finished_must_be_green(self):
        self.commands("exit 1")
        self.task(1, "done", "test", evidence=[RED])
        for finished in ("automated_validation", "human_review", "done"):
            with self.subTest(finished):
                self.task(2, finished, depends=[1], evidence=[GREEN])
                self.assertEqual(self.verify()[:2], (1, "Resultado: FAIL"))

    def test_what_does_not_make_red_expected(self):
        self.commands("exit 1")
        cases = {
            "nadie depende de los tests": [(1, "done", "test", (), [RED])],
            "los tests aún se están escribiendo": [(1, "in_progress", "test", (), [RED]), (2, "backlog", "task", (1,), [])],
            "los tests decían estar en verde": [(1, "done", "test", (), [GREEN]), (2, "backlog", "task", (1,), [])],
            "se entregaron en verde y el rojo es de una revisión": [(1, "done", "test", (), [GREEN, dict(REVIEW, by="qa", verdict="FAIL")]), (2, "backlog", "task", (1,), [])],
            "no es una tarea de tests": [(1, "human_review", "task", (), [RED]), (2, "backlog", "task", (1,), [])],
        }
        for name, tasks in cases.items():
            with self.subTest(name):
                for old in self.p.path("docs/06-delivery/tasks").glob("TASK-*.json"):
                    old.unlink()
                for number, status, kind, depends, evidence in tasks:
                    self.task(number, status, kind, depends, evidence)
                self.assertEqual(self.verify()[:2], (1, "Resultado: FAIL"))

    def test_two_implementations_waiting_for_the_same_tests(self):
        # TASK-003 depende de TASK-002, así que nadie puede aprobarla todavía. Si no contara, TASK-002 no se podría fusionar nunca.
        self.commands("exit 1")
        self.task(1, "done", "test", evidence=[RED])
        self.task(3, "backlog", depends=[1, 2])
        for status in ("automated_validation", "human_review", "done"):
            with self.subTest(status):
                self.task(2, status, depends=[1], evidence=[GREEN])
                code, last, out = self.verify()
                self.assertEqual((code, last), (0, "Resultado: ROJO ESPERADO"), out)
                self.assertIn("los tests de TASK-001 esperan a TASK-003", out)
                self.assertEqual("TASK-002 dice que ha terminado" in out, status != "done", out)

    def test_only_the_last_command_can_be_red(self):
        self.task(1, "done", "test", evidence=[RED])
        self.task(2, "backlog", depends=[1])
        for commands, expected in ((("exit 0", "exit 1"), 0), (("exit 1", "exit 0"), 1), (("exit 1", "exit 1"), 1), (("exit 1",), 0)):
            with self.subTest(commands):
                self.commands(*commands)
                code, last, out = self.verify()
                self.assertEqual((code, last), (expected, "Resultado: FAIL" if expected else "Resultado: ROJO ESPERADO"))
                self.assertEqual("solo se acepta que falle el último comando" in out, bool(expected), out)
                self.assertEqual("únelo al último con &&" in out, bool(expected), out)

    def test_type_checking_the_tests_goes_with_them(self):
        # Un test que usa una función que aún no existe tampoco pasa la comprobación de tipos (tsc, mypy).
        self.task(1, "done", "test", evidence=[RED])
        self.task(2, "backlog", depends=[1])
        self.commands("exit 0", "exit 2 && exit 1")
        self.assertEqual(self.verify()[:2], (0, "Resultado: ROJO ESPERADO"))

    def test_running_out_of_time_is_never_expected(self):
        self.commands("los tests")
        self.task(1, "done", "test", evidence=[RED])
        self.task(2, "backlog", depends=[1])
        out = io.StringIO()
        with mock.patch.object(aps.subprocess, "run", side_effect=subprocess.TimeoutExpired("los tests", 60)), contextlib.redirect_stdout(out):
            code = aps.main(["--root", str(self.p.dir), "verify"])
        self.assertEqual((code, out.getvalue().strip().splitlines()[-1]), (1, "Resultado: FAIL"))
        self.assertIn("TIMEOUT", out.getvalue())
        self.assertIn("sin agotar su tiempo", out.getvalue())

    def test_a_failure_says_how_to_connect_the_tests_with_their_implementation(self):
        self.commands("exit 1")
        self.task(1, "done", "test", evidence=[RED])
        self.task(2, "backlog")
        code, _, out = self.verify()
        self.assertEqual(code, 1)
        self.assertIn("TASK-001 entregó tests en rojo y ninguna tarea depende de ella", out)
        self.assertIn("dependency_ids", out)

    def test_expected_red_does_not_hide_an_invalid_project(self):
        self.commands("exit 1")
        self.task(1, "done", "test", evidence=[RED])
        self.task(2, "backlog", depends=[1])
        self.task(3, "backlog", depends=[9])  # no existe
        self.assertEqual(self.verify()[:2], (1, "Resultado: FAIL"))

    def test_expected_red_is_visible_in_the_pr(self):
        self.commands("exit 1")
        self.task(1, "done", "test", evidence=[RED])
        self.task(2, "backlog", depends=[1])
        self.assertRegex(self.verify(GITHUB_ACTIONS="true")[2], r"(?m)^::warning title=Rojo esperado::.*TASK-001.*TASK-002")
        self.assertNotIn("::warning", self.verify()[2])

    # -- sin comandos ------------------------------------------------------
    def test_new_project_without_product(self):
        self.commands()
        self.assertEqual(self.verify()[:2], (0, "Resultado: SIN PRUEBAS DE PRODUCTO"))
        self.task(1, "in_progress")  # la primera tarea puede ser la que crea el proyecto
        self.assertEqual(self.verify()[:2], (0, "Resultado: SIN PRUEBAS DE PRODUCTO"))

    def test_without_commands_an_invalid_project_still_fails(self):
        self.commands()
        self.task(1, "backlog", depends=[9])  # no existe
        self.assertEqual(self.verify()[:2], (1, "Resultado: SIN PRUEBAS DE PRODUCTO"))

    def test_finished_work_without_a_way_to_test_it(self):
        self.commands()
        for status in ("automated_validation", "human_review", "done"):
            with self.subTest(status):
                self.task(1, status, evidence=[GREEN])
                code, last, out = self.verify()
                self.assertEqual((code, last), (1, "Resultado: SIN PRUEBAS DE PRODUCTO"))
                self.assertIn("verify.commands", out)


@unittest.skipUnless((REPO / "copier.yml").exists(), "en un proyecto generado, product.yml es suyo y puede cambiarlo")
class ProductWorkflowTest(unittest.TestCase):
    TEXT = (REPO / ".github/workflows/product.yml").read_text(encoding="utf-8") if (REPO / ".github/workflows/product.yml").exists() else ""

    def test_runs_the_product_checks_in_every_pr(self):
        self.assertRegex(self.TEXT, r"(?m)^  product:$")
        self.assertRegex(self.TEXT, r"(?m)^        run: python3 scripts/aps\.py verify$")
        self.assertRegex(self.TEXT, r"(?m)^    types: \[opened, synchronize, reopened, edited\]$", "cambiar la rama de destino repite el check")
        self.assertNotRegex(self.TEXT, r"(?m)^    if:", "un job omitido cuenta como correcto")

    def test_least_privilege_and_pinned_actions(self):
        self.assertRegex(self.TEXT, r"(?m)^permissions:\n  contents: read$")
        self.assertIn("persist-credentials: false", self.TEXT)
        uses = [line for line in self.TEXT.splitlines() if "uses:" in line]
        self.assertGreaterEqual(len(uses), 3, "checkout y los ejemplos comentados de JDK y Node")
        for line in uses:
            self.assertRegex(line, r"uses: [\w./-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$")

    def test_belongs_to_the_project(self):
        copier = (REPO / "copier.yml").read_text(encoding="utf-8")
        self.assertIn('\n  - ".github/workflows/product.yml"', copier[copier.index("_skip_if_exists:"):copier.index("_tasks:")])


if __name__ == "__main__":
    unittest.main()
