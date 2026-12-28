"""Huella del alcance: lo que se ejecuta es lo que se aprobó, sea cual sea el camino (AUD-002)."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from apslib import rules, scope  # noqa: E402
from apslib.policy import decide_file_edit  # noqa: E402
from apslib.project import Project  # noqa: E402
from helpers import REPO, TempProject, task  # noqa: E402

REL = "docs/06-delivery/tasks/TASK-001.json"
TEST = "src/calendar/test/CalendarTest.kt"


def approved_task(status="in_progress", stamp=True, **changes):
    """Tarea aprobada con ese alcance. Con stamp=False, como las de la v2.2.0: sin huella."""
    data = task(status=status, branch="task/TASK-001")
    data["execution"]["locked_paths"] = ["src/calendar/test/**"]
    data.update(changes)
    entry = {"gate": "ready", "by": "ana", "at": "2026-12-01"}
    if stamp:
        entry["scope_sha256"] = scope.scope_sha256(data)
    return dict(data, approvals=[entry])


class ScopeTestCase(unittest.TestCase):
    git = False

    def setUp(self):
        self.p = TempProject(git=self.git)
        self.addCleanup(self.p.cleanup)
        self.p.write(TEST, "class CalendarTest { @Test fun a() { assertEquals(3, total()) } }\n")

    def data(self):
        return json.loads(self.p.path(REL).read_text(encoding="utf-8"))

    def report(self):
        return rules.validate_project(Project.load(self.p.dir))

    def errors(self):
        return [e for e in self.report().errors if e.startswith(REL)]

    def warnings(self):
        return [w for w in self.report().warnings if w.startswith(REL)]

    def try_write(self, rel, content):
        """Lo que haría un agente con Write: si el hook no lo deniega, queda escrito."""
        text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
        decision = decide_file_edit(Project.load(self.p.dir), "Write", {"file_path": str(self.p.dir / rel), "content": text}, env={})
        if decision is None:
            self.p.write(rel, text)
        return decision

    def assertDeny(self, decision, *fragments):
        self.assertIsNotNone(decision, "se esperaba un bloqueo")
        self.assertEqual(decision.decision, "deny")
        for fragment in fragments:
            self.assertIn(fragment, decision.reason)


class FingerprintTest(unittest.TestCase):
    def test_format_does_not_change(self):
        # Si este valor cambia, todas las aprobaciones guardadas en los proyectos dejan de valer.
        self.assertEqual(scope.scope_sha256({"id": "TASK-001", "title": "Añadir", "execution": {"b": [1, None], "a": True}}),
                         "b1f0f29a724b8771cfa67a662a3d1bcf91a56160570f11e19a9d30617e0c2949")

    def test_covers_everything_that_was_approved(self):
        base = approved_task()
        for key, value in {"title": "Otro", "risk": "critical", "acceptance_criteria": [], "test_plan": [], "requirement_ids": [],
                           "execution": {}, "definition_of_done": [], "campo_nuevo": 1}.items():
            with self.subTest(key):
                self.assertNotEqual(scope.scope_sha256(dict(base, **{key: value})), scope.scope_sha256(base))

    def test_ignores_what_an_agent_may_update_and_the_key_order(self):
        base = approved_task()
        same = dict(reversed(list(base.items())), status="blocked", evidence=[{"x": 1}], branch="b", pr="p", notes="n", owner="o",
                    approvals=[], schema_version=3, user_story=None)
        self.assertEqual(scope.scope_sha256(same), scope.scope_sha256(base))

    def test_any_text_has_a_fingerprint(self):
        self.assertEqual(len(scope.scope_sha256(task(title="\ud800"))), 64)


class BypassTest(ScopeTestCase):
    """El rodeo de AUD-002, paso a paso y solo con las herramientas de edición."""

    def test_the_whole_way_around_is_closed(self):
        self.p.write_task(approved_task())
        self.assertIsNone(self.try_write(REL, dict(self.data(), status="blocked", notes="Falta decidir el formato de fecha.")))
        weaker = dict(self.data(), risk="low", acceptance_criteria=[{"id": "AC-001", "given": "a", "when": "b", "then": "nada"}])
        self.assertIsNone(self.try_write(REL, weaker), "refinar una tarea bloqueada está permitido")
        self.assertDeny(self.try_write(TEST, "class CalendarTest\n"), "TASK-001", "locked_paths", "needs_definition")
        self.assertDeny(self.try_write(REL, dict(self.data(), status="in_progress")), "TASK-001", "aps.py approve TASK-001")
        self.assertEqual(self.data()["status"], "blocked")

    def test_refined_task_can_go_back_to_definition(self):
        self.p.write_task(approved_task("blocked", notes="El test pide lo contrario que la spec."))
        self.assertIsNone(self.try_write(REL, dict(self.data(), risk="medium")))
        self.assertIsNone(self.try_write(REL, dict(self.data(), status="needs_definition")))
        self.assertIsNone(self.try_write(TEST, "class CalendarTest\n"), "aquí ya se puede corregir: volver a trabajar exige otra aprobación")

    def test_scope_and_status_in_the_same_edit(self):
        self.p.write_task(approved_task("blocked"))
        self.assertDeny(self.try_write(REL, dict(self.data(), status="in_progress", risk="low", title="Otro")), "aps.py approve TASK-001")

    def test_blocked_task_with_the_same_scope_resumes(self):
        self.p.write_task(approved_task("blocked"))
        self.assertIsNone(self.try_write(REL, dict(self.data(), status="in_progress", notes="Decidido: formato ISO.")))

    def test_emptying_locked_paths_does_not_open_a_way_back(self):
        self.p.write_task(approved_task("blocked"))
        data = self.data()
        data["execution"]["locked_paths"] = []
        self.assertIsNone(self.try_write(REL, data))
        self.assertIsNone(self.try_write(TEST, "class CalendarTest\n"))
        self.assertDeny(self.try_write(REL, dict(self.data(), status="in_progress")), "aps.py approve TASK-001")

    def test_locked_tests_by_status(self):
        for status, locked in (("backlog", False), ("needs_definition", False), ("ready", True), ("in_progress", True), ("automated_validation", True),
                               ("human_review", True), ("blocked", True), ("done", False)):
            with self.subTest(status):
                self.p.write_task(approved_task(status))
                decision = self.try_write(TEST, "class CalendarTest\n")
                self.assertDeny(decision, "locked_paths") if locked else self.assertIsNone(decision)

    def test_blocked_task_that_was_never_approved(self):
        self.p.write_task(dict(approved_task("blocked"), approvals=[]))
        self.assertIsNone(self.try_write(TEST, "class CalendarTest\n"))

    def test_tasks_approved_before_the_fingerprint_keep_working(self):
        self.p.write_task(approved_task("blocked", stamp=False))
        self.assertIsNone(self.try_write(REL, dict(self.data(), status="in_progress")))


class ValidateScopeTest(ScopeTestCase):
    def test_scope_changed_after_the_approval(self):
        for status in ("ready", "in_progress", "automated_validation", "human_review"):
            with self.subTest(status):
                self.p.write_task(dict(approved_task(status), risk="medium"))
                self.assertEqual([e for e in self.errors() if "alcance" in e],
                                 [f"{REL}: el alcance no es el que se aprobó el 2026-12-01. Deshaz el cambio o, si es correcto, pásala a blocked y apruébala otra vez con `aps.py approve TASK-001`"])
                self.p.write_task(approved_task(status))
                self.assertEqual([e for e in self.errors() if "alcance" in e], [])

    def test_the_last_ready_approval_counts(self):
        old, new = approved_task("ready"), approved_task("ready", risk="medium")
        extra = [{"gate": "risk_accepted", "by": "ana", "at": "2026-12-03", "conditions": "x"}]
        self.p.write_task(dict(new, approvals=old["approvals"] + new["approvals"] + extra))
        self.assertEqual(self.errors(), [])
        self.p.write_task(dict(new, approvals=new["approvals"] + old["approvals"]))
        self.assertEqual(len(self.errors()), 1)

    def test_refining_is_not_an_error(self):
        for status in ("blocked", "needs_definition", "backlog"):
            with self.subTest(status):
                self.p.write_task(dict(approved_task(status), risk="medium", notes="Se está refinando"))
                self.assertEqual(self.errors(), [])

    def test_older_approvals_only_warn(self):
        self.p.write_task(approved_task("in_progress", stamp=False))
        self.assertEqual(self.errors(), [])
        self.assertTrue(any("no guarda la huella" in w for w in self.warnings()), self.warnings())

    def test_older_finished_tasks_do_not_warn(self):
        self.p.write_task(approved_task("done", stamp=False))
        self.assertEqual([w for w in self.warnings() if "huella" in w], [])

    def test_locked_paths_that_protect_nothing(self):
        cases = {"src/calendar/test/**": False, TEST: False, "src/calendar/test/": False, "src/calendar/test/Otro.kt": True, "**/*.{kt,java}": True}
        for pattern, expected in cases.items():
            for status in ("ready", "in_progress", "blocked"):
                with self.subTest(pattern=pattern, status=status):
                    data = task(status=status, notes="x")
                    data["execution"]["locked_paths"] = [pattern]
                    self.p.write_task(dict(data, approvals=[{"gate": "ready", "by": "ana", "at": "2026-12-01", "scope_sha256": scope.scope_sha256(data)}]))
                    found = [w for w in self.warnings() if "no coincide con ningún fichero" in w]
                    self.assertEqual(len(found), int(expected), found)
        self.assertIn("{}", found[0])

    def test_locked_paths_are_checked_only_while_they_matter(self):
        for status in ("backlog", "needs_definition", "done"):
            with self.subTest(status):
                data = approved_task(status)
                data["execution"]["locked_paths"] = ["src/pendiente/**"]
                self.p.write_task(data)
                self.assertEqual([w for w in self.warnings() if "locked_paths" in w], [])

    def test_repeated_keys(self):
        text = json.dumps(task(), ensure_ascii=False, indent=2)
        self.p.write(REL, text.replace('"risk": "low"', '"risk": "critical",\n  "risk": "low"').replace('"agent_role"', '"agent_role": "qa",\n "agent_role"'))
        self.assertIn(f"{REL}: claves repetidas ['agent_role', 'risk']: quien lee el fichero ve un valor y el sistema usa otro", self.errors())
        self.p.write_task(task())
        rel = "docs/02-product/prd.md"
        self.p.write(rel, "---\nstatus: approved\nstatus: in_review\n---\n# PRD\n")
        self.assertTrue(any(e.startswith(f"{rel} (front matter): claves repetidas ['status']") for e in self.report().errors))
        self.p.write(rel, "---\nstatus: in_review\nrevisores:\n  - nombre: ana\n  - nombre: luis\n---\n# PRD\n")
        self.assertEqual([e for e in self.report().errors if "repetidas" in e], [])


class ApproveScopeTest(ScopeTestCase):
    git = True

    def setUp(self):
        super().setUp()
        cfg = json.loads(self.p.path("ai-project.json").read_text(encoding="utf-8"))
        cfg["approval"]["approvers"] = ["ana"]
        self.p.write_json("ai-project.json", cfg)
        self.p.git("switch", "-q", "-c", "spec/001-calendario")

    def approve(self, *args):
        self.p.git("add", "-A")
        self.p.git("commit", "-qm", "cambio", "--allow-empty")
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
        env.update({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
        return subprocess.run([sys.executable, str(REPO / "scripts" / "aps.py"), "--root", str(self.p.dir), "approve", "TASK-001", *args],
                              capture_output=True, text=True, env=env)

    def test_writes_the_fingerprint(self):
        self.p.write_task(task())
        r = self.approve()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.data()["approvals"][-1]["scope_sha256"], scope.scope_sha256(task()))
        self.assertEqual(self.errors(), [])

    def test_refined_task_is_approved_again_and_continues(self):
        self.p.write_task(approved_task("blocked", notes="Se amplía el alcance"))
        self.assertIsNone(self.try_write(REL, dict(self.data(), risk="medium")))
        self.assertDeny(self.try_write(REL, dict(self.data(), status="in_progress")))
        r = self.approve()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([a["gate"] for a in self.data()["approvals"]], ["ready", "ready"])
        self.assertIsNone(self.try_write(REL, dict(self.data(), status="in_progress")))
        self.assertEqual(self.errors(), [])

    def test_ready_task_can_be_approved_again_only_if_needed(self):
        self.p.write_task(approved_task("ready", stamp=False))
        r = self.approve()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("alcance aprobado de nuevo", r.stdout)
        self.assertEqual(self.data()["status"], "ready")
        self.assertEqual([w for w in self.warnings() if "huella" in w], [])
        r = self.approve()
        self.assertEqual(r.returncode, 1)
        self.assertIn("ya está en 'ready'", r.stderr)

    def test_work_in_progress_is_not_sent_back_to_ready(self):
        self.p.write_task(dict(approved_task("in_progress"), risk="medium"))
        r = self.approve()
        self.assertEqual(r.returncode, 1)
        self.assertIn("está en 'in_progress'", r.stderr)

    def test_accepting_a_risk_does_not_approve_the_scope(self):
        self.p.write_task(approved_task("blocked"))
        self.assertEqual(self.approve("--riesgo", "Sin modo offline").returncode, 0)
        self.assertNotIn("scope_sha256", self.data()["approvals"][-1])
        self.assertIsNone(self.try_write(REL, dict(self.data(), status="in_progress")))


if __name__ == "__main__":
    unittest.main()
