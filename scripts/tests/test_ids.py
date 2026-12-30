"""`next-id`: el siguiente ID libre tiene en cuenta lo que ya hay en las demás ramas."""
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import aps  # noqa: E402
from apslib.project import Project  # noqa: E402
from helpers import REPO, TempProject, task  # noqa: E402

REQUIREMENTS = "| ID | Requisito | Prioridad | Estado |\n|---|---|---|---|\n| {} | Cuando el socio pulsa, la app deberá responder | Must | Propuesto |\n"


class NextIdTest(unittest.TestCase):
    def setUp(self):
        self.p = TempProject(git=True)
        self.addCleanup(self.p.cleanup)
        shutil.copytree(REPO / "specs/_template", self.p.path("specs/_template"))
        shutil.copy2(REPO / "docs/06-delivery/tasks/TASK-000-template.json", self.p.path("docs/06-delivery/tasks/TASK-000-template.json"))
        self.p.commit_all("plantillas")

    def next(self, kind, prefix="TASK"):
        return aps.next_id(Project.load(self.p.dir), kind, prefix)

    def aps(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(aps.main(["--root", str(self.p.dir), *args]), 0)
        return out.getvalue()

    def branch(self, name, files):
        self.p.git("switch", "-qc", name, "main")
        for rel, text in files.items():
            self.p.write(rel, text)
        self.p.commit_all(name)
        self.p.git("switch", "-q", "main")

    def test_two_branches_already_pushed(self):
        remote = tempfile.mkdtemp(prefix="aps-remoto-")
        self.addCleanup(shutil.rmtree, remote, True)
        subprocess.run(["git", "init", "-q", "--bare", remote], check=True)
        self.p.git("remote", "add", "origin", remote)
        self.p.git("switch", "-qc", "spec/uno")
        self.aps("new-spec", "calendario", "--title", "Calendario", "--epic", "EP-001")
        self.p.commit_all("uno")
        self.p.git("push", "-q", "origin", "spec/uno")
        self.p.git("switch", "-q", "main")
        self.p.git("branch", "-qD", "spec/uno")  # como en el ordenador de otra persona: solo se conoce la rama remota
        self.p.git("switch", "-qc", "spec/dos")
        self.assertEqual(self.next("SPEC"), "SPEC-002")
        self.assertIn("SPEC-002", self.aps("new-spec", "reservas", "--title", "Reservas", "--epic", "EP-001"))
        self.assertTrue(self.p.path("specs/002-reservas/spec.md").exists())

    def test_every_kind_of_id(self):
        self.branch("otra", {
            "specs/004-reservas/spec.md": "---\nid: SPEC-004\n---\n" + REQUIREMENTS.format("FR-120"),
            "specs/004-reservas/tasks/TASK-007.json": "{}",
            "docs/06-delivery/tasks/BUG-003.json": "{}",
            "docs/04-architecture/adr/ADR-0009-cache.md": "# ADR\n",
            "docs/06-delivery/epics.json": '{"project_id": "TEST", "epics": [{"id": "EP-001"}, {"id": "EP-005"}, 3]}',
        })
        self.assertEqual({k: self.next(k) for k in ("SPEC", "FR", "NFR", "TASK", "ADR", "EP")},
                         {"SPEC": "SPEC-005", "FR": "FR-121", "NFR": "NFR-001", "TASK": "TASK-008", "ADR": "ADR-0010", "EP": "EP-006"})
        self.assertEqual(self.next("TASK", "BUG"), "BUG-004")

    def test_what_is_not_an_id_does_not_count(self):
        self.branch("otra", {
            "src/TASK-900.json": "{}", "notas/specs/800-x/spec.md": "x", "docs/06-delivery/epics.json": "{roto",
            "specs/_borrador/tasks/TASK-901.json": "{}", "docs/02-product/ejemplo.md": REQUIREMENTS.format("FR-300").replace("Cuando el socio pulsa, la app deberá responder", "[...]"),
        })
        self.assertEqual([self.next(k) for k in ("SPEC", "TASK", "FR", "EP")], ["SPEC-001", "TASK-001", "FR-102", "EP-002"])

    def test_a_new_task_has_no_errors(self):
        self.aps("new-task", "--epic", "EP-001", "--title", "Mostrar el calendario")
        self.assertIn("OK: 1 tarea", self.aps("validate"))  # self.aps ya exige que termine en 0
        data = json.loads(self.p.path("docs/06-delivery/tasks/TASK-001.json").read_text(encoding="utf-8"))
        self.assertEqual((data["requirement_ids"], data["epic_id"]), ([], "EP-001"))
        self.aps("new-task", "--epic", "EP-001", "--title", "Otra", "--prefix", "RR")
        self.assertTrue(self.p.path("docs/06-delivery/tasks/RR-001.json").exists())

    def failed(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertNotEqual(aps.main(["--root", str(self.p.dir), *args]), 0)
        return err.getvalue()

    def test_an_epic_that_does_not_exist(self):
        for command in (["new-task", "--title", "x"], ["new-spec", "x", "--title", "x"]):
            message = self.failed(*command, "--epic", "EP-009")
            self.assertIn("EP-009", message)
            self.assertIn("EP-001", message)
        self.assertEqual([p.name for p in self.p.path("docs/06-delivery/tasks").glob("*.json")], ["TASK-000-template.json"])

    def test_an_unknown_kind_is_not_a_task(self):
        self.assertIn("--prefix RR", self.failed("next-id", "RR"))
        self.assertEqual(self.aps("next-id", "task", "--prefix", "RR").strip(), "RR-001")

    def test_it_does_not_use_the_network(self):
        real, called = subprocess.run, []

        def spy(args, *a, **kw):
            called.append(args)
            return real(args, *a, **kw)

        with mock.patch("subprocess.run", spy):
            self.next("SPEC")
        self.assertTrue(called)
        self.assertEqual([c for c in called if {"fetch", "pull", "ls-remote", "remote"} & set(c)], [])

    def test_without_git_it_uses_what_is_on_disk(self):
        shutil.rmtree(self.p.path(".git"))
        self.p.write_task(task(id="TASK-004"))
        self.assertEqual(self.next("TASK"), "TASK-005")
        with mock.patch("subprocess.run", side_effect=FileNotFoundError):
            self.assertEqual(self.next("TASK"), "TASK-005")


if __name__ == "__main__":
    unittest.main()
