"""aps doctor / aps github: lógica sin llamar a GitHub (runner falso)."""
import io
import json
import sys
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apslib import github, gitutil  # noqa: E402
from apslib.project import Project  # noqa: E402
from helpers import TempProject  # noqa: E402


class FakeGh:
    def __init__(self, responses):
        self.responses = responses  # lista de (prefijo de args, (code, stdout, stderr))
        self.calls = []

    def __call__(self, args, stdin=None):
        self.calls.append((args, stdin))
        key = " ".join(args)
        for prefix, resp in self.responses:
            if key.startswith(prefix):
                return resp
        return (1, "", "gh: Not Found (HTTP 404)")  # así lo escribe gh


class GithubTest(unittest.TestCase):
    def setUp(self):
        self.tp = TempProject(git=True)
        self.tp.git("remote", "add", "origin", "git@github.com:ana/mi-app.git")
        self.proj = Project.load(self.tp.dir)

    def tearDown(self):
        self.tp.cleanup()

    def test_repo_slug(self):
        self.assertEqual(github.repo_slug(self.tp.dir), "ana/mi-app")

    def test_payload_modes(self):
        solo = github.ruleset_payload("solo")
        team = github.ruleset_payload("team", 2)
        pr = lambda p: next(r for r in p["rules"] if r["type"] == "pull_request")["parameters"]
        self.assertEqual(pr(solo)["required_approving_review_count"], 0)
        self.assertFalse(pr(solo)["require_code_owner_review"])
        self.assertEqual(pr(team)["required_approving_review_count"], 2)
        self.assertTrue(pr(team)["require_code_owner_review"])
        self.assertEqual(solo["bypass_actors"], [])
        checks = next(r for r in solo["rules"] if r["type"] == "required_status_checks")["parameters"]["required_status_checks"]
        self.assertTrue(all(c["integration_id"] == github.ACTIONS_APP_ID for c in checks))

    def test_evaluate_rules_from_our_payload_is_all_ok(self):
        for mode in ("solo", "team"):
            checks = github.evaluate_branch_rules(github.ruleset_payload(mode)["rules"], mode)
            self.assertTrue(all(c.level == "ok" for c in checks), [c.text for c in checks])
        self.assertEqual(github.evaluate_branch_rules([], "solo")[0].level, "fail")

    def test_only_a_team_needs_the_branch_up_to_date(self):
        """Dos PR a la vez pueden usar el mismo ID: con la rama al día, `validate` lo ve antes de fusionar la segunda."""
        def strict(payload):
            return [r["parameters"]["strict_required_status_checks_policy"] for r in payload["rules"] if r["type"] == "required_status_checks"]

        self.assertEqual(strict(github.ruleset_payload("team")), [True])
        self.assertEqual(strict(github.ruleset_payload("solo")), [False])
        old = github.ruleset_payload("solo")["rules"]
        found = [c for c in github.evaluate_branch_rules(old, "team") if "al día" in c.text]
        self.assertEqual([c.level for c in found], ["warn"])
        self.assertEqual([c for c in github.evaluate_branch_rules(old, "solo") if "al día" in c.text], [])

    def test_rebase_merge_is_not_what_the_gate_analyses(self):
        def warnings(*methods):
            rules = github.ruleset_payload("solo")["rules"]
            base = next(r for r in rules if r["type"] == "pull_request")
            rules.remove(base)
            for m in methods:  # una regla por ruleset activo; GitHub solo permite lo que permiten todas
                params = {k: v for k, v in base["parameters"].items() if k != "allowed_merge_methods"}
                rules.append({"type": "pull_request", "parameters": {**params, **({"allowed_merge_methods": m} if m else {})}})
            return [c.text for c in github.evaluate_branch_rules(rules, "solo") if c.level == "warn"]
        self.assertEqual(warnings(["merge", "squash"]), [])
        self.assertEqual(warnings(["merge", "squash", "rebase"], ["merge"]), [])
        for allowed in (["merge", "squash", "rebase"], ["rebase"], None):  # sin el campo, GitHub los permite todos
            with self.subTest(allowed):
                self.assertEqual(len(warnings(allowed)), 1)
                self.assertIn("Rebase and merge", warnings(allowed)[0])

    def test_doctor_reads_whether_the_repository_allows_rebase(self):
        rules = github.ruleset_payload("solo")["rules"]
        next(r for r in rules if r["type"] == "pull_request")["parameters"].pop("allowed_merge_methods")
        for repo, expected in (({"allow_rebase_merge": False}, 0), ({"allow_rebase_merge": True}, 1), ({}, 1)):  # sin permisos, GitHub no manda el campo
            with self.subTest(repo):
                fake = FakeGh([("api repos/ana/mi-app/rules/branches/main", (0, json.dumps(rules), "")),
                               ("api repos/ana/mi-app/labels/", (0, "{}", "")),
                               ("api repos/ana/mi-app", (0, json.dumps({"default_branch": "main", **repo}), ""))])
                self.assertEqual(sum("Rebase and merge" in c.text for c in github.github_checks(self.proj, fake)), expected)

    PRODUCT = "api repos/ana/mi-app/contents/.github/workflows/product.yml"

    def test_product_is_required_only_if_main_can_publish_it(self):
        # Exigir un check que ningún workflow publica deja todas las PR esperando para siempre.
        for on_main in (True, False):
            with self.subTest(on_main):
                fake = FakeGh([(self.PRODUCT, (0, "{}", "") if on_main else (1, "", "gh: Not Found (HTTP 404)")),
                               ("api repos/ana/mi-app/labels/", (0, "{}", "")), ("api repos/ana/mi-app/rulesets", (0, "[]", "")), ("api -X", (0, "{}", ""))])
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(github.apply_github(self.proj, apply=True, runner=fake), 0)
                sent = json.loads(next(s for a, s in fake.calls if "-X" in a))
                checks = next(r for r in sent["rules"] if r["type"] == "required_status_checks")["parameters"]["required_status_checks"]
                self.assertEqual("product" in [c["context"] for c in checks], on_main)
                self.assertEqual(len(checks), 5 if on_main else 4)
                self.assertEqual("product.yml" in out.getvalue(), not on_main)

    def test_a_404_in_the_name_of_the_repository_is_not_an_answer(self):
        for err, expected in (("gh: Not Found (HTTP 404)", False), ("Get repos/ana/app-404/contents: i/o timeout", None), ("gh: Bad Gateway (HTTP 502)", None)):
            with self.subTest(err):
                self.assertIs(github.product_on_main("ana/app-404", lambda args, stdin=None: (1, "", err))[0], expected)

    def test_an_api_error_does_not_relax_the_protection(self):
        fake = FakeGh([(self.PRODUCT, (1, "", "gh: Bad Gateway (HTTP 502)")), ("api repos/ana/mi-app/labels/", (0, "{}", "")),
                       ("api repos/ana/mi-app/rules/branches/main", (0, json.dumps(github.ruleset_payload("solo")["rules"]), "")),
                       ("api repos/ana/mi-app/rulesets", (0, json.dumps([{"id": 7, "name": "proteger-main"}]), "")),
                       ("api -X", (0, "{}", "")), ("api repos/ana/mi-app", (0, json.dumps({"default_branch": "main"}), ""))])
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            self.assertEqual(github.apply_github(self.proj, apply=True, runner=fake), 1)
        self.assertFalse(any("-X" in a for a, _ in fake.calls), "no cambia nada")
        self.assertIn("502", err.getvalue())
        self.assertEqual([c.level for c in github.github_checks(self.proj, fake) if c.level != "ok"], ["warn"])

    def test_doctor_tells_apart_what_is_missing_for_product(self):
        def checks(on_main, required):
            rules = github.ruleset_payload("solo", product=required)["rules"]
            fake = FakeGh([(self.PRODUCT, (0, "{}", "") if on_main else (1, "", "gh: Not Found (HTTP 404)")),
                           ("api repos/ana/mi-app/rules/branches/main", (0, json.dumps(rules), "")), ("api repos/ana/mi-app/labels/", (0, "{}", "")),
                           ("api repos/ana/mi-app", (0, json.dumps({"default_branch": "main"}), ""))])
            return [(c.level, c.text) for c in github.github_checks(self.proj, fake) if c.level != "ok"]
        self.assertEqual(checks(True, True), [])
        (level, text), = checks(True, False)
        self.assertEqual((level, "['product']" in text), ("fail", True))
        (level, text), = checks(False, False)  # proyecto creado con una versión anterior
        self.assertEqual((level, "product.yml" in text), ("warn", True))
        (level, text), = checks(False, True)  # las PR se quedarían esperando
        self.assertEqual((level, "product.yml" in text), ("fail", True))

    def test_doctor_asks_for_a_git_that_can_run_the_gate(self):
        for found, level in (((2, 34), "warn"), ((2, 38), "ok"), ((3, 0), "ok"), ((0, 0), "warn")):
            with self.subTest(found), mock.patch.object(gitutil, "version", lambda: found):
                self.assertEqual(github.git_check().level, level)

    def test_doctor_asks_for_a_claude_code_that_blocks_when_a_hook_fails(self):
        for out, level in (("2.1.294 (Claude Code)", "warn"), ("1.9.999", "warn"), ("2.1.295 (Claude Code)", "ok"), ("2.1.355 (Claude Code)\n", "ok"),
                           ("3.0.0", "ok"), ("sin versión", "ok"), ("", "ok"), (None, "ok")):
            with self.subTest(out), mock.patch.object(github, "_claude_version_text", lambda: out):
                check = github.claude_check()
                self.assertEqual(check.level, level)
                self.assertEqual("no se ha podido leer" in check.text, out in ("sin versión", "", None))
        with mock.patch("subprocess.run", side_effect=OSError):
            self.assertIsNone(github._claude_version_text())

    def test_doctor_says_which_secrets_the_agent_can_read(self):
        def warning():
            return [c for c in github.local_checks(Project.load(self.tp.dir)) if "puede leer" in c.text]

        cfg = json.loads((self.tp.dir / "ai-project.json").read_text(encoding="utf-8"))
        self.tp.write_json("ai-project.json", {**cfg, "secret_globs": [".env", "*.secreto"]})
        self.tp.write_json(".claude/settings.json", {"permissions": {"deny": ["Read(.env)", "Read(*.secreto)"]}})
        self.assertEqual(warning(), [])
        self.tp.write_json(".claude/settings.json", {"permissions": {"deny": ["Read(.env)"]}})
        (check,) = warning()
        self.assertEqual(check.level, "warn")
        self.assertIn("Read(*.secreto)", check.fix)
        for broken in ("{roto", '{"permissions": {"deny": null}}'):
            self.tp.write(".claude/settings.json", broken)
            self.assertIn(".env", warning()[0].text)

    def test_doctor_detects_private_free_repo(self):
        fake = FakeGh([
            ("api repos/ana/mi-app/rules/branches/main", (1, "", "gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)")),
            ("api repos/ana/mi-app/labels/", (0, "{}", "")),
            ("api repos/ana/mi-app", (0, json.dumps({"private": True, "default_branch": "main"}), "")),
        ])
        checks = github.github_checks(self.proj, fake)
        self.assertTrue(any(c.level == "fail" and "privado" in c.text for c in checks), [c.text for c in checks])

    def test_apply_dry_run_changes_nothing_and_apply_creates(self):
        fake = FakeGh([("api repos/ana/mi-app/rulesets", (0, "[]", ""))])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(github.apply_github(self.proj, apply=False, runner=fake), 0)
        self.assertFalse(any("-X" in a for a, _ in fake.calls))
        fake = FakeGh([("api repos/ana/mi-app/rulesets", (0, "[]", "")), ("api -X", (0, "{}", ""))])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(github.apply_github(self.proj, apply=True, runner=fake), 0)
        writes = [(a, s) for a, s in fake.calls if "-X" in a]
        self.assertEqual(len(writes), 2)  # etiqueta + ruleset
        self.assertEqual(json.loads(writes[1][1])["name"], github.RULESET_NAME)

    def test_apply_updates_existing_ruleset(self):
        fake = FakeGh([("api repos/ana/mi-app/labels/", (0, "{}", "")),
                       ("api repos/ana/mi-app/rulesets", (0, json.dumps([{"id": 7, "name": "proteger-main"}]), "")),
                       ("api -X PUT", (0, "{}", ""))])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(github.apply_github(self.proj, apply=True, runner=fake), 0)
        self.assertTrue(any(a[:4] == ["api", "-X", "PUT", "repos/ana/mi-app/rulesets/7"] for a, _ in fake.calls))


if __name__ == "__main__":
    unittest.main()


class ApproversTest(unittest.TestCase):
    def test_add_remove_and_mode(self):
        import os, subprocess
        tp = TempProject()
        try:
            tp.write(".github/CODEOWNERS", "# dueños\n*                       @ana\n/scripts/                @ana\n")
            cfg = json.loads(tp.path("ai-project.json").read_text(encoding="utf-8"))
            cfg["approval"].update({"mode": "solo", "approvers": ["ana"]})
            tp.write_json("ai-project.json", cfg)
            env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
            aps = [sys.executable, str(Path(__file__).resolve().parents[1] / "aps.py"), "--root", str(tp.dir), "approvers"]
            run = lambda *a: subprocess.run(aps + list(a), capture_output=True, text=True, env=env)
            self.assertEqual(run("add", "@luis").returncode, 0)
            owners = tp.path(".github/CODEOWNERS").read_text(encoding="utf-8")
            self.assertEqual(owners.count("@luis"), 2)
            self.assertIn("# dueños", owners)
            self.assertEqual(json.loads(tp.path("ai-project.json").read_text())["approval"]["approvers"], ["ana", "luis"])
            self.assertEqual(run("remove", "ana").returncode, 0)
            self.assertNotIn("@ana", tp.path(".github/CODEOWNERS").read_text(encoding="utf-8"))
            self.assertEqual(run("remove", "luis").returncode, 1)  # en solo queda al menos uno
            self.assertEqual(run("mode", "team", "--min", "2").returncode, 0)
            approval = json.loads(tp.path("ai-project.json").read_text())["approval"]
            self.assertEqual((approval["mode"], approval["min_approvals"]), ("team", 2))
            env["CLAUDECODE"] = "1"
            r = subprocess.run(aps + ["add", "x"], capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 2)
        finally:
            tp.cleanup()
