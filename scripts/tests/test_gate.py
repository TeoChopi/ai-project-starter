"""Puerta de aprobación de CI: detecta lo que un agente no puede hacer solo, aunque salte los hooks."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from apslib import gate  # noqa: E402
from apslib.project import Project  # noqa: E402
from helpers import TempProject, task  # noqa: E402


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

    def test_unprotected_path_still_clean(self):
        self.p.write("src/año.kt", "val año = 2026\n")
        self.assertEqual(self.found(), set())


if __name__ == "__main__":
    unittest.main()
