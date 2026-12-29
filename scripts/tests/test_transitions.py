"""Saltos de estado: qué deja pasar la puerta con la etiqueta, qué no, y cómo los evita el hook."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from apslib import gate  # noqa: E402
from apslib.policy import decide_file_edit  # noqa: E402
from apslib.project import STATUSES, Project  # noqa: E402
from helpers import TempProject, task  # noqa: E402

READY = [{"gate": "ready", "by": "ana", "at": "2026-12-28"}]
REL = "docs/06-delivery/tasks/TASK-001.json"


class GateStepsTest(unittest.TestCase):
    def setUp(self):
        self.p = TempProject(git=True)
        self.addCleanup(self.p.cleanup)

    def commit(self, status, approvals):
        self.p.write_task(task(status=status, **({"approvals": approvals} if approvals else {})))
        self.p.commit_all(str(status))

    def walk(self, start, *steps, approvals=READY):
        """(tipo, detalle) de los avisos de estado de una rama con un commit por estado. start=None: la tarea nace en la rama."""
        self.p.git("switch", "-q", "main")
        self.p.git("switch", "-q", "-C", "origen")
        if start:
            self.commit(start, approvals)
        base = self.p.git("rev-parse", "HEAD").strip()
        for status in steps:
            self.commit(status, approvals)
        return [(f.kind, f.detail) for f in gate.collect(Project.load(self.p.dir), base) if f.category == "status"]

    def kinds(self, *walk, **kw):
        return [kind for kind, _ in self.walk(*walk, **kw)]

    def test_a_skipped_working_state_can_be_approved(self):
        for before, after in (("ready", "automated_validation"), ("ready", "human_review"), ("in_progress", "human_review"),
                              ("human_review", "automated_validation"), ("in_progress", "backlog"), ("done", "human_review")):
            with self.subTest(f"{before} → {after}"):
                self.assertEqual(self.walk(before, after), [("human_gate", f"{before} → {after}, con un estado intermedio sin registrar")])

    def test_skipping_the_approval_of_the_scope_is_still_invalid(self):
        for before in ("backlog", "needs_definition"):
            for after in ("in_progress", "automated_validation", "human_review"):
                with self.subTest(f"{before} → {after}"):  # aunque conserve una aprobación antigua
                    (kind, detail), = self.walk(before, after)
                    self.assertEqual(kind, "invalid")
                    self.assertIn(f"transición no permitida {before} → {after}", detail)

    def test_skipping_the_final_review_is_still_invalid(self):
        for before in set(STATUSES) - {"human_review", "done"}:
            with self.subTest(before):
                (kind, detail), = self.walk(before, "done")
                self.assertEqual(kind, "invalid")
                self.assertIn(f"transición no permitida {before} → done", detail)

    def test_from_blocked_it_depends_on_whether_it_was_approved(self):
        self.assertEqual(self.kinds("blocked", "human_review"), ["human_gate"])
        self.assertEqual(self.kinds("blocked", "human_review", approvals=None), ["invalid"])
        self.assertEqual(self.kinds("in_progress", "blocked", "human_review"), ["human_gate"])
        self.assertEqual(self.kinds("backlog", "blocked", "human_review", approvals=None), ["invalid"])
        # Aprobada antes, pero devuelta a definición dentro de la rama: lo que cuenta es lo último.
        self.assertEqual(self.kinds("in_progress", "needs_definition", "blocked", "human_review")[-1], "invalid")

    def test_blocked_is_not_a_way_around_the_approval(self):
        # De blocked se vuelve a in_progress sin pasar por ready, pero una tarea nueva no puede estrenarse así.
        steps = ("in_progress", "automated_validation", "human_review", "done")
        for first in (("blocked",), ("backlog", "blocked")):
            with self.subTest(" → ".join(first)):
                found = self.walk(None, *first, *steps, approvals=None)
                self.assertIn(("invalid", "transición no permitida blocked → in_progress: nadie ha aprobado su alcance"), found)
        self.assertNotIn("invalid", self.kinds(None, "blocked", "ready", "blocked", "in_progress", approvals=None))
        self.assertEqual(self.kinds("blocked", "in_progress"), [], "aprobada antes de bloquearse")

    def test_new_task(self):
        self.assertEqual(self.kinds(None, "blocked", approvals=None), ["human_gate"])
        self.assertEqual(self.kinds(None, "in_progress", approvals=None), ["invalid"])
        self.assertEqual(self.kinds(None, "blocked", "automated_validation", approvals=None), ["human_gate", "invalid"])

    def test_a_status_that_does_not_exist_is_still_invalid(self):
        self.assertEqual(self.kinds("in_progress", "terminada"), ["invalid"])
        self.assertEqual(self.kinds("terminada", "human_review"), ["invalid"])
        self.assertEqual(self.kinds(None, "terminada"), ["invalid"])

    def test_the_whole_way_step_by_step_only_asks_for_the_end(self):
        self.assertEqual(self.walk("ready", "in_progress", "automated_validation", "human_review", "done"), [("human_gate", "human_review → done")])


class HookStepsTest(unittest.TestCase):
    """El hook compara con el último commit, como hará la puerta."""

    def setUp(self):
        self.p = TempProject(git=True)
        self.addCleanup(self.p.cleanup)

    def commit(self, status, **extra):
        self.write(status, **extra)
        self.p.commit_all(status)

    def write(self, status, **extra):
        self.p.write_task(task(status=status, approvals=READY, **extra))

    def try_status(self, status):
        text = self.p.path(REL).read_text(encoding="utf-8")
        current = json.loads(text)["status"]
        return decide_file_edit(Project.load(self.p.dir), "Edit", {
            "file_path": str(self.p.path(REL)), "old_string": f'"status": "{current}"', "new_string": f'"status": "{status}"'}, env={})

    def assertDeny(self, decision, *fragments):
        self.assertIsNotNone(decision, "se esperaba un bloqueo")
        self.assertEqual(decision.decision, "deny")
        for fragment in fragments:
            self.assertIn(fragment, decision.reason)

    def test_skipping_a_state(self):
        self.commit("in_progress")
        self.assertDeny(self.try_status("human_review"), "TASK-001 no puede pasar a 'human_review': desde 'in_progress' tiene que pasar antes por automated_validation, en su propio commit")
        self.assertDeny(self.try_status("backlog"), "antes por needs_definition o blocked")

    def test_skipping_two_states(self):
        self.commit("ready")
        self.assertDeny(self.try_status("human_review"), "antes por in_progress")

    def test_two_states_in_the_same_commit(self):
        self.commit("in_progress")
        self.write("automated_validation")
        self.assertDeny(self.try_status("human_review"), "en el último commit está en 'in_progress'; haz antes uno con el estado 'automated_validation'")
        self.p.commit_all("valida")
        self.assertIsNone(self.try_status("human_review"))

    def test_from_blocked(self):
        self.commit("blocked", notes="Falta una decisión")
        self.assertDeny(self.try_status("human_review"), "antes por in_progress")
        self.assertIsNone(self.try_status("in_progress"))

    def test_ordinary_steps(self):
        for before, after in (("ready", "in_progress"), ("in_progress", "automated_validation"), ("automated_validation", "human_review"),
                              ("automated_validation", "in_progress"), ("human_review", "in_progress"), ("in_progress", "blocked"),
                              ("in_progress", "needs_definition")):
            with self.subTest(f"{before} → {after}"):
                self.commit(before, notes=f"antes de {after}")
                self.assertIsNone(self.try_status(after))

    def test_what_counts_is_the_last_commit(self):
        # Se bloqueó y se arregló sin hacer commit: en la rama solo se verá in_progress → automated_validation.
        self.commit("in_progress")
        self.write("blocked", notes="Falta una decisión")
        self.assertIsNone(self.try_status("in_progress"))
        self.assertIsNone(self.try_status("automated_validation"))

    def test_an_approval_that_is_not_in_a_commit_yet(self):
        # `aps approve --no-commit`: si el siguiente commit ya dice in_progress, nadie verá que pasó por ready.
        for before in ("backlog", "blocked"):
            for after in ("in_progress", "automated_validation"):
                with self.subTest(f"{before}, ready → {after}"):
                    self.commit(before, notes=f"antes de {after}")
                    self.write("ready", notes=f"antes de {after}")
                    self.assertDeny(self.try_status(after), f"en el último commit está en '{before}'; haz antes uno con el estado 'ready'")

    def test_the_message_is_complete_even_if_there_is_no_single_step(self):
        self.commit("backlog")
        self.write("in_progress")  # cambiado por fuera del hook
        self.assertDeny(self.try_status("human_review"), "desde 'backlog' no se puede llegar ahí en un paso")

    def test_solving_a_merge_can_take_the_status_of_the_other_branch(self):
        self.commit("in_progress")
        self.p.git("switch", "-qc", "task/TASK-001")
        self.commit("blocked", notes="Falta una decisión")
        self.p.git("switch", "-q", "main")
        self.commit("automated_validation")
        self.p.git("switch", "-q", "task/TASK-001")
        self.assertDeny(self.try_status("automated_validation"), "in_progress")
        self.p.git("merge", "--no-commit", "-s", "ours", "main")
        self.assertIsNone(self.try_status("automated_validation"))
        self.assertDeny(self.try_status("human_review"), "in_progress")

    def test_a_new_task_can_move_between_drafts_without_a_commit(self):
        self.write("backlog", notes="Falta el criterio de vacío")
        self.assertIsNone(self.try_status("needs_definition"))

    def test_a_committed_status_that_does_not_exist_can_be_fixed(self):
        self.commit("terminada")
        self.write("in_progress")
        self.assertIsNone(self.try_status("automated_validation"))

    def test_an_uncommitted_jump_does_not_count_as_a_step(self):
        self.commit("ready")
        self.write("human_review")  # cambiado por fuera del hook
        self.assertDeny(self.try_status("automated_validation"), "desde 'ready' tiene que pasar antes por in_progress")

    def test_task_that_is_not_in_any_commit(self):
        self.write("ready")
        self.assertDeny(self.try_status("in_progress"), "aún no está en ningún commit; haz antes uno con el estado 'ready'")

    def test_changes_that_do_not_touch_the_status(self):
        self.commit("in_progress")
        self.write("human_review")  # cambiado por fuera del hook: seguir escribiendo notas no lo empeora
        text = self.p.path(REL).read_text(encoding="utf-8")
        self.assertIsNone(decide_file_edit(Project.load(self.p.dir), "Write", {
            "file_path": str(self.p.path(REL)), "content": text.replace('"title"', '"notes": "Lista con datos y vacía",\n  "title"')}, env={}))

    def test_project_inside_a_bigger_repository(self):
        outer = TempProject(git=True)
        self.addCleanup(outer.cleanup)
        inner = outer.path("apps/uno")
        for rel, text in (("ai-project.json", outer.path("ai-project.json").read_text(encoding="utf-8")),
                          (REL, json.dumps(task(status="in_progress", approvals=READY), indent=2))):
            outer.write(f"apps/uno/{rel}", text)
        outer.commit_all("proyecto en una subcarpeta")

        def attempt(status):
            return decide_file_edit(Project.load(inner), "Edit", {"file_path": str(inner / REL), "old_string": '"status": "in_progress"',
                                                                  "new_string": f'"status": "{status}"'}, env={})
        self.assertDeny(attempt("human_review"), "automated_validation")
        self.assertIsNone(attempt("automated_validation"))


class NoRepositoryTest(unittest.TestCase):
    def test_without_git_there_is_nothing_to_compare_with(self):
        p = TempProject()
        self.addCleanup(p.cleanup)
        p.write_task(task(status="in_progress", approvals=READY))
        text = p.path(REL).read_text(encoding="utf-8").replace('"in_progress"', '"automated_validation"')
        self.assertIsNone(decide_file_edit(Project.load(p.dir), "Write", {"file_path": str(p.path(REL)), "content": text}, env={}))


if __name__ == "__main__":
    unittest.main()
