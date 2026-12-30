"""Huella del alcance: lo que se ejecuta es lo que se aprobó, sea cual sea el camino (AUD-002)."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from apslib import gate, gitutil, rules, scope  # noqa: E402
from apslib.policy import decide_bash, decide_file_edit  # noqa: E402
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
        config = json.loads(self.p.path("ai-project.json").read_text(encoding="utf-8"))
        config["approval"]["approvers"] = ["ana"]
        self.p.write_json("ai-project.json", config)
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
                    approvals=[], schema_version=3, user_story=None, **{"$schema": "../otra/ruta.json"})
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

    def test_no_way_back_to_work_from_definition(self):
        # La huella no ve qué dicen los tests: si el alcance queda igual, solo el camino de estados puede cerrar esto.
        self.p.write_task(approved_task())
        self.assertIsNone(self.try_write(REL, dict(self.data(), status="needs_definition")))
        self.assertIsNone(self.try_write(TEST, "class CalendarTest\n"))
        for status in ("blocked", "in_progress", "automated_validation", "human_review"):
            with self.subTest(status):
                self.assertDeny(self.try_write(REL, dict(self.data(), status=status, notes="x")), "aps.py approve TASK-001")
        self.assertIsNone(self.try_write(REL, dict(self.data(), status="backlog")))
        self.assertDeny(self.try_write(REL, dict(self.data(), status="blocked", notes="x")), "aps.py approve TASK-001")

    def test_task_never_approved_moves_freely(self):
        self.p.write_task(task(status="needs_definition"))
        self.assertIsNone(self.try_write(REL, dict(self.data(), status="blocked", notes="Falta una decisión")))

    def test_nobody_works_on_a_task_that_was_never_approved(self):
        for old in ("backlog", "needs_definition", "blocked"):
            with self.subTest(old):
                self.p.write_task(task(status=old, notes="x"))
                self.assertDeny(self.try_write(REL, dict(self.data(), status="in_progress")), "nadie ha aprobado", "aps.py approve TASK-001")

    def test_unknown_status_does_not_unlock_the_tests(self):
        self.p.write_task(approved_task())
        for status in (None, "in_progress ", "listo", ["ready"], ""):
            with self.subTest(status):
                self.assertDeny(self.try_write(REL, dict(self.data(), status=status)), "estado")

    def test_same_number_written_in_another_way(self):
        self.p.write_task(approved_task())
        data = self.data()
        data["execution"]["max_files_changed"] = 1
        self.p.write_task(data)
        for value in (1.0, True):
            data["execution"]["max_files_changed"] = value
            self.assertDeny(self.try_write(REL, data), "execution")

    def test_repeated_keys_are_not_written(self):
        self.p.write_task(task())
        text = json.dumps(task(), ensure_ascii=False).replace('"risk": "low"', '"risk": "critical", "risk": "low"')
        self.assertDeny(self.try_write(REL, text), "claves repetidas ['risk']")

    def test_shell_cannot_write_locked_tests(self):
        for status, locked in (("backlog", False), ("ready", True), ("in_progress", True), ("blocked", True), ("done", False)):
            self.p.write_task(approved_task(status))
            for cmd in (f"sed -i 's/3/4/' {TEST}", f"cp /tmp/x {TEST}", f"echo > {TEST}", "tee src/calendar/test/conftest.py"):
                with self.subTest(status=status, cmd=cmd):
                    decision = decide_bash(Project.load(self.p.dir), cmd, env={})
                    self.assertDeny(decision, "locked_paths") if locked else self.assertIsNone(decision)
            self.assertIsNone(decide_bash(Project.load(self.p.dir), f"cat {TEST}", env={}))

    def test_scope_and_status_in_the_same_edit(self):
        self.p.write_task(approved_task("blocked"))
        self.assertDeny(self.try_write(REL, dict(self.data(), status="in_progress", risk="low", title="Otro")), "aps.py approve TASK-001")

    def test_blocked_task_with_the_same_scope_resumes(self):
        self.p.write_task(approved_task("blocked"))
        self.assertIsNone(self.try_write(REL, dict(self.data(), status="in_progress", notes="Decidido: formato ISO.")))

    def test_locked_paths_do_not_change_while_blocked(self):
        # Vaciarlos, cambiar el test y volver a ponerlos dejaría la misma huella.
        self.p.write_task(approved_task("blocked"))
        data = self.data()
        data["execution"]["locked_paths"] = []
        self.assertDeny(self.try_write(REL, data), "execution.locked_paths", "needs_definition")
        self.assertIsNone(self.try_write(REL, dict(data, status="needs_definition")))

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

    def test_without_fingerprint_the_scope_is_refined_in_definition(self):
        self.p.write_task(approved_task("blocked", stamp=False))
        self.assertDeny(self.try_write(REL, dict(self.data(), risk="medium")), "risk", "needs_definition")
        self.assertIsNone(self.try_write(REL, dict(self.data(), risk="medium", status="needs_definition")))
        self.assertDeny(self.try_write(REL, dict(self.data(), status="blocked", notes="x")), "aps.py approve TASK-001")


class ValidateScopeTest(ScopeTestCase):
    def test_scope_changed_after_the_approval(self):
        again = "Deshaz el cambio o, si es correcto, pásala a blocked, haz commit y apruébala otra vez con `aps.py approve TASK-001`"
        fixes = {"ready": "Deshaz el cambio o, si es correcto, apruébala otra vez con `aps.py approve TASK-001`",
                 "in_progress": again, "automated_validation": again, "human_review": again,
                 "done": "Deshaz el cambio: si hace falta otro alcance, crea una tarea nueva"}
        for status, fix in fixes.items():
            with self.subTest(status):
                self.p.write_task(dict(approved_task(status), risk="medium"))
                self.assertEqual([e for e in self.errors() if "alcance" in e], [f"{REL}: el alcance no es el que se aprobó el 2026-12-01. {fix}"])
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

    def approve(self, *args, commit=True):
        if commit:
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

    def test_writes_the_fingerprint_of_the_tests(self):
        data = task()
        data["execution"]["locked_paths"] = ["src/calendar/test/**"]
        self.p.write_task(data)
        self.assertEqual(self.approve().returncode, 0)
        entry = self.data()["approvals"][-1]
        self.assertEqual(entry["tests_sha256"], scope.tests_sha256(data, gitutil.tree(self.p.dir, "HEAD")))
        self.assertEqual(self.errors(), [])
        self.assertEqual({f.category for f in gate.collect(Project.load(self.p.dir), "main") if f.path == REL}, {"status", "approval"})

    def test_says_that_the_tests_are_not_the_ones_approved_before(self):
        data = task()
        data["execution"]["locked_paths"] = ["src/calendar/test/**"]
        self.p.write_task(data)
        self.assertNotIn("los tests bloqueados", self.approve().stdout)
        self.p.write_task(dict(self.data(), status="needs_definition"))
        self.p.write(TEST, "class CalendarTest\n")
        self.assertIn("AVISO: TASK-001: los tests bloqueados no son los de la aprobación anterior", self.approve().stdout)
        self.p.write_task(dict(self.data(), status="needs_definition", priority="high"))
        self.assertNotIn("los tests bloqueados", self.approve().stdout)

    def test_two_files_with_the_same_id(self):
        self.p.write_task(task())
        self.p.write_task(task(risk="critical"), folder="specs/001-calendario/tasks")
        r = self.approve()
        self.assertEqual(r.returncode, 1)
        self.assertIn("TASK-001 está en docs/06-delivery/tasks/TASK-001.json y en specs/001-calendario/tasks/TASK-001.json", r.stderr)
        self.assertEqual(self.data()["status"], "backlog")

    def test_repeated_keys_are_not_signed(self):
        # Al reescribir el JSON desaparecería la clave que la persona pudo leer.
        text = json.dumps(task(), ensure_ascii=False, indent=2).replace('"risk": "low"', '"risk": "low",\n  "risk": "critical"')
        self.p.write(REL, text)
        r = self.approve()
        self.assertEqual(r.returncode, 1)
        self.assertIn("claves repetidas ['risk']", r.stderr)
        self.assertEqual(self.p.path(REL).read_text(encoding="utf-8"), text)

    def test_each_status_needs_its_own_commit(self):
        # Un commit human_review → ready es una transición inválida, y con más commits no se arregla.
        self.p.write_task(approved_task("human_review"))
        self.p.commit_all("en revisión")
        self.p.write_task(dict(approved_task("blocked", risk="medium"), notes="Se amplía"))
        r = self.approve(commit=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn("En el último commit, TASK-001 está en 'human_review'. Haz commit del paso a 'blocked' y repite", r.stderr)
        self.assertEqual(self.data()["status"], "blocked")
        self.assertEqual(self.approve("--riesgo", "Se revisa en la v2", commit=False).returncode, 0, "aceptar un riesgo no cambia el estado")
        self.assertEqual(self.data()["status"], "blocked")
        self.assertEqual(self.approve().returncode, 0)

    def test_shows_the_warnings_of_the_task(self):
        data = task()
        data["execution"]["locked_paths"] = ["src/nada/**"]
        self.p.write_task(data)
        r = self.approve()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("AVISO: " + REL, r.stdout)
        self.assertIn("no protege nada", r.stdout)

    def test_accepting_a_risk_does_not_approve_the_scope(self):
        self.p.write_task(approved_task("blocked"))
        self.assertEqual(self.approve("--riesgo", "Sin modo offline").returncode, 0)
        self.assertNotIn("scope_sha256", self.data()["approvals"][-1])
        self.assertIsNone(self.try_write(REL, dict(self.data(), status="in_progress")))


class GateScopeTest(ScopeTestCase):
    """Los mismos caminos, sin hooks: la puerta los ve en la PR."""

    git = True

    def start(self):
        self.p.git("add", "-A")
        self.p.git("commit", "-qm", "base", "--allow-empty")
        self.p.git("branch", "-f", "base")

    def step(self, data=None):
        if data:
            self.p.write_task(data)
        self.p.commit_all("paso")

    def found(self):
        return {(f.kind, f.category, f.path, f.detail) for f in gate.collect(Project.load(self.p.dir), "base")}

    def test_approved_task_that_leaves_definition_without_a_new_approval(self):
        # Una PR anterior la devolvió a needs_definition; esta cambia el test y sigue trabajando.
        self.p.write_task(approved_task("needs_definition"))
        self.start()
        self.p.write(TEST, "class CalendarTest\n")
        self.step(approved_task("blocked"))
        self.step(approved_task("in_progress"))
        self.assertEqual(self.found(), {("human_gate", "status", REL, "needs_definition → blocked en una tarea ya aprobada: desde ahí puede seguir sin otra aprobación")})

    def test_tests_emptied_by_a_previous_pr_while_it_was_being_defined(self):
        # En needs_definition los tests no están bloqueados. Al volver al trabajo, hay que decir que ya no son los aprobados.
        data = self.approve("needs_definition")
        self.p.write(TEST, "class CalendarTest\n")
        self.p.write_task(data)
        self.start()
        self.step(dict(data, status="blocked"))
        self.assertEqual({f[1] for f in self.found()}, {"status", "locked_tests"})

    def test_task_never_approved_can_be_blocked(self):
        self.p.write_task(task(status="needs_definition"))
        self.start()
        self.step(task(status="blocked", notes="Falta una decisión"))
        self.assertEqual(self.found(), set())

    def approve(self, status="ready", **changes):
        """Como `aps approve` y, después, el trabajo del agente: la huella de los tests es la del último commit."""
        data = approved_task(status, **changes)
        data["approvals"][-1]["tests_sha256"] = scope.tests_sha256(data, gitutil.tree(self.p.dir, "HEAD"))
        return data

    CHANGED = ("human_gate", "locked_tests", REL, "los tests de locked_paths no son los que había al aprobar TASK-001")

    def test_locked_test_changed_after_the_approval_in_the_same_pr(self):
        # Guía 3, paso 10: la tarea se aprueba en su propia rama, así que en la base aún no bloquea nada.
        self.p.write_task(dict(approved_task("backlog"), approvals=[]))
        self.start()
        self.p.write(TEST, "class CalendarTest { @Test fun a() { assertEquals(4, total()) } }\n")
        self.step()
        data = self.approve()
        self.step(data)
        self.step(dict(data, status="in_progress"))
        self.assertEqual({f[1] for f in self.found()}, {"status", "approval"}, "antes de aprobar, cambiar los tests es lo esperado")
        self.p.write(TEST, "class CalendarTest\n")
        self.step()
        self.assertIn(self.CHANGED, self.found())

    def test_the_order_of_the_commits_does_not_hide_it(self):
        self.p.write_task(dict(approved_task("backlog"), approvals=[]))
        self.start()
        data = self.approve()
        self.p.write(TEST, "class CalendarTest\n")
        self.step(data)  # como tras `git commit --amend`: aprobación y test cambiado en el mismo commit
        self.step(dict(data, status="in_progress"))
        self.assertIn(self.CHANGED, self.found())

    def test_new_file_among_the_tests_of_a_task_approved_here(self):
        self.p.write_task(dict(approved_task("backlog"), approvals=[]))
        self.start()
        data = self.approve()
        self.step(data)
        self.p.write("src/calendar/test/conftest.py", "x = 1\n")
        self.p.write("src/calendar/Calendar.kt", "class Calendar\n")
        self.step(dict(data, status="in_progress"))
        self.assertIn(self.CHANGED, self.found())

    def test_approving_again_starts_from_zero(self):
        first = self.approve()
        self.p.write_task(first)
        self.start()
        self.step(dict(first, status="needs_definition"))
        self.p.write(TEST, "class CalendarTest { @Test fun b() {} }\n")
        self.step()
        self.assertNotIn(self.CHANGED, self.found(), "se está refinando")
        second = self.approve()
        self.step(dict(second, approvals=first["approvals"] + second["approvals"]))
        self.assertEqual({f[3] for f in self.found() if f[1] == "locked_tests"}, {"cambia un test bloqueado por TASK-001 (locked_paths)"},
                         "cambió respecto a la base, pero no después de aprobarse otra vez")

    def test_going_back_to_the_tests_of_the_base_is_a_change_too(self):
        # La persona aprobó unos tests más exigentes. Deshacerlos los deja como en main, pero no como se aprobaron.
        self.p.write_task(dict(approved_task("backlog"), approvals=[]))
        self.start()
        original = self.p.path(TEST).read_text(encoding="utf-8")
        self.p.write(TEST, "class CalendarTest { @Test fun a() { assertEquals(3, total()); assertTrue(orden()) } }\n")
        self.step()
        data = self.approve()
        self.step(data)
        self.p.write(TEST, original)
        self.step(dict(data, status="in_progress"))
        self.assertIn(self.CHANGED, self.found())

    def test_finished_task_does_not_follow_its_tests(self):
        data = self.approve("done")
        self.p.write_task(data)
        self.p.write(TEST, "class CalendarTest { @Test fun b() {} }\n")
        self.start()
        self.step(dict(data, notes="Enlace a la versión"))
        self.assertEqual(self.found(), set())
        # Si el test y la tarea cambian en la misma PR, avisa el candado del test, no la huella de la tarea.
        self.p.write(TEST, "class CalendarTest { @Test fun c() {} }\n")
        self.step(dict(data, notes="Otro enlace"))
        self.assertEqual({f[1:3] for f in self.found()}, {("locked_tests", TEST)})


if __name__ == "__main__":
    unittest.main()
