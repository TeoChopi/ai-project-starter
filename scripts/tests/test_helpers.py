"""Los tests se ejecutan en el ordenador de cada persona y dentro de sus commits: no pueden depender de eso, ni tocarlo."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import helpers  # noqa: E402

CHILD = "import sys; sys.path.insert(0, sys.argv[1]); import helpers; p = helpers.TempProject(git=True); p.write('a.local', 'x'); p.commit_all(); print(p.git('ls-files', 'a.local')); p.cleanup()"


class IsolationTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)

    def git(self, *args, cwd=None):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd or self.dir, check=True, capture_output=True, text=True).stdout

    def test_a_commit_that_runs_the_tests_is_not_touched_by_them(self):
        """Desde un worktree, git da al hook las rutas absolutas de su repositorio."""
        repo, copy = self.dir / "repo", self.dir / "copia"
        repo.mkdir()
        self.git("init", "-q", "-b", "main", cwd=repo)
        (repo / "mio.txt").write_text("mío\n", encoding="utf-8")
        self.git("add", "-A", cwd=repo)
        self.git("commit", "-qm", "base", cwd=repo)
        self.git("worktree", "add", "-q", "-b", "rama", str(copy), cwd=repo)
        hooks = self.dir / "hooks"
        hooks.mkdir()
        # Con el tope: si los tests heredaran la configuración del commit, sus commits volverían a lanzar este hook sin fin.
        (hooks / "pre-commit").write_text(f'#!/bin/sh\n[ -z "$HOOK_DE_TEST_HELPERS" ] || exit 0\nexport HOOK_DE_TEST_HELPERS=1\n"{sys.executable}" -c "{CHILD}" "{Path(__file__).parent}" > "{self.dir}/salida.txt" 2>&1\n', encoding="utf-8")
        (hooks / "pre-commit").chmod(0o755)
        for where in (copy, repo):
            with self.subTest(where.name):
                (where / "mio.txt").write_text(f"cambio en {where.name}\n", encoding="utf-8")
                self.git("add", "-A", cwd=where)
                self.git("-c", f"core.hooksPath={hooks}", "commit", "-qm", "cambio", cwd=where)
                self.assertEqual((self.dir / "salida.txt").read_text(encoding="utf-8").strip(), "a.local")
                self.assertEqual((self.git("ls-files", cwd=where), self.git("status", "--porcelain", cwd=where)), ("mio.txt\n", ""))
                self.assertEqual(self.git("rev-list", "--count", "HEAD", cwd=where).strip(), "2")

    def test_the_git_settings_of_the_person_do_not_count(self):
        """Claude Code puede ignorar .claude/settings.local.json para todos los repositorios, y hay quien firma cada commit."""
        (self.dir / "git").mkdir()
        (self.dir / "git/ignore").write_text("*.local\n", encoding="utf-8")
        (self.dir / "gitconfig").write_text("[commit]\n\tgpgSign = true\n[gpg]\n\tprogram = /no/existe\n", encoding="utf-8")
        env = {**os.environ, "XDG_CONFIG_HOME": str(self.dir), "GIT_CONFIG_GLOBAL": str(self.dir / "gitconfig")}
        out = subprocess.run([sys.executable, "-c", CHILD, str(Path(__file__).parent)], env=env, capture_output=True, text=True)
        self.assertEqual((out.returncode, out.stdout.strip()), (0, "a.local"), out.stderr[-600:])

    def test_personal_files_are_not_copied(self):
        for name in ("schemas/x.json", "scripts/x.py", ".claude/settings.json", ".claude/settings.local.json", ".claude/aps-hooks.log", ".claude/worktrees/a/x.txt"):
            path = self.dir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}\n", encoding="utf-8")
        with mock.patch.object(helpers, "REPO", self.dir):
            project = helpers.TempProject()
        self.addCleanup(project.cleanup)
        self.assertEqual([p.name for p in project.path(".claude").rglob("*")], ["settings.json"])


if __name__ == "__main__":
    unittest.main()
