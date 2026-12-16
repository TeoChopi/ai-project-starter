"""Lógica del job approval-gate de CI (sin red)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from approval_gate import evaluate  # noqa: E402
from apslib.project import CORE_PROTECTED, Project  # noqa: E402

GATED = [{"kind": "human_gate", "category": "status", "path": "t.json", "detail": "in_progress → done"}]
SOLO = {"approval": {"mode": "solo", "approvers": ["teo"], "label": "human-approved"}}
TEAM = {"approval": {"mode": "team", "approvers": ["ana", "luis"], "label": "human-approved", "min_approvals": 1}}


def run(findings, cfg, **kw):
    base = dict(author="teo", head_sha="abc", reviews=[], labels=[], label_events=[])
    base.update(kw)
    return evaluate(findings, cfg, **base)


class ApprovalGateTest(unittest.TestCase):
    def test_nothing_gated_passes(self):
        self.assertTrue(run([], SOLO)[0])

    def test_invalid_always_fails(self):
        ok, _ = run([{"kind": "invalid", "category": "status", "path": "x", "detail": "y"}], SOLO, labels=["human-approved"])
        self.assertFalse(ok)

    def test_solo_requires_label_from_approver(self):
        self.assertFalse(run(GATED, SOLO)[0])
        bot = [{"event": "labeled", "label": {"name": "human-approved"}, "actor": {"login": "github-actions[bot]", "type": "Bot"}}]
        self.assertFalse(run(GATED, SOLO, labels=["human-approved"], label_events=bot)[0])
        human = [{"event": "labeled", "label": {"name": "human-approved"}, "actor": {"login": "Teo", "type": "User"}}]
        self.assertTrue(run(GATED, SOLO, labels=["human-approved"], label_events=human)[0])

    def test_solo_stale_label_rejected(self):
        ev = [{"event": "labeled", "label": {"name": "human-approved"}, "actor": {"login": "Teo", "type": "User"}, "created_at": "2026-12-16T12:49:00Z"}]
        stale = run(GATED, SOLO, labels=["human-approved"], label_events=ev, head_committed_at="2026-12-16T12:55:00Z")
        self.assertFalse(stale[0])
        fresh = run(GATED, SOLO, labels=["human-approved"], label_events=ev, head_committed_at="2026-12-16T12:40:00Z")
        self.assertTrue(fresh[0])

    def test_team_requires_review_on_head_from_other_person(self):
        stale = [{"user": {"login": "ana", "type": "User"}, "state": "APPROVED", "commit_id": "old"}]
        self.assertFalse(run(GATED, TEAM, reviews=stale)[0])
        self_review = [{"user": {"login": "teo", "type": "User"}, "state": "APPROVED", "commit_id": "abc"}]
        self.assertFalse(run(GATED, TEAM, reviews=self_review)[0])
        good = [{"user": {"login": "ana", "type": "User"}, "state": "APPROVED", "commit_id": "abc"}]
        self.assertTrue(run(GATED, TEAM, reviews=good)[0])
        changed_mind = good + [{"user": {"login": "ana", "type": "User"}, "state": "CHANGES_REQUESTED", "commit_id": "abc"}]
        self.assertFalse(run(GATED, TEAM, reviews=changed_mind)[0])


class CoreProtectionTest(unittest.TestCase):
    def test_config_cannot_unprotect_core(self):
        proj = Project(root=Path("."), config={"protected_paths": []})
        for p in ["AGENTS.md", ".claude/settings.json", "scripts/aps.py", "ai-project.json"]:
            self.assertTrue(proj.is_protected(p), p)
        self.assertIn("ai-project.json", CORE_PROTECTED)


if __name__ == "__main__":
    unittest.main()


class InitReadmeTest(unittest.TestCase):
    def test_init_sets_project_name_in_readme(self):
        import os, subprocess, tempfile, shutil
        from pathlib import Path as P
        repo = P(__file__).resolve().parents[2]
        d = P(tempfile.mkdtemp())
        try:
            for rel in ["ai-project.json", "README.md", "docs/06-delivery/epics.json"]:
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(repo / rel, d / rel)
            env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
            out = subprocess.run([sys.executable, str(repo / "scripts/aps.py"), "--root", str(d), "init", "--project-id", "MI-APP",
                                  "--approval", "solo", "--approver", "ana"], capture_output=True, text=True, env=env)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertTrue((d / "README.md").read_text().startswith("# MI-APP"))
        finally:
            shutil.rmtree(d, ignore_errors=True)
