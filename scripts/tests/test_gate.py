"""Puerta de aprobación de CI: detecta lo que un agente no puede hacer solo, aunque salte los hooks."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import aps  # noqa: E402
from apslib import gate, gitutil  # noqa: E402
from apslib.project import Project  # noqa: E402
from helpers import REPO, TempProject, task  # noqa: E402


class GateTest(unittest.TestCase):
    def setUp(self):
        self.p = TempProject(git=True)
        self.p.write_task(task())
        self.p.write("app/src/test/FooTest.kt", "class FooTest { @Test fun a() {} }\n")
        self.p.write("docs/02-product/prd.md", "---\nstatus: in_review\n---\n# PRD\n")
        self.p.commit_all("estado inicial")
        self.p.git("branch", "base")
        self.p.git("switch", "-q", "-c", "feature")

    def tearDown(self):
        self.p.cleanup()

    def findings(self):
        return gate.collect(Project.load(self.p.dir), "base")

    def kinds(self):
        return {(f.kind, f.category) for f in self.findings()}

    def test_clean_change(self):
        self.p.write("src/app.kt", "fun main() {}\n")
        self.p.commit_all()
        self.assertEqual(self.findings(), [])

    def test_ready_transition_is_gated(self):
        self.p.write_task(task(status="ready", approvals=[{"gate": "ready", "by": "x", "at": "2026-12-16"}]))
        self.p.commit_all()
        self.assertIn(("human_gate", "status"), self.kinds())
        self.assertIn(("human_gate", "approval"), self.kinds())

    def test_invalid_transition(self):
        self.p.write_task(task(status="done"))
        self.p.commit_all()
        self.assertIn(("invalid", "status"), self.kinds())

    def test_protected_path_change_gated(self):
        cfg = json.loads(self.p.path("ai-project.json").read_text())
        cfg["protected_paths"] = ["nada"]
        self.p.write_json("ai-project.json", cfg)
        self.p.commit_all()
        self.assertTrue(any(f.category == "protected" and f.path == "ai-project.json" for f in self.findings()))

    def test_deleted_and_skipped_tests_gated(self):
        self.p.git("rm", "-q", "app/src/test/FooTest.kt")
        self.p.write("lib/src/test/BarTest.kt", "class BarTest { @Ignore @Test fun b() {} }\n")
        self.p.commit_all()
        details = [f.detail for f in self.findings() if f.category == "tests"]
        self.assertTrue(any("eliminado" in d for d in details))
        self.assertTrue(any("@Ignore" in d for d in details))

    def test_doc_approval_gated(self):
        self.p.write("docs/02-product/prd.md", "---\nstatus: approved\napproved_by: teo\napproved_at: 2026-12-16\n---\n# PRD\n")
        self.p.commit_all()
        self.assertIn(("human_gate", "doc_approval"), self.kinds())

    def test_secret_file_committed(self):
        self.p.write(".env", "TOKEN=x\n")
        self.p.git("add", "-f", ".env")
        self.p.git("commit", "-qm", "oops")
        self.assertIn(("invalid", "secret"), self.kinds())


class NonAsciiPathsTest(unittest.TestCase):
    """git entrecomilla las rutas con tildes o ñ salvo con -z: la puerta tiene que clasificarlas igual (AUD-001)."""

    def setUp(self):
        self.p = TempProject(git=True)
        self.p.git("config", "core.quotepath", "true")  # valor por defecto de git, aunque quien ejecute lo haya cambiado
        self.p.write(".claude/skills/diseño/SKILL.md", "# Diseño\n" + "línea\n" * 20)
        self.p.write("app/src/test/AñadirTest.kt", "class AñadirTest { @Test fun a() {} }\n" * 5)
        self.p.commit_all("estado inicial")
        self.p.git("branch", "base")
        self.p.git("switch", "-q", "-c", "feature")

    def tearDown(self):
        self.p.cleanup()

    def found(self):
        self.p.git("add", "-A", "-f")
        self.p.git("commit", "-qm", "cambio")
        return {(f.kind, f.category, f.path) for f in gate.collect(Project.load(self.p.dir), "base")}

    def test_protected_paths(self):
        paths = [".github/workflows/acción.yml", ".claude/skills/revisión/SKILL.md", "scripts/apslib/año.py"]
        for rel in paths:
            self.p.write(rel, "x\n")
        found = self.found()
        for rel in paths:
            self.assertIn(("human_gate", "protected", rel), found)

    def test_approved_doc(self):
        self.p.write("docs/02-product/visión.md", "---\nstatus: approved\napproved_by: x\napproved_at: 2026-12-28\n---\n# Visión\n")
        self.assertIn(("human_gate", "doc_approval", "docs/02-product/visión.md"), self.found())

    def test_secret_design_and_skipped_test(self):
        self.p.write("configuración/.env", "TOKEN=x\n")
        self.p.write("docs/03-design/diseño.pen", "{}\n")
        self.p.write("app/src/test/AñoTest.kt", "class AñoTest { @Ignore @Test fun a() {} }\n")
        found = self.found()
        self.assertIn(("invalid", "secret", "configuración/.env"), found)
        self.assertIn(("human_gate", "design", "docs/03-design/diseño.pen"), found)
        self.assertIn(("human_gate", "tests", "app/src/test/AñoTest.kt"), found)

    def test_deleted_test(self):
        self.p.git("rm", "-q", "app/src/test/AñadirTest.kt")
        self.assertIn(("human_gate", "tests", "app/src/test/AñadirTest.kt"), self.found())

    def test_rename_out_of_a_protected_path(self):
        self.p.path("notas").mkdir()
        self.p.git("mv", ".claude/skills/diseño/SKILL.md", "notas/diseño.md")
        self.assertIn(("human_gate", "protected", "notas/diseño.md"), self.found())

    def test_spaces_tabs_and_quotes(self):
        paths = [".github/workflows/con espacio.yml", ".github/workflows/con\ttabulador.yml", '.github/workflows/con"comillas.yml']
        for rel in paths:
            self.p.write(rel, "x\n")
        found = self.found()
        for rel in paths:
            self.assertIn(("human_gate", "protected", rel), found)

    def test_line_breaks(self):
        rel = ".github/workflows/con\n::error::salto.yml"
        self.p.write(rel, "x\n")
        self.assertIn(("human_gate", "protected", rel), self.found())

    def test_report_cannot_forge_log_lines(self):
        # GitHub Actions ejecuta como orden las líneas del log que empiezan por «::» y también «##[…]», en cualquier punto.
        finding = gate.Finding("human_gate", "protected", "a\n::error::falso", "detalle\r\n::add-mask::x \udcf1 ñ")
        self.assertEqual(str(finding), "[protected] a\\n::error::falso: detalle\\r\\n::add-mask::x \\udcf1 ñ")
        data = json.loads(gate.to_json([finding]))[0]
        self.assertEqual((data["path"], data["detail"]), ("a\\n::error::falso", "detalle\\r\\n::add-mask::x \\udcf1 ñ"))

        self.assertNotIn("##[", str(gate.Finding("human_gate", "protected", "a##[add-mask]b", "")))

    def test_files_that_are_not_utf8_do_not_break_the_gate(self):
        fixture = self.p.path("app/src/test/datos.txt")
        fixture.write_bytes("año\n".encode("latin-1"))
        self.p.git("add", "-A")
        blob = self.p.git("hash-object", "-w", str(fixture)).strip()
        # Por el índice: macOS no deja crear en disco un nombre que no sea UTF-8.
        self.p.git("update-index", "--add", "--cacheinfo", f"100644,{blob},scripts/a\udcf1o.py")
        self.p.git("commit", "-qm", "ficheros en Latin-1")
        self.p.git("branch", "-f", "base")
        fixture.write_bytes("año\n@Ignore más\n".encode("latin-1"))
        self.p.git("add", str(fixture))
        self.p.git("update-index", "--force-remove", "scripts/a\udcf1o.py")
        self.p.git("commit", "-qm", "cambia el fixture y borra el script")
        findings = gate.collect(Project.load(self.p.dir), "base")
        self.assertEqual({(f.category, f.path) for f in findings}, {("tests", "app/src/test/datos.txt"), ("protected", "scripts/a\udcf1o.py")})
        gate.to_json(findings).encode("utf-8")  # el informe se tiene que poder escribir

    def test_unprotected_path_still_clean(self):
        self.p.write("src/año.kt", "val año = 2026\n")
        self.assertEqual(self.found(), set())


class ApprovedContentTest(unittest.TestCase):
    """Lo que una persona ya aprobó no cambia sin volver a pasar por ella, aunque se rodeen los hooks (AUD-003)."""

    TEST = "app/src/test/CalendarTest.kt"
    PRD = "docs/02-product/prd.md"
    HEADER = "---\nstatus: approved\napproved_by: ana\napproved_at: 2026-12-01\n---\n"
    BODY = "# PRD\n\nNO incluye pagos.\n" + "Detalle del producto.\n" * 20
    LOCKED = ("ready", "in_progress", "automated_validation", "human_review", "done")

    def setUp(self):
        self.p = TempProject(git=True)
        self.addCleanup(self.p.cleanup)
        self.p.write(self.TEST, "class CalendarTest { @Test fun a() { assertEquals(3, total()) } }\n" * 5)
        self.p.write(self.PRD, self.HEADER + self.BODY)
        self.write_task()
        self.start()

    def write_task(self, status="in_progress", locked=("app/src/test/Calendar*.kt",), tid="TASK-001", **changes):
        data = task(id=tid, status=status, approvals=[{"gate": "ready", "by": "ana", "at": "2026-12-01"}])
        data["execution"]["locked_paths"] = list(locked)
        data["execution"].update(changes.pop("execution", {}))
        data.update(changes)
        self.p.write_task(data)

    def start(self):
        """Lo que hay ahora pasa a ser la base; los cambios siguientes son la PR."""
        self.p.git("add", "-A")
        self.p.git("commit", "-qm", "base", "--allow-empty")
        self.p.git("switch", "-q", "-C", "base")
        self.p.git("switch", "-q", "-C", "feature")

    def findings(self):
        self.p.commit_all("cambio")
        return gate.collect(Project.load(self.p.dir), "base")

    def assertOnly(self, category, path, fragment):
        """Un único hallazgo, para persona, de esa categoría y sobre esa ruta."""
        found = self.findings()
        self.assertEqual([(f.kind, f.category, f.path) for f in found], [("human_gate", category, path)], found)
        self.assertIn(fragment, found[0].detail)

    # -- 1. alcance de una tarea aprobada -----------------------------------
    def test_scope_of_an_approved_task(self):
        self.write_task(risk="critical", acceptance_criteria=[{"id": "AC-001", "given": "a", "when": "b", "then": "lo que sea"}],
                        execution={"allowed_scope": ["src/**"]})
        self.assertOnly("scope", "docs/06-delivery/tasks/TASK-001.json", "['acceptance_criteria', 'execution', 'risk']")

    def test_scope_in_every_locked_status(self):
        for status in self.LOCKED:
            with self.subTest(status):
                self.write_task(status)
                self.start()
                self.write_task(status, title="Otro título")
                self.assertOnly("scope", "docs/06-delivery/tasks/TASK-001.json", f"['title'] (estaba en '{status}')")

    def test_scope_change_hidden_behind_blocked(self):
        self.write_task("blocked")
        self.p.commit_all("blocked")
        self.write_task("blocked", test_plan=["Nada"])
        self.p.commit_all("cambia el plan de pruebas")
        self.write_task("in_progress", test_plan=["Nada"])
        self.assertOnly("scope", "docs/06-delivery/tasks/TASK-001.json", "test_plan")

    def test_scope_change_that_ends_in_blocked(self):
        self.write_task("blocked", risk="critical")
        self.assertOnly("scope", "docs/06-delivery/tasks/TASK-001.json", "['risk'] (estaba en 'in_progress')")

    def test_scope_change_after_a_pr_that_only_blocks_the_task(self):
        # La PR anterior dejó la tarea en blocked; de ahí vuelve a in_progress sin que nadie la apruebe otra vez.
        self.write_task("blocked")
        self.start()
        self.write_task("in_progress", risk="critical", locked=[])
        self.p.write(self.TEST, "\n")
        found = {(f.category, f.path) for f in self.findings()}
        self.assertEqual(found, {("scope", "docs/06-delivery/tasks/TASK-001.json"), ("locked_tests", self.TEST)})

    def test_blocked_task_that_was_never_approved(self):
        self.write_task("blocked", approvals=[])
        self.start()
        self.write_task("blocked", approvals=[], risk="critical")
        self.p.write(self.TEST, "\n")
        self.assertEqual(self.findings(), [])

    def test_scope_fields_added_or_removed(self):
        for name, before, after in (("se añade", {}, {"spec_id": "SPEC-001"}), ("se quita", {"spec_id": "SPEC-001"}, {})):
            with self.subTest(name):
                self.write_task(**before)
                self.start()
                self.write_task(**after)
                self.assertOnly("scope", "docs/06-delivery/tasks/TASK-001.json", "['spec_id']")

    def test_scope_of_a_moved_task(self):
        self.p.path("specs/001-calendario/tasks").mkdir(parents=True)
        self.p.git("mv", "docs/06-delivery/tasks/TASK-001.json", "specs/001-calendario/tasks/TASK-001.json")
        data = json.loads(self.p.path("specs/001-calendario/tasks/TASK-001.json").read_text(encoding="utf-8"))
        self.p.write_task(dict(data, risk="critical"), folder="specs/001-calendario/tasks")
        self.assertOnly("scope", "specs/001-calendario/tasks/TASK-001.json", "risk")

    def test_task_moved_out_of_the_task_folders_counts_as_deleted(self):
        self.p.path("notas").mkdir()
        self.p.git("mv", "docs/06-delivery/tasks/TASK-001.json", "notas/TASK-001.json")
        self.assertOnly("status", "docs/06-delivery/tasks/TASK-001.json", "tarea eliminada")

    def test_erasing_the_approvals(self):
        self.write_task("blocked", approvals=[])
        self.assertOnly("approval", "docs/06-delivery/tasks/TASK-001.json", "registro de aprobaciones")

    def test_fields_an_agent_may_update_are_not_scope(self):
        self.write_task(branch="task/TASK-001", pr="https://github.com/ana/app/pull/2", notes="Avance", owner="ana",
                        evidence=[{"type": "manual_check", "ref": "pasos", "summary": "ok", "ac_ids": ["AC-001"], "verdict": "PASS"}])
        self.assertEqual(self.findings(), [])

    def test_unapproved_task_can_be_refined(self):
        self.write_task("needs_definition")
        self.start()
        self.write_task("backlog", risk="high", title="Otro título")
        self.assertEqual(self.findings(), [])

    # -- 2. tests de locked_paths -------------------------------------------
    def test_weakened_locked_test(self):
        self.p.write(self.TEST, "class CalendarTest { @Test fun a() { } }\n" * 5)
        self.assertOnly("locked_tests", self.TEST, "TASK-001")

    def test_locked_test_in_every_locked_status(self):
        for n, status in enumerate(self.LOCKED):
            with self.subTest(status):
                self.write_task(status)
                self.start()
                self.p.write(self.TEST, f"// {n}\n")
                self.assertOnly("locked_tests", self.TEST, "TASK-001")

    def test_locked_folder_with_a_trailing_slash(self):
        self.write_task(locked=["app/src/test/"])
        self.start()
        self.p.write(self.TEST, "\n")
        self.assertOnly("locked_tests", self.TEST, "TASK-001")

    def test_malformed_task_in_the_base_does_not_break_the_gate(self):
        # `aps validate` ya la da por errónea. Si además tumbara la puerta, bloquearía la PR que la arregla.
        good = json.loads(self.p.path("docs/06-delivery/tasks/TASK-001.json").read_text(encoding="utf-8"))
        broken = [dict(good, execution=["x"]), dict(good, status=["ready"]), dict(good, status="blocked", approvals=7),
                  dict(good, id=7, execution={"locked_paths": [1, self.TEST]}), dict(good, execution={"locked_paths": "**"})]
        for n, data in enumerate(broken, start=2):
            self.p.write_json(f"docs/06-delivery/tasks/TASK-00{n}.json", data)
        self.start()
        self.p.write(self.TEST, "\n")
        self.assertOnly("locked_tests", self.TEST, "bloqueado por 7, TASK-001 ")

    def test_deleted_locked_test(self):
        self.p.git("rm", "-q", self.TEST)
        found = {(f.category, f.path) for f in self.findings()}
        self.assertEqual(found, {("tests", self.TEST), ("locked_tests", self.TEST)})

    def test_renamed_locked_test(self):
        self.p.git("mv", self.TEST, "app/src/test/OldTest.kt")
        self.assertOnly("locked_tests", self.TEST, "TASK-001")

    def test_locked_paths_are_read_from_the_base(self):
        self.write_task(locked=[])
        self.p.write(self.TEST, "class CalendarTest { @Test fun a() { } }\n" * 5)
        found = {(f.category, f.path) for f in self.findings()}
        self.assertEqual(found, {("scope", "docs/06-delivery/tasks/TASK-001.json"), ("locked_tests", self.TEST)})

    def test_locks_of_several_tasks_are_read_together(self):
        # Se leen con un solo proceso de git: tamaños distintos, tildes y una tarea sin aprobar en medio.
        self.write_task("backlog", tid="TASK-002", notes="ñ" * 300)
        self.write_task("ready", tid="TASK-003", locked=["app/src/test/Añ*.kt", "e2e/**"])
        self.write_task("done", tid="TASK-004", locked=[self.TEST])
        self.p.write("e2e/añadir.spec.ts", "test('añade')\n")
        self.start()
        self.p.write("e2e/añadir.spec.ts", "\n")
        self.p.write(self.TEST, "\n")
        found = {(f.path, f.detail) for f in self.findings() if f.category == "locked_tests"}
        self.assertEqual(found, {("e2e/añadir.spec.ts", "cambia un test bloqueado por TASK-003 (locked_paths)"),
                                 (self.TEST, "cambia un test bloqueado por TASK-001, TASK-004 (locked_paths)")})

    def test_new_file_among_locked_tests(self):
        # Un fichero nuevo junto a los tests bloqueados puede cambiar lo que prueban (conftest.py, fixtures…).
        self.p.write("app/src/test/CalendarFixtures.kt", "fun total() = 3\n")
        self.assertOnly("locked_tests", "app/src/test/CalendarFixtures.kt", "TASK-001")

    def test_finished_task_does_not_block_new_tests(self):
        self.write_task("done")
        self.start()
        self.p.write("app/src/test/CalendarFilterTest.kt", "class CalendarFilterTest { @Test fun b() {} }\n")
        self.assertEqual(self.findings(), [])
        self.p.write(self.TEST, "class CalendarTest { @Test fun a() { } }\n" * 5)
        self.assertOnly("locked_tests", self.TEST, "TASK-001")

    def test_task_that_writes_the_acceptance_tests(self):
        # La tarea que los citará en locked_paths sigue en backlog: escribirlos es lo esperado.
        self.p.git("rm", "-q", self.TEST)
        self.write_task("ready", locked=[], type="test")
        self.write_task("backlog", tid="TASK-002")
        self.start()
        self.p.write(self.TEST, "class CalendarTest { @Test fun a() { fail() } }\n")
        self.write_task("in_progress", locked=[], type="test")
        self.assertEqual(self.findings(), [])

    # -- 3. documentos aprobados --------------------------------------------
    def test_body_of_an_approved_document(self):
        self.p.write(self.PRD, self.HEADER + self.BODY.replace("NO incluye", "Incluye"))
        self.assertOnly("doc_approval", self.PRD, "cambia el contenido de un documento aprobado")

    def test_deleted_approved_document(self):
        self.p.git("rm", "-q", self.PRD)
        self.assertOnly("doc_approval", self.PRD, "eliminado")

    def test_approved_document_moved_out_of_docs(self):
        self.p.path("notas").mkdir()
        self.p.git("mv", self.PRD, "notas/prd.md")
        self.assertOnly("doc_approval", self.PRD, "eliminado")

    def test_approved_document_renamed_and_changed(self):
        self.p.git("mv", self.PRD, "docs/02-product/producto.md")
        self.p.write("docs/02-product/producto.md", self.HEADER + self.BODY.replace("NO incluye", "Incluye"))
        self.assertOnly("doc_approval", "docs/02-product/producto.md", "cambia el contenido de un documento aprobado")

    def test_approved_document_moved_without_changes(self):
        # En docs/_archivo dejaría de existir para `aps`, que ignora esas carpetas, y otro podría ocupar su sitio.
        for target in ("docs/_archivo/prd.md", "docs/02-product/producto.md"):
            with self.subTest(target):
                self.p.path(target).parent.mkdir(exist_ok=True)
                self.p.git("mv", self.PRD, target)
                self.assertOnly("doc_approval", target, f"movido desde {self.PRD}")
                self.p.git("mv", target, self.PRD)

    def test_document_that_becomes_governed_already_approved(self):
        self.p.write("notas/plan.md", self.HEADER + self.BODY)
        self.start()
        self.p.git("mv", "notas/plan.md", "docs/02-product/plan.md")
        found = {(f.category, f.path, f.detail) for f in self.findings()}
        self.assertIn(("doc_approval", "docs/02-product/plan.md", "documento marcado como aprobado"), found)

    def test_carriage_returns_do_not_hide_the_header(self):
        # El resto del sistema lee «\r» como salto de línea: la puerta tiene que ver la misma cabecera.
        new = self.p.path("docs/02-product/nuevo.md")
        new.write_bytes((self.HEADER + self.BODY).replace("\n", "\r").encode())
        fake_end = self.HEADER[:-len("\n---\n")] + "\r---\r\rstatus: in_review\n---\n"
        self.p.path(self.PRD).write_bytes((fake_end + self.BODY).encode())
        found = {f.path for f in self.findings() if f.category == "doc_approval"}
        self.assertEqual(found, {"docs/02-product/nuevo.md", self.PRD})

    def test_approved_document_marked_as_superseded(self):
        self.p.write(self.PRD, self.HEADER.replace("approved\n", "superseded\n", 1) + self.BODY)
        self.assertOnly("doc_approval", self.PRD, "pasa a 'superseded'")

    def test_change_and_new_approval_in_the_same_pr(self):
        # Flujo de la guía 4.6. Pedir la etiqueta es correcto; acusar de saltarse in_review, no.
        self.p.write(self.PRD, "---\nstatus: in_review\n---\n" + self.BODY)
        self.p.commit_all("in_review")
        self.p.write(self.PRD, self.HEADER + self.BODY.replace("NO incluye", "Incluye"))
        self.assertOnly("doc_approval", self.PRD, "comprueba que apruebas lo que dice ahora")

    def test_approved_document_that_loses_its_header(self):
        # `aps validate` no mira los documentos sin cabecera: sin este hallazgo, nadie avisaría.
        self.p.write(self.PRD, self.BODY.replace("NO incluye", "Incluye"))
        self.assertOnly("doc_approval", self.PRD, "pierde su estado")

    def test_back_to_review_is_allowed(self):
        self.p.write(self.PRD, "---\nstatus: in_review\napproved_by:\napproved_at:\n---\n" + self.BODY.replace("NO incluye", "Incluye"))
        self.assertEqual(self.findings(), [])

    def test_unapproved_document_can_change_or_disappear(self):
        self.p.write("docs/02-product/ideas.md", "---\nstatus: draft\n---\n# Ideas\n")
        self.p.write("docs/02-product/notas.md", "# Notas\n")
        self.start()
        self.p.write("docs/02-product/ideas.md", "---\nstatus: draft\n---\n# Otras ideas\n")
        self.p.git("rm", "-q", "docs/02-product/notas.md")
        self.assertEqual(self.findings(), [])

    # -- 4. tests que dejan de serlo ----------------------------------------
    def test_test_moved_out_of_the_test_folders(self):
        self.p.write("app/src/test/Otros.kt", "class Otros { @Test fun a() {} }\n" * 5)
        self.start()
        self.p.path("notas").mkdir()
        self.p.git("mv", "app/src/test/Otros.kt", "notas/Otros.kt")
        self.assertOnly("tests", "app/src/test/Otros.kt", "deja de estar en una ruta de test")

    def test_test_moved_between_test_folders(self):
        self.p.write("app/src/test/Otros.kt", "class Otros { @Test fun a() {} }\n" * 5)
        self.start()
        self.p.path("lib/src/test").mkdir(parents=True)
        self.p.git("mv", "app/src/test/Otros.kt", "lib/src/test/Otros.kt")
        self.assertEqual(self.findings(), [])


class ProductApprovalTest(unittest.TestCase):
    """Requisitos y épicas aprobados sin pasar por el hook: la puerta los ve igual (AUD-004)."""

    REQS = "docs/02-product/functional-requirements.md"
    EPICS = "docs/06-delivery/epics.json"
    HEAD = "| ID | Requisito | Prioridad | Estado |\n|---|---|---|---|\n"
    ROWS = {"FR-101": ("mostrar", "Aprobado"), "FR-102": ("filtrar", "Propuesto"), "FR-103": ("avisar", "Aprobado")}

    def setUp(self):
        self.p = TempProject(git=True)
        self.addCleanup(self.p.cleanup)
        self.write_reqs()
        self.write_epics(("EP-001", "proposed"), ("EP-002", "approved"))
        self.p.commit_all("base")
        self.p.git("branch", "base")
        self.p.git("switch", "-q", "-c", "feature")

    def table(self, rows):
        return self.HEAD + "".join(f"| {rid} | La app deberá {text} | Must | {status} |\n" for rid, (text, status) in rows.items())

    def write_reqs(self, rel=REQS, base=ROWS, **changes):
        rows = {rid: changes.get(rid.replace("-", "_"), row) for rid, row in base.items()}
        self.p.write(rel, "# Requisitos\n\n" + self.table({k: v for k, v in rows.items() if v}))

    def write_epics(self, *epics):
        self.p.write_json(self.EPICS, {"project_id": "TEST", "epics": [{"id": i, "title": "Calendario", "status": s} for i, s in epics]})

    def found(self):
        self.p.commit_all("cambio")
        return {(f.kind, f.category, f.path, f.detail) for f in gate.collect(Project.load(self.p.dir), "base")}

    def test_requirement_approved(self):
        self.write_reqs(FR_102=("filtrar", "Aprobado"))
        self.assertEqual(self.found(), {("human_gate", "requirement", self.REQS, "requisitos que pasan a aprobados: FR-102")})

    def test_requirements_born_approved_in_a_spec(self):
        rel = "specs/001-calendario/spec.md"
        self.write_reqs(rel, {"FR-201": ("cobrar", "Aprobado"), "FR-202": ("listar", "Propuesto"), "BR-001": ("limitar", "Aprobada")})
        self.assertEqual(self.found(), {("human_gate", "requirement", rel, "requisitos que pasan a aprobados: BR-001, FR-201")})

    def test_requirement_without_status_column(self):
        self.p.write(self.REQS, self.p.path(self.REQS).read_text(encoding="utf-8").replace("| Estado |", "| Nota |"))
        self.assertEqual(self.found(), {("human_gate", "requirement", self.REQS, "requisitos sin columna Estado, que contarían como aprobados: FR-101, FR-102, FR-103")})

    def test_approved_requirement_changed_and_removed(self):
        self.write_reqs(FR_101=("cobrar", "Aprobado"), FR_103=None)
        self.assertEqual(self.found(), {
            ("human_gate", "requirement", self.REQS, "cambian requisitos ya aprobados: FR-101"),
            ("human_gate", "requirement", self.REQS, "requisitos aprobados que se quitan o se retiran: FR-103")})

    def test_requirements_file_deleted_or_moved_away(self):
        self.p.git("mv", self.REQS, "notas.md")
        self.assertEqual({f[1:3] for f in self.found()}, {("requirement", self.REQS)})

    def test_file_that_becomes_a_source_with_approved_rows(self):
        self.write_reqs("notas.md", {"FR-301": ("cobrar", "Aprobado"), "FR-302": ("listar", "Propuesto")})
        self.p.commit_all("fuera de las fuentes no cuenta")
        self.p.git("branch", "-f", "base")
        self.p.git("mv", "notas.md", "docs/02-product/pagos.md")
        self.assertEqual({f[1:] for f in self.found()}, {("requirement", "docs/02-product/pagos.md", "requisitos que pasan a aprobados: FR-301")})

    def test_a_second_row_with_the_same_id(self):
        # El registro se queda con la primera fila: duplicar el ID más arriba cambiaría el requisito aprobado.
        text = self.p.path(self.REQS).read_text(encoding="utf-8")
        self.p.write(self.REQS, text.replace(self.HEAD, self.HEAD + "| FR-101 | La app deberá cobrar | Must | Aprobado |\n"))
        self.assertEqual({f[3] for f in self.found()}, {"cambian requisitos ya aprobados: FR-101"})

    def test_proposed_requirements_change_freely(self):
        self.write_reqs(FR_101=("cobrar", "Propuesto"), FR_102=("filtrar por nivel", "Propuesto"))
        self.write_reqs("specs/001-calendario/spec.md", {"FR-201": ("listar", "Propuesto")})
        self.assertEqual(self.found(), set())

    def test_backslash_in_the_name(self):
        rel = "docs/02-product/z\\pagos.md"
        self.write_reqs(rel, {"FR-301": ("cobrar", "Aprobado")})
        self.assertIn("FR-301", Project.load(self.p.dir).requirements()[0])
        self.assertEqual({f[1:] for f in self.found() if f[1] != "name"}, {("requirement", rel, "requisitos que pasan a aprobados: FR-301")})

    def test_requirement_examples_do_not_count(self):
        self.p.write("specs/001-calendario/spec.md", "```\n" + self.table({"FR-201": ("cobrar", "Aprobado")}) + "```\n" + self.table({"FR-202": ("[...]", "Aprobado")}))
        self.p.write("docs/01-discovery/ideas.md", self.table({"FR-203": ("cobrar", "Aprobado")}))
        self.assertEqual(self.found(), set())

    def test_epic_approved_or_born_approved(self):
        self.write_epics(("EP-001", "in_progress"), ("EP-002", "approved"), ("EP-003", "approved"), ("EP-004", "proposed"))
        self.assertEqual(self.found(), {("human_gate", "epic", self.EPICS, "épicas que pasan a aprobadas: EP-001, EP-003")})

    def test_approved_epic_changed(self):
        self.p.write(self.EPICS, self.p.path(self.EPICS).read_text(encoding="utf-8").replace("Calendario", "Pagos"))
        self.assertEqual(self.found(), {("human_gate", "epic", self.EPICS, "cambian épicas ya aprobadas: EP-002")})

    def test_approved_epic_moves_on(self):
        self.write_epics(("EP-001", "dropped"), ("EP-002", "done"))
        self.assertEqual(self.found(), set())


class OldBranchTest(unittest.TestCase):
    """Una rama creada antes de una aprobación: lo que cuenta es cómo quedará main al fusionarla."""

    TASK = "docs/06-delivery/tasks/TASK-001.json"
    PRD = "docs/02-product/prd.md"
    TEST = "app/src/test/CalendarTest.kt"
    READY = [{"gate": "ready", "by": "ana", "at": "2026-12-01"}]
    BODY = "# PRD\n\nPrimera línea.\n\nNO incluye pagos.\n" + "Detalle del producto.\n" * 5
    APPROVED = "---\nstatus: approved\napproved_by: ana\napproved_at: 2026-12-01\n---\n"

    def setUp(self):
        if gitutil.version() < gitutil.MERGE_TREE_VERSION:
            self.skipTest("git merge-tree --write-tree necesita git 2.38")
        self.p = TempProject(git=True)
        config = json.loads(self.p.path("ai-project.json").read_text(encoding="utf-8"))
        config["approval"]["approvers"] = ["ana"]
        self.p.write_json("ai-project.json", config)
        self.addCleanup(self.p.cleanup)
        self.p.write(self.TEST, "class CalendarTest { @Test fun a() { assertEquals(3, total()) } }\n" * 5)
        self.p.write(self.PRD, "---\nstatus: in_review\n---\n" + self.BODY)
        self.p.write("src/app.kt", "fun main() {}\n")
        self.write_task()
        self.p.commit_all("nace la rama")
        self.p.git("switch", "-q", "-c", "feature")

    def write_task(self, **changes):
        data = task(**changes)
        data["execution"]["locked_paths"] = ["app/src/test/Calendar*.kt"]
        self.p.write_task(data)

    def on_main(self, change):
        """Mientras tanto, en main."""
        self.p.git("switch", "-q", "main")
        change()
        self.p.commit_all("en main")
        self.p.git("switch", "-q", "feature")

    def approve_on_main(self):
        self.write_task(status="ready", approvals=self.READY)
        self.p.write(self.PRD, self.APPROVED + self.BODY)

    def collect(self):
        self.p.commit_all("cambio")
        return gate.collect(Project.load(self.p.dir), "main")

    def found(self):
        return [(f.kind, f.category, f.path) for f in self.collect()]

    def test_scope_of_a_task_approved_meanwhile(self):
        self.on_main(self.approve_on_main)
        self.write_task(test_plan=["Nada."])
        self.assertEqual(self.found(), [("human_gate", "scope", self.TASK)])

    def test_document_approved_meanwhile(self):
        self.on_main(self.approve_on_main)
        self.p.write(self.PRD, "---\nstatus: in_review\n---\n" + self.BODY.replace("NO incluye", "Incluye"))
        self.assertEqual(self.found(), [("human_gate", "doc_approval", self.PRD)])

    def test_locked_test_of_a_task_approved_meanwhile(self):
        self.on_main(self.approve_on_main)
        self.p.write(self.TEST, "class CalendarTest { @Test fun a() { } }\n" * 5)
        self.assertEqual(self.found(), [("human_gate", "locked_tests", self.TEST)])

    def test_task_sent_back_to_definition_meanwhile(self):
        # En main se aprobó y se devolvió a definición: la rama antigua no puede ponerla a trabajar.
        self.on_main(lambda: self.write_task(status="backlog", approvals=self.READY))
        self.write_task(status="blocked", description="Falta una decisión sobre el calendario.")
        self.p.commit_all("blocked")
        self.write_task(status="in_progress", description="Falta una decisión sobre el calendario.")
        self.assertEqual(self.found(), [("human_gate", "status", self.TASK)])

    def test_task_approved_again_in_the_branch(self):
        self.on_main(lambda: self.write_task(status="needs_definition", approvals=self.READY))
        self.p.git("merge", "-q", "--ff-only", "main")
        self.on_main(lambda: self.p.write("src/otra.kt", "x\n"))
        self.write_task(status="ready", approvals=self.READY + [dict(self.READY[0], at="2026-12-20")])
        self.assertEqual({f.detail for f in self.collect()}, {"needs_definition → ready", "cambia el registro de aprobaciones"})

    def test_old_git_says_what_it_needs(self):
        failed = subprocess.CompletedProcess([], 129, b"", b"usage: git merge-tree <base-tree> <branch1> <branch2>")
        with mock.patch.object(gitutil.subprocess, "run", return_value=failed), mock.patch.object(gitutil, "version", lambda: (2, 34)):
            with self.assertRaisesRegex(gitutil.GitError, "git 2.38 o posterior"):
                gitutil.merged_tree(self.p.dir, "main", "feature")

    def test_git_errors_have_a_message(self):
        err, out = io.StringIO(), self.p.path("build/gate.json")
        with contextlib.redirect_stderr(err):
            self.assertEqual(aps.main(["--root", str(self.p.dir), "gate", "--base", "no-existe", "--json", str(out)]), 2)
        self.assertIn("ERROR: git merge-base", err.getvalue())
        self.assertFalse(out.exists(), "sin informe, el paso siguiente del workflow falla")

    def test_finished_task_reopened_by_the_merge(self):
        self.on_main(lambda: self.write_task(status="done", approvals=self.READY))
        text = self.p.path(self.TASK).read_text(encoding="utf-8")
        self.p.write(self.TASK, text.replace('"risk":', '"status": "in_progress",\n  "risk":'))
        self.assertIn("done → in_progress al fusionar", self.status_details())

    def status_details(self):
        return [f.detail for f in self.collect() if f.category == "status"]

    def test_a_step_seen_in_the_branch_is_not_repeated(self):
        for before, after in (("done", "in_progress"), ("needs_definition", "blocked"), ("needs_definition", "ready")):
            with self.subTest(f"{before} → {after}"):
                self.p.git("switch", "-q", "main")
                self.write_task(status=before, approvals=self.READY, notes=after)
                self.p.commit_all("en main")
                self.p.git("switch", "-q", "-C", "feature")
                self.on_main(lambda: self.p.write(f"src/{before}{after}.kt", "x\n"))
                self.write_task(status=after, approvals=self.READY, notes=after)
                details = self.status_details()
                self.assertEqual(len(details), 1, details)
                self.assertNotIn("al fusionar", details[0])

    def test_finishing_a_task_sent_back_to_definition_says_so(self):
        # La rama ya avisa de «human_review → done», pero parece un cierre normal: en main la tarea volvió a definición.
        self.p.git("switch", "-q", "main")
        self.write_task(status="needs_definition")
        self.p.commit_all("se está definiendo")
        self.p.git("switch", "-q", "-C", "feature")
        self.on_main(lambda: self.write_task(status="needs_definition", approvals=self.READY))
        for status in ("blocked", "in_progress", "automated_validation", "human_review", "done"):
            text = self.p.path(self.TASK).read_text(encoding="utf-8")
            line = next(l for l in text.splitlines() if l.strip().startswith('"status":'))
            self.p.write(self.TASK, text.replace(line, f'  "status": "{status}",'))
            self.p.commit_all(status)
        self.p.write("src/app.kt", "fun main() { println() }\n")
        self.assertEqual(self.status_details(), ["human_review → done", "needs_definition → done al fusionar en una tarea ya aprobada, sin otra aprobación"])

    def test_finished_again_by_the_merge(self):
        # La rama nace con la tarea terminada y en main se reabre: en la rama no hay ningún cambio de estado que ver.
        self.p.git("switch", "-q", "main")
        self.write_task(status="done", approvals=self.READY)
        self.p.commit_all("terminada")
        self.p.git("switch", "-q", "-C", "feature")
        self.on_main(lambda: self.write_task(status="in_progress", approvals=self.READY))
        text = self.p.path(self.TASK).read_text(encoding="utf-8")
        self.p.write(self.TASK, text.replace('"risk":', '"status": "done",\n  "risk":'))
        self.assertEqual(self.status_details(), ["in_progress → done al fusionar"])

    def test_going_from_draft_to_draft_needs_nobody(self):
        self.on_main(lambda: self.write_task(status="backlog", approvals=self.READY))
        text = self.p.path(self.TASK).read_text(encoding="utf-8")
        self.p.write(self.TASK, text.replace('"risk":', '"status": "needs_definition",\n  "risk":'))
        self.assertEqual(self.status_details(), [])

    def test_tests_changed_in_main_are_not_charged_to_the_task(self):
        def approve(tests):
            data = task(status="ready", approvals=self.READY)
            data["execution"]["locked_paths"] = ["app/src/test/Calendar*.kt"]
            data["approvals"] = [dict(self.READY[0], tests_sha256=tests)]
            self.p.write_task(data)
            return data

        self.on_main(lambda: approve("0" * 64))  # la huella de otros tests: main los cambió después de aprobar
        self.p.git("merge", "-q", "--ff-only", "main")
        self.p.write(self.TASK, self.p.path(self.TASK).read_text(encoding="utf-8").replace('"ready",\n  "priority"', '"in_progress",\n  "priority"'))
        self.assertEqual(self.found(), [])
        self.p.write(self.TEST, "class CalendarTest\n")
        self.assertIn(("human_gate", "locked_tests", self.TASK), self.found())

    def test_path_protected_meanwhile(self):
        def protect():
            cfg = json.loads(self.p.path("ai-project.json").read_text(encoding="utf-8"))
            cfg["protected_paths"].append("infra/**")
            self.p.write_json("ai-project.json", cfg)

        self.on_main(protect)
        self.p.write("infra/main.tf", "x\n")
        self.assertEqual(self.found(), [("human_gate", "protected", "infra/main.tf")])

    def test_changes_of_main_are_not_charged_to_the_branch(self):
        def much_ado():
            self.approve_on_main()
            self.p.write("AGENTS.md", "# Reglas\n")
            self.p.git("rm", "-q", self.TEST)

        self.on_main(much_ado)
        self.p.write("src/app.kt", "fun main() { println() }\n")
        self.assertEqual(self.found(), [])

    def test_the_same_change_is_reported_once(self):
        self.on_main(self.approve_on_main)
        self.p.write("AGENTS.md", "# Reglas\n")
        self.assertEqual(self.found(), [("human_gate", "protected", "AGENTS.md")])

    def test_steps_of_the_task_are_still_checked_one_by_one(self):
        self.on_main(lambda: self.p.write("src/otra.kt", "x\n"))
        self.write_task(status="blocked", notes="x")
        self.p.commit_all("blocked")
        self.write_task(status="done")
        self.assertEqual(self.found(), [("invalid", "status", self.TASK)])

    def test_conflict_with_main(self):
        self.on_main(lambda: self.p.write("src/app.kt", "fun main() { a() }\n"))
        self.p.write("src/app.kt", "fun main() { b() }\n")
        self.p.write("src/año.kt", "val x = 1\n")
        self.assertEqual(self.found(), [("invalid", "merge", "src/app.kt")])

    def test_branch_that_already_has_main(self):
        self.on_main(self.approve_on_main)
        self.p.git("merge", "-q", "--no-edit", "main")
        self.p.write(self.PRD, self.APPROVED + self.BODY.replace("NO incluye", "Incluye"))
        self.assertEqual(self.found(), [("human_gate", "doc_approval", self.PRD)])


class RenamedTestTest(unittest.TestCase):
    """Un test que cambia de nombre puede dejar de ejecutarse sin que se borre ni una línea."""

    def setUp(self):
        self.p = TempProject(git=True)
        self.addCleanup(self.p.cleanup)
        self.p.write("ai-project.json", (REPO / "ai-project.json").read_text(encoding="utf-8"))  # los patrones con los que nace un proyecto

    def warned(self, folder, renames):
        """Nombres antiguos de los que avisa la puerta."""
        for old, _ in renames:
            self.p.write(f"{folder}/{old}", "\n".join(f"comprobación {i} de {old}" for i in range(20)))
        self.p.commit_all("base")
        self.p.git("branch", "-f", "base")
        for old, new in renames:
            self.p.path(f"{folder}/{new}").parent.mkdir(parents=True, exist_ok=True)
            self.p.git("mv", f"{folder}/{old}", f"{folder}/{new}")
        self.p.git("commit", "-qm", "renombra")
        found = gate.collect(Project.load(self.p.dir), "base")
        self.assertTrue(all((f.kind, f.category) == ("human_gate", "tests") for f in found), found)
        return [f.path[len(folder) + 1:] for f in found]

    def test_no_longer_found_as_a_test(self):
        renames = [("PagosTest.kt", "PagosTest.kt.txt"), ("CobrosTest.kt", "Cobros.kt"), ("RecibosTest.kt", "LatestRecibos.kt"),
                   ("AbonosTest.java", "AbonosTestHelper.java"),
                   ("test_a.py", "a.py"), ("test_b.py", "tests_b.py"), ("test_c.py", "latest_c.py"), ("test_d.py", "testd.py"),
                   ("a.test.js", "a.test.js.bak"), ("b.test.js", "b.test.txt"), ("c.test.js", "c-test.js"), ("d.spec.ts", "special.ts"),
                   ("sin_patron.js", "sin_patron.js.bak")]
        self.assertEqual(sorted(self.warned("app/src/test", renames)), sorted(old for old, _ in renames))

    def test_ordinary_renames(self):
        self.assertEqual(self.warned("app/src/test", [
            ("PagosTest.kt", "CobrosTest.kt"), ("a/FacturaTest.kt", "b/FacturaTest.kt"), ("Datos.kt", "DatosDePrueba.kt"),
            ("TestData.kt", "SampleData.kt"), ("test_a.py", "a_test.py"),
            ("login.test.js", "login.test.ts"), ("Button.test.jsx", "Button.test.tsx"), ("menu.spec.js", "menu.spec.mts"),
            ("users.json", "users.yaml"), ("logo.png", "logo.webp"), ("README", "README.md")]), [])


class HiddenByGitTest(unittest.TestCase):
    """Enlaces, submódulos y atributos de git no pueden esconder a la puerta lo que cambia."""

    SPEC = "---\nid: SPEC-002\nstatus: approved\napproved_by: ana\napproved_at: 2026-12-01\n---\n# Spec\n"

    def setUp(self):
        self.p = TempProject(git=True)
        self.addCleanup(self.p.cleanup)
        self.p.write("src/a.test.js", "it('a', () => {})\n")
        self.p.write("notas/x/spec.md", self.SPEC)
        self.start()

    def start(self):
        self.p.commit_all("base")
        self.p.git("switch", "-q", "-C", "base")
        self.p.git("switch", "-q", "-C", "feature")

    def link(self, rel, target):
        self.p.path(rel).parent.mkdir(parents=True, exist_ok=True)
        os.symlink(target, self.p.path(rel))

    def submodule(self, rel, commit="1" * 40):
        """Como `git submodule add`, sin clonar nada: el commit no existe en este repositorio."""
        self.p.git("update-index", "--add", "--cacheinfo", f"160000,{commit},{rel}")

    def found(self, add=True):
        if add:
            self.p.git("add", "-A")
        self.p.git("commit", "-qm", "cambio")
        return [(f.kind, f.category, f.path) for f in gate.collect(Project.load(self.p.dir), "base")]

    # -- enlaces simbólicos ---------------------------------------------------
    def test_link_to_an_approved_spec_outside_the_docs(self):
        self.link("specs/002-pagos", "../notas/x")
        self.assertEqual([s.front["status"] for s in Project.load(self.p.dir).specs()], ["approved"], "el sistema la da por buena")
        self.assertEqual(self.found(), [("human_gate", "link", "specs/002-pagos")])

    def test_links_where_the_system_reads(self):
        for rel in ("docs/02-product/vision.md", "docs/06-delivery/tasks/TASK-009.json", "app/src/test/fixtures", "docs/nueva"):
            with self.subTest(rel):
                self.link(rel, "/dev/null")
                self.assertIn(("human_gate", "link", rel), self.found())

    def test_link_to_instructions_in_a_subfolder(self):
        self.link("app/.claude", "../notas/x")
        self.assertIn(("human_gate", "link", "app/.claude"), self.found())

    def test_link_to_a_document_governed_by_its_name(self):
        cfg = json.loads(self.p.path("ai-project.json").read_text(encoding="utf-8"))
        self.p.write_json("ai-project.json", dict(cfg, governed_docs=["manual.md"]))
        self.start()
        self.link("lib/manual.md", "../notas/x/spec.md")
        self.link("lib/otro.md", "../notas/x/spec.md")
        self.assertEqual(self.found(), [("human_gate", "link", "lib/manual.md")])

    def test_link_in_place_of_a_whole_folder(self):
        self.p.git("rm", "-rq", "--cached", "docs")
        shutil.move(str(self.p.path("docs")), str(self.p.path("notas/docs")))
        self.link("docs", "notas/docs")
        self.assertIn(("human_gate", "link", "docs"), self.found())

    def test_folders_the_system_reads_follow_the_configuration(self):
        proj = Project.load(self.p.dir)
        proj.config.update(governed_docs=["manual/*.md"], task_dirs=["plan/tareas"], requirement_sources=["requisitos/*/spec.md"])
        for rel in ("manual", "manual/a.md", "plan", "plan/tareas/x", "requisitos/001", "docs", "docs/06-delivery", "specs/a"):
            self.assertTrue(proj.is_read_by_system(rel), rel)
        for rel in ("src", "manuales", "docs/otra", "plan/ideas"):
            self.assertFalse(proj.is_read_by_system(rel), rel)
        proj.config.update(governed_docs=["./guias/**/*.md", "actas/", "notas.md"], protected_paths=["infra/prod/**", "*.lock"])
        for rel in ("guias/a.md", "actas", "actas/x", "notas.md", "infra", "infra/prod/red", "scripts"):
            self.assertTrue(proj.is_read_by_system(rel), rel)
        for rel in ("src", "infra/pruebas", "notas"):
            self.assertFalse(proj.is_read_by_system(rel), rel)
        proj.config["governed_docs"] = ["**/*.md"]
        self.assertTrue(proj.is_read_by_system("src"), "puede haber documentos en cualquier carpeta")

    def test_link_that_changes_its_target(self):
        self.link("specs/002-pagos", "../notas/x")
        self.start()
        self.p.path("specs/002-pagos").unlink()
        self.link("specs/002-pagos", "../notas/y")
        self.assertEqual(self.found(), [("human_gate", "link", "specs/002-pagos")])

    def test_link_in_the_code_is_not_reported(self):
        self.link("src/comun", "../lib/comun")
        self.assertEqual(self.found(), [])

    def test_removing_a_link_is_not_reported(self):
        self.link("docs/nueva", "../notas")
        self.start()
        self.p.path("docs/nueva").unlink()
        self.assertEqual(self.found(), [])

    # -- submódulos -----------------------------------------------------------
    def test_submodule_that_asks_git_to_be_ignored(self):
        self.p.write(".gitmodules", '[submodule "x"]\n\tpath = .claude/skills/extra\n\turl = https://example.com/x\n\tignore = all\n')
        self.p.git("add", ".gitmodules")
        self.submodule(".claude/skills/extra")
        self.submodule("specs/003-ajena")
        found = self.found(add=False)
        for expected in [("human_gate", "protected", ".gitmodules"), ("human_gate", "protected", ".claude/skills/extra"),
                         ("human_gate", "link", ".claude/skills/extra"), ("human_gate", "link", "specs/003-ajena")]:
            self.assertIn(expected, found)

    def test_submodule_anywhere(self):
        # Puede traer un CLAUDE.md o código que la puerta no ve; cambiar de versión es cambiar su contenido.
        self.submodule("lib/ajena")
        self.assertEqual(self.found(add=False), [("human_gate", "link", "lib/ajena")])
        self.p.git("branch", "-f", "base")
        self.submodule("lib/ajena", "2" * 40)
        self.assertEqual(self.found(add=False), [("human_gate", "link", "lib/ajena")])

    def test_submodule_in_place_of_a_task_does_not_break_the_gate(self):
        self.submodule("docs/06-delivery/tasks/TASK-009.json")
        self.p.git("commit", "-qm", "ya en la base")
        self.p.git("branch", "-f", "base")
        self.p.git("rm", "-q", "--cached", "docs/06-delivery/tasks/TASK-009.json")
        self.assertEqual([f[:2] for f in self.found(add=False)], [("human_gate", "status")])

    # -- atributos ------------------------------------------------------------
    def test_attributes_do_not_hide_a_disabled_test(self):
        self.p.write(".gitattributes", "*.test.js -diff\n")
        self.p.write("src/a.test.js", "it.skip('a', () => {})\n")
        self.assertEqual(self.found(), [("human_gate", "protected", ".gitattributes"), ("human_gate", "tests", "src/a.test.js")])

    def test_attributes_in_any_folder_are_protected(self):
        self.p.write("docs/.gitattributes", "*.md -diff\n")
        self.assertEqual(self.found(), [("human_gate", "protected", "docs/.gitattributes")])

    # -- marcadores que se escapaban al leer el diff ----------------------------
    def test_disabled_test_in_a_line_that_starts_with_two_pluses(self):
        self.p.write("src/a.test.js", "it('a', () => {})\n++i; it.skip('b', () => {})\n")
        self.assertEqual(self.found(), [("human_gate", "tests", "src/a.test.js")])

    def test_disabled_test_in_a_path_that_git_would_read_as_a_pattern(self):
        self.p.write(":(glob)x/a.test.js", "it.skip('a', () => {})\n")
        self.assertEqual(self.found(), [("human_gate", "tests", ":(glob)x/a.test.js")])

    def test_file_header_is_not_an_added_line(self):
        self.p.write("src/it.skip/b.test.js", "it('b', () => {})\n")
        self.assertEqual(self.found(), [])

    def test_link_that_becomes_a_file(self):
        # git lo cuenta como cambio de tipo y escribe dos diffs seguidos, cada uno con su cabecera.
        self.link("src/it.skip/b.test.js", "../a.test.js")
        self.link("src/c.test.js", "a.test.js")
        self.start()
        for rel, text in (("src/it.skip/b.test.js", "it('b', () => {})\n"), ("src/c.test.js", "it.skip('c', () => {})\n")):
            self.p.path(rel).unlink()
            self.p.write(rel, text)
        self.assertEqual(self.found(), [("human_gate", "tests", "src/c.test.js")])

    def test_steps_of_a_task_in_a_path_that_git_would_read_as_a_pattern(self):
        cfg = json.loads(self.p.path("ai-project.json").read_text(encoding="utf-8"))
        self.p.write_json("ai-project.json", dict(cfg, task_dirs=[":(top)tareas"]))
        folder, ready = ":(top)tareas", [{"gate": "ready", "by": "ana", "at": "2026-12-01"}]
        self.p.write_task(task(status="ready", approvals=ready), folder=folder)
        self.start()
        for status in ("in_progress", "automated_validation", "human_review"):
            self.p.write_task(task(status=status, approvals=ready), folder=folder)
            self.p.commit_all(status)
        self.p.write("src/b.js", "x\n")
        self.assertEqual(self.found(), [])

    # -- nombres --------------------------------------------------------------
    def test_backslash_in_a_name(self):
        # En Linux y macOS es un fichero suelto en la raíz; en Windows, uno dentro de src.
        self.p.git("mv", "src/a.test.js", "src\\a.test.js")
        self.assertIn(("human_gate", "name", "src\\a.test.js"), self.found())

    def add_blob(self, rel, text="x\n"):
        """Añade el fichero solo a git: en un Mac, escribirlo en la carpeta pisaría al que ya está."""
        oid = subprocess.run(["git", "-C", str(self.p.dir), "hash-object", "-w", "--stdin"], input=text, capture_output=True, text=True, check=True).stdout.strip()
        self.p.git("update-index", "--add", "--cacheinfo", f"100644,{oid},{rel}")

    def test_a_name_that_only_differs_in_case(self):
        """Al bajar la rama en un Mac, agents.md pisaría a AGENTS.md y Tests/x caería dentro de tests/."""
        self.p.write("AGENTS.md", "# Reglas\n")
        self.p.write("tests/acceptance/calendar.feature", "x\n")
        self.start()
        for rel in ("agents.md", "Src/a.test.js", "src/A.test.js", "Tests/acceptance/conftest.py", "tests/acceptance/CALENDAR.feature"):
            with self.subTest(rel):
                self.add_blob(rel)
                self.assertIn(("human_gate", "name", rel), self.found(add=False))
                self.p.git("reset", "-q", "--hard", "base")

    def test_protected_files_with_other_case(self):
        for rel in ("agents.md", ".Claude/settings.json", "Scripts/apslib/gate.py"):
            with self.subTest(rel):
                self.add_blob(rel)
                self.assertIn(("human_gate", "protected", rel), self.found(add=False))
                self.p.git("reset", "-q", "--hard", "base")

    def test_a_task_or_document_that_the_system_stops_reading(self):
        """En Linux, con otras mayúsculas, `aps validate` ya no lo encuentra y saldría en verde."""
        self.p.write_task(task())
        self.p.write("docs/02-product/prd.md", "---\nstatus: draft\n---\n# PRD\n")
        self.start()
        cases = (("docs/06-delivery/tasks", "docs/06-delivery/Tasks", "docs/06-delivery/Tasks/TASK-001.json"),
                 ("docs/06-delivery/tasks/TASK-001.json", "docs/06-delivery/tasks/TASK-001.JSON", "docs/06-delivery/tasks/TASK-001.JSON"),
                 ("docs/02-product/functional-requirements.md", "docs/02-product/functional-requirements.MD", "docs/02-product/functional-requirements.MD"),
                 ("docs/06-delivery/epics.json", "docs/06-delivery/Epics.json", "docs/06-delivery/Epics.json"),
                 ("docs/02-product", "docs/02-Product", "docs/02-Product/functional-requirements.md"))
        for old, new, expected in cases:
            with self.subTest(new):
                self.p.git("mv", old, "temporal")
                self.p.path(new).parent.mkdir(parents=True, exist_ok=True)
                self.p.git("mv", "temporal", new)
                self.assertIn(("human_gate", "name", expected), self.found())
                self.p.git("reset", "-q", "--hard", "base")
                self.p.git("clean", "-fdq")

    def test_changing_only_the_case_of_a_name_is_not_a_clash(self):
        self.p.write("src/vista.kt", "class Vista\n" * 5)
        self.p.write("src/nuevo.kt", "class Nuevo\n")
        self.start()
        self.p.git("mv", "src/vista.kt", "src/Vista.kt")
        self.p.write("src/otro.kt", "class Otro\n")
        self.assertEqual(self.found(), [])

    def test_a_clash_that_was_already_there_is_not_reported_again(self):
        self.add_blob("src/A.test.js")
        self.p.git("commit", "-qm", "ya estaban los dos")
        self.p.git("switch", "-q", "-C", "base")
        self.p.git("switch", "-q", "-C", "feature")
        self.add_blob("src/A.test.js", "y\n")
        self.add_blob("src/b.js")
        self.assertEqual(self.found(add=False), [])

    def test_a_folder_that_already_clashed_admits_new_files(self):
        self.add_blob("Src/a.js")
        self.p.git("commit", "-qm", "ya estaban las dos carpetas")
        self.p.git("switch", "-q", "-C", "base")
        self.p.git("switch", "-q", "-C", "feature")
        self.add_blob("Src/b.js")
        self.assertEqual(self.found(add=False), [])


if __name__ == "__main__":
    unittest.main()
