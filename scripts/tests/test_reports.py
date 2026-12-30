"""Informes (trazabilidad, tablero, métricas) y migración desde la v1 (AUD-018)."""
import contextlib
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import aps  # noqa: E402
from apslib import reports  # noqa: E402
from apslib.project import Project  # noqa: E402
from helpers import TempProject, task  # noqa: E402

REQS = (
    "# Requisitos\n\n| ID | Requisito | Prioridad | Estado |\n|---|---|---|---|\n"
    "| FR-101 | La app deberá mostrar las actividades | Must | Aprobado |\n"
    "| FR-102 | La app deberá filtrar por fecha | Must | Aprobado |\n"
    "| FR-1000 | La app deberá exportar | Could | Aprobado |\n"
    "| NFR-001 | La lista deberá cargar en 1 s | Must | Propuesto |\n"
)


class ReportsTestCase(unittest.TestCase):
    git = False

    def setUp(self):
        self.p = TempProject(git=self.git)
        self.addCleanup(self.p.cleanup)

    @property
    def project(self):
        return Project.load(self.p.dir)

    def run_aps(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = aps.main(["--root", str(self.p.dir), *args])
        return code, out.getvalue()


class TraceabilityTest(ReportsTestCase):
    def setUp(self):
        super().setUp()
        self.p.write("docs/02-product/functional-requirements.md", REQS)

    def rows(self):
        text = reports.traceability(self.project)
        return text, {l.split("|")[1].strip(): l for l in text.splitlines() if l.startswith(("| FR-", "| NFR-"))}

    def test_links_requirement_task_criteria_and_passing_evidence(self):
        self.p.write_task(task(
            acceptance_criteria=[{"id": f"AC-00{n}", "given": "a", "when": "b", "then": "c"} for n in (1, 2)],
            evidence=[{"type": "test_report", "ref": "r", "summary": "s", "ac_ids": ["AC-001"], "verdict": "PASS"},
                      {"type": "test_report", "ref": "r", "summary": "s", "ac_ids": ["AC-002"], "verdict": "FAIL"}]))
        _, rows = self.rows()
        self.assertTrue(rows["FR-101"].endswith("| TASK-001 | backlog | AC-001, AC-002 | AC-001 |"), rows["FR-101"])

    def test_reports_only_approved_requirements_without_task(self):
        self.p.write_task(task())
        text, rows = self.rows()
        self.assertIn("Requisitos aprobados sin tarea: FR-102, FR-1000\n", text)
        self.assertIn("| NFR-001 | Propuesto |", rows["NFR-001"])
        self.assertTrue(rows["NFR-001"].endswith("| — | — | — | — |"))

    def test_sorts_ids_by_number(self):
        self.assertEqual(list(self.rows()[1]), ["FR-101", "FR-102", "FR-1000", "NFR-001"])

    def test_full_coverage_and_orphan_tasks(self):
        self.p.write_task(task(requirement_ids=["FR-101", "FR-102", "FR-1000"]))
        self.p.write_task(task(id="TASK-002", requirement_ids=[]))
        self.p.write_task(task(id="TASK-003", type="spike", requirement_ids=[]))
        text, _ = self.rows()
        self.assertIn("Todos los requisitos aprobados tienen al menos una tarea.", text)
        self.assertIn("Historias/tareas sin requisito: TASK-002\n", text)

    def test_command_writes_the_matrix(self):
        self.p.write_task(task())
        code, _ = self.run_aps("trace")
        self.assertEqual(code, 0)
        self.assertEqual(self.p.path("build/traceability.md").read_text(encoding="utf-8"), reports.traceability(self.project))


class BoardTest(ReportsTestCase):
    def setUp(self):
        super().setUp()
        self.p.write_task(task(status="blocked", notes="Falta decidir | la API\ncon Ana"))
        self.p.write_task(task(id="TASK-002", status="in_progress", notes="Nota interna", branch="task/TASK-002"))
        self.p.write_task(task(id="TASK-003", status="done"))

    def test_a_title_does_not_break_the_table(self):
        self.p.write_task(task(id="TASK-009", status="needs_definition", title="Elegir A | B\nen la lista"))
        self.assertIn("| TASK-009 — Elegir A \\| B en la lista | needs_definition |", reports.board_markdown(self.project))

    def test_lists_open_tasks_and_explains_only_the_blocked_ones(self):
        board = reports.board_markdown(self.project)
        self.assertIn("in_progress: 1 · ", board)
        self.assertIn("done: 1 · blocked: 1", board)
        self.assertIn("| TASK-001 — Mostrar el calendario | blocked | low | Falta decidir / la API con Ana |  |", board)
        self.assertIn("| TASK-002 — Mostrar el calendario | in_progress | low |  | task/TASK-002 |", board)
        self.assertNotIn("TASK-003", board)
        self.assertLess(board.index("TASK-002"), board.index("TASK-001"), "orden por estado, no por ID")

    def test_replaces_only_the_block_between_markers(self):
        path = self.p.write("PROGRESS.md", f"# Progreso\n\nantes\n{reports.BOARD_START}\nviejo\n{reports.BOARD_END}\ndespués\n")
        self.assertTrue(reports.write_board(self.project, path))
        text = path.read_text(encoding="utf-8")
        self.assertEqual(text, f"# Progreso\n\nantes\n{reports.board_markdown(self.project)}\ndespués\n")
        self.assertTrue(reports.write_board(self.project, path))
        self.assertEqual(path.read_text(encoding="utf-8"), text, "repetirlo no cambia nada")

    def test_adds_the_block_if_there_are_no_markers(self):
        path = self.p.write("PROGRESS.md", "# Progreso\n")
        self.assertTrue(reports.write_board(self.project, path))
        self.assertEqual(path.read_text(encoding="utf-8"), f"# Progreso\n\n## Tablero\n\n{reports.board_markdown(self.project)}\n")

    def test_does_not_create_the_file(self):
        path = self.p.path("PROGRESS.md")
        self.assertFalse(reports.write_board(self.project, path))
        self.assertFalse(path.exists())

    def test_summary_for_the_session(self):
        text = reports.status_summary(self.project)
        self.assertIn("Tareas: in_progress=1, done=1, blocked=1", text)
        self.assertIn("En curso: TASK-002 (in_progress) Mostrar el calendario", text)
        self.assertIn("Bloqueadas: TASK-001 (blocked)", text)
        self.assertNotIn("Listas:", text)

    def test_summary_shortens_titles_without_splitting_words(self):
        self.assertEqual(reports._short("Mostrar el calendario, completo", 25), "Mostrar el calendario…")
        self.assertEqual(reports._short("Mostrar  el\ncalendario"), "Mostrar el calendario")


class MetricsTest(ReportsTestCase):
    git = True

    def walk(self, tid, steps):
        """Un commit por estado, en el día indicado de enero."""
        for day, status in steps:
            stamp = f"2026-01-{day:02d}T12:00:00+00:00"
            self.p.write_task(task(id=tid, status=status))
            with mock.patch.dict(os.environ, {"GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}):
                self.p.commit_all(f"{tid} {status}")

    def test_history_rework_and_cycle_time(self):
        self.walk("TASK-001", [(1, "backlog"), (2, "ready"), (3, "in_progress"), (4, "human_review"), (5, "done")])
        self.walk("TASK-002", [(1, "ready"), (2, "in_progress"), (3, "automated_validation"), (4, "in_progress"),
                               (5, "human_review"), (6, "in_progress"), (7, "human_review"), (11, "done")])
        self.walk("TASK-003", [(1, "backlog")])
        data = reports.metrics(self.project)
        self.assertEqual(data["tasks"]["TASK-001"], {
            "history": ["backlog", "ready", "in_progress", "human_review", "done"], "rework": 0, "cycle_days": 3.0})
        self.assertEqual((data["tasks"]["TASK-002"]["rework"], data["tasks"]["TASK-002"]["cycle_days"]), (2, 10.0))
        self.assertEqual(data["tasks"]["TASK-003"], {"history": ["backlog"], "rework": 0})
        self.assertEqual(data["summary"], {
            "tasks_done": 2, "first_pass_acceptance": 0.5, "rework_loops": 2, "median_cycle_days": 10.0})

    def test_without_finished_tasks(self):
        self.walk("TASK-001", [(1, "backlog")])
        code, out = self.run_aps("metrics")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {
            "tasks_done": 0, "first_pass_acceptance": None, "rework_loops": 0, "median_cycle_days": None})

    def test_ignores_commits_with_broken_json(self):
        self.walk("TASK-001", [(1, "backlog")])
        self.p.write("docs/06-delivery/tasks/TASK-001.json", "{")
        self.p.commit_all("JSON roto")
        self.walk("TASK-001", [(3, "ready")])
        self.assertEqual(reports.metrics(self.project)["tasks"]["TASK-001"]["history"], ["backlog", "ready"])


class MetricsWithoutGitTest(ReportsTestCase):
    def test_says_so_instead_of_failing(self):
        self.assertEqual(reports.metrics(self.project), {"error": "no es un repositorio git"})


class MigrateV1Test(ReportsTestCase):
    REL = "docs/06-delivery/tasks/TASK-001.json"

    def v1_task(self, role):
        old = task(schema_version=None, risk=None, status="in_progress", approvals=[{"gate": "ready", "by": "ana", "at": "2026-01-01"}])
        old["execution"]["agent_role"] = role
        self.p.write_task(old)
        return old

    def migrated(self):
        return json.loads(self.p.path(self.REL).read_text(encoding="utf-8"))

    def test_adapts_the_schema_without_touching_status_or_approvals(self):
        old = self.v1_task("QA Agent")
        code, out = self.run_aps("migrate-v1")
        new = self.migrated()
        self.assertEqual(code, 0)
        self.assertIn(f"Migrada {self.REL}", out)
        self.assertEqual(next(iter(new)), "schema_version")
        self.assertEqual((new["schema_version"], new["risk"], new["evidence"]), (2, "medium", []))
        self.assertEqual(new["execution"], {**old["execution"], "agent_role": "qa"})
        for key in set(old) - {"execution"}:
            self.assertEqual(new[key], old[key], key)

    def test_unknown_role_becomes_developer(self):
        self.v1_task("Mago")
        self.run_aps("migrate-v1")
        self.assertEqual(self.migrated()["execution"]["agent_role"], "developer")

    def test_v2_tasks_are_left_alone(self):
        path = self.p.write_task(task())
        before = path.read_bytes()
        _, out = self.run_aps("migrate-v1")
        self.assertIn("0 tarea(s) migradas", out)
        self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
