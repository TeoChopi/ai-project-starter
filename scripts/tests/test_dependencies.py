"""Puerta de dependencias: en Gradle, Swift o Python, una librería se añade editando un fichero, no con un comando."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from apslib import gate, schema  # noqa: E402
from apslib.policy import decide_bash, decide_file_edit  # noqa: E402
from apslib.project import DEFAULT_CONFIG, Project  # noqa: E402
from helpers import REPO, TempProject, task  # noqa: E402

MANIFESTS = [
    "gradle/libs.versions.toml", "gradle/compose.versions.toml", "gradle/dependencies.gradle", "buildSrc/src/main/kotlin/Dependencies.kt",
    "build.gradle.kts", "shared/build.gradle", "settings.gradle.kts", "package.json", "web/package.json",
    "requirements.txt", "requirements-dev.txt", "requirements/base.txt", "pyproject.toml", "ios/Package.swift", "ios/Podfile",
    "App.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved", "Cargo.toml", "go.mod", "Gemfile", "pom.xml", "pubspec.yaml",
]
OTHERS = ["src/a.kt", "src/build/Gradle.kt", "docs/notas/package.json.md", "tsconfig.json", "src/requirements.py", "Podfile.md", "README.md", "docs/00-context/material/requirements-cliente.txt"]


class ListTest(unittest.TestCase):
    def test_the_template_and_the_default_have_the_same_list(self):
        config = json.loads((REPO / "ai-project.json").read_text(encoding="utf-8"))
        self.assertEqual(config["dependency_files"], DEFAULT_CONFIG["dependency_files"])
        self.assertEqual(schema.validate(config, json.loads((REPO / "schemas/config.schema.json").read_text(encoding="utf-8"))), [])


class HookTest(unittest.TestCase):
    def setUp(self):
        self.p = TempProject()
        self.addCleanup(self.p.cleanup)

    def config(self, change):
        config = json.loads(self.p.path("ai-project.json").read_text(encoding="utf-8"))
        change(config)
        self.p.write_json("ai-project.json", config)

    def write(self, rel):
        return decide_file_edit(Project.load(self.p.dir), "Write", {"file_path": str(self.p.path(rel)), "content": "x\n"})

    def bash(self, command):
        return decide_bash(Project.load(self.p.dir), command, cwd=str(self.p.dir))

    def assertAsks(self, decision, rel):
        self.assertIsNotNone(decision, rel)
        self.assertEqual(decision.decision, "ask", rel)
        self.assertIn("Puerta de dependencias", decision.reason)

    def test_editing_a_manifest_asks(self):
        for rel in MANIFESTS:
            self.assertAsks(self.write(rel), rel)
            self.p.write(rel, "a\n")
            edit = {"file_path": rel, "old_string": "a", "new_string": "b"}
            self.assertAsks(decide_file_edit(Project.load(self.p.dir), "Edit", edit), rel)
        self.assertAsks(self.write("Requirements.TXT"), "otras mayúsculas")

    def test_other_files_do_not_ask(self):
        for rel in OTHERS:
            if not rel.startswith("docs/"):
                self.assertIsNone(self.write(rel), rel)
            self.assertFalse(Project.load(self.p.dir).is_dependency_file(rel), rel)

    def test_a_project_without_the_list_gets_the_default_one(self):
        self.config(lambda c: c.pop("dependency_files"))
        self.assertAsks(self.write("build.gradle.kts"), "build.gradle.kts")

    def test_the_project_decides_its_list(self):
        self.config(lambda c: c.update(dependency_files=["deps.txt"]))
        self.assertAsks(self.write("deps.txt"), "deps.txt")
        self.assertIsNone(self.write("build.gradle.kts"))

    def test_the_shell_asks_too(self):
        self.p.write("package.json", "{}")
        self.p.write("web/a.js", "x")
        self.p.write("plantilla/requirements.txt", "x")
        for command in ("echo requests >> requirements.txt", "sed -i s/a/b/ package.json", "cd web && cp ../package.json .",
                        "cp -r plantilla/. .", "tee build.gradle.kts < x", "python3 -c \"open('requirements.txt','a').write('x')\"",
                        "git checkout otra -- package.json"):
            self.assertAsks(self.bash(command), command)

    def test_a_folder_with_a_manifest_inside(self):
        self.p.write("web/package.json", "{}")
        self.p.git("init", "-q")  # lo que cuelga de una carpeta lo dice git
        for command in ("find . -name package.json -exec sed -i s/a/b/ {} +", "git checkout otra -- web"):
            self.assertAsks(self.bash(command), command)
        for command in ("rm web/package.json", "rm -rf web", "find . -name package.json -delete"):
            self.assertIsNone(self.bash(command), command)

    def test_other_ways_to_install(self):
        for command in ("npm install -D left-pad", "npm i --save-dev left-pad", "yarn add -D x", "bun add -d left-pad", "pnpm --filter web add left-pad",
                        "yarn workspace web add left-pad", "npm pkg set dependencies.left-pad=1.0.0", "go mod edit -require=a.com/b@v1", "flutter pub add http",
                        "composer require a/b"):
            self.assertAsks(self.bash(command), command)
        for command in ("npm install", "npm install --no-audit", "pnpm install --frozen-lockfile", "yarn install > /tmp/log", "npm run add x", "npm pkg get dependencies"):
            self.assertIsNone(self.bash(command), command)

    def test_every_reason_is_shown(self):
        for command, other in (("echo x >> package.json && git reset --hard HEAD~1", "no pierdes trabajo"),
                               ("sed -i s/a/b/ build.gradle.kts && git push -u origin task/T", "rama de destino")):
            decision = self.bash(command)
            self.assertAsks(decision, command)
            self.assertIn(other, decision.reason)

    def test_temporary_folders_are_not_the_project(self):
        for command in ("D=$(mktemp -d); echo '{}' > $D/package.json", "echo '{}' > \"$TMPDIR/package.json\"", "echo x > $HOME/otro/build.gradle.kts"):
            self.assertIsNone(self.bash(command), command)

    def test_a_list_that_is_null_uses_the_default_one(self):
        self.config(lambda c: c.update(dependency_files=None))
        self.assertAsks(self.write("package.json"), "package.json")
        self.assertIsNone(self.write("src/a.kt"))

    def test_reading_or_building_does_not_ask(self):
        self.p.write("package.json", "{}")
        for command in ("cat package.json", "grep -n x build.gradle.kts", "./gradlew build", "npm test", "npm ci", "cp package.json /tmp/x.json",
                        "echo x > src/a.kt", "git add package.json", "git diff package.json"):
            self.assertIsNone(self.bash(command), command)

    def test_what_was_forbidden_stays_forbidden(self):
        data = task(status="ready", approvals=[{"gate": "ready", "by": "teo", "at": "2026-12-01"}])
        data["execution"]["locked_paths"] = ["app/package.json"]
        self.p.write_task(data)
        self.p.write("app/package.json", "{}")
        self.assertEqual(self.write("app/package.json").decision, "deny")
        self.assertEqual(self.write("scripts/package.json").decision, "deny")
        for command in ("echo x >> package.json && rm AGENTS.md", "echo x > app/package.json", "echo x >> package.json; git push --force"):
            self.assertEqual(self.bash(command).decision, "deny", command)


class GateTest(unittest.TestCase):
    def setUp(self):
        self.p = TempProject(git=True)
        self.addCleanup(self.p.cleanup)
        self.p.write("viejo/build.gradle.kts", "plugins {}\n// una línea para que git vea que es el mismo fichero\n")
        self.p.commit_all("inicio")
        self.p.git("branch", "base")
        self.p.git("switch", "-qc", "feature")

    def found(self):
        self.p.commit_all()
        return {f.path for f in gate.collect(Project.load(self.p.dir), "base") if (f.kind, f.category) == ("human_gate", "dependencies")}

    def test_every_manifest_needs_a_person(self):
        for rel in MANIFESTS:
            self.p.write(rel, "x\n")
        for rel in OTHERS:
            self.p.write(rel, "x\n")
        self.assertEqual(self.found(), set(MANIFESTS))

    def test_moving_one_counts_and_deleting_one_does_not(self):
        self.p.path("nuevo").mkdir()
        self.p.git("mv", "viejo/build.gradle.kts", "nuevo/build.gradle.kts")
        self.assertEqual(self.found(), {"nuevo/build.gradle.kts"})
        self.p.git("rm", "-q", "nuevo/build.gradle.kts")
        self.assertEqual(self.found(), set())

    def test_the_pr_cannot_shorten_the_list(self):
        config = json.loads(self.p.path("ai-project.json").read_text(encoding="utf-8"))
        config["dependency_files"] = []
        self.p.write_json("ai-project.json", config)
        self.p.write("package.json", "{}")
        self.assertEqual(self.found(), {"package.json"})


if __name__ == "__main__":
    unittest.main()
