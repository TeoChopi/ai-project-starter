"""Evidencia: qué se contrasta de lo que dice una tarea, y que nadie la cambie después de cerrarla."""
import contextlib
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import aps  # noqa: E402
from apslib import gate, rules  # noqa: E402
from apslib.policy import decide_file_edit  # noqa: E402
from apslib.project import Project  # noqa: E402
from apslib.scope import evidence_sha256, scope_sha256  # noqa: E402
from helpers import TempProject, task  # noqa: E402

REL = "docs/06-delivery/tasks/TASK-001.json"
RUN = "https://github.com/ana/app/actions/runs/123"
CI = {"type": "ci_run", "ref": RUN, "summary": "Tests en verde", "ac_ids": ["AC-001"], "verdict": "PASS"}
HUMAN = {"type": "manual_check", "ref": "https://github.com/ana/app/pull/1", "summary": "Leído línea a línea", "by": "ana", "verdict": "PASS"}


def review(by):
    return {"type": "review", "by": by, "ref": "task/x", "summary": "Sin hallazgos", "verdict": "APPROVE"}


REVIEWS = [review(by) for by in ("code-reviewer", "qa", "security-reviewer")]


class EvidenceCase(unittest.TestCase):
    def setUp(self):
        self.p = TempProject(git=True)
        self.addCleanup(self.p.cleanup)
        self.approvers("ana")
        self.p.git("remote", "add", "origin", "git@github.com:ana/app.git")

    def approvers(self, *names, **more):
        config = json.loads(self.p.path("ai-project.json").read_text(encoding="utf-8"))
        config["approval"].update(approvers=list(names), **more)
        self.p.write_json("ai-project.json", config)

    def done(self, evidence, by="ana", legacy=False, **changes):
        data = task(status="done", evidence=evidence, **changes)
        data["approvals"] = [{"gate": "ready", "by": by, "at": "2026-12-01", "scope_sha256": scope_sha256(data)},
                             {"gate": "done", "by": by, "at": "2026-12-02", "ref": "https://github.com/ana/app/pull/1"}]
        if not legacy:
            data["approvals"][-1]["evidence_sha256"] = evidence_sha256(data)
        return data

    def report(self, data):
        self.p.write_task(data)
        rep = rules.validate_project(Project.load(self.p.dir))
        mine = [[m for m in found if m.startswith(REL)] for found in (rep.errors, rep.warnings)]
        return mine[0], mine[1]


class ValidateTest(EvidenceCase):
    def test_good_evidence(self):
        self.assertEqual(self.report(self.done([CI, REVIEWS[0]])), ([], []))
        self.assertEqual(self.report(self.done([CI, *REVIEWS, HUMAN], risk="critical")), ([], []))
        self.assertEqual(self.report(self.done([dict(CI, ref=RUN + "/job/4?pr=1"), dict(REVIEWS[0])], by="Ana")), ([], []))

    def test_the_case_of_the_audit(self):
        bad = self.done([dict(CI, ref="https://example.com"), *REVIEWS], by="desconocido", risk="critical")
        errors, _ = self.report(bad)
        self.assertGreaterEqual(len(errors), 3, errors)
        for fragment in ("example.com", "desconocido", "comprobación de una persona"):
            self.assertTrue(any(fragment in e for e in errors), (fragment, errors))

    def test_tasks_closed_before_updating_only_warn(self):
        bad = self.done([dict(CI, ref="https://example.com"), *REVIEWS], by="desconocido", risk="critical", legacy=True)
        errors, warnings = self.report(bad)
        self.assertEqual(errors, [])
        self.assertGreaterEqual(len(warnings), 3, warnings)

    def test_a_run_of_another_repository(self):
        other = dict(CI, ref="https://github.com/otra/app/actions/runs/1")
        errors, _ = self.report(task(evidence=[other]))
        self.assertTrue(any("otra/app" in e for e in errors), errors)
        # Ya cerrada solo avisa: el repositorio puede haber cambiado de nombre, y la evidencia no se puede corregir.
        errors, warnings = self.report(self.done([other, REVIEWS[0]]))
        self.assertEqual(errors, [])
        self.assertTrue(any("otra/app" in w for w in warnings), warnings)

    def test_a_fork_accepts_runs_of_the_original(self):
        self.p.git("remote", "add", "upstream", "https://github.com/club/app")
        self.assertEqual(self.report(task(evidence=[dict(CI, ref="https://github.com/Club/App/actions/runs/1")])), ([], []))

    def test_without_a_github_remote_it_can_only_warn(self):
        self.p.git("remote", "remove", "origin")
        errors, warnings = self.report(task(evidence=[CI]))
        self.assertEqual(errors, [])
        self.assertTrue(any("no se puede comprobar" in w for w in warnings), warnings)
        errors, _ = self.report(task(evidence=[dict(CI, ref="http://github.com/ana/app/actions/runs/1")]))
        self.assertTrue(errors)

    def test_other_ci_with_its_own_server(self):
        self.p.git("remote", "set-url", "origin", "https://gitlab.com/ana/app.git")
        errors, warnings = self.report(task(evidence=[dict(CI, ref="https://gitlab.com/ana/app/-/pipelines/7")]))
        self.assertEqual(errors, [])
        self.assertTrue(any("no se puede comprobar" in w for w in warnings), warnings)

    def test_evidence_changed_after_closing(self):
        data = self.done([CI, REVIEWS[0]], type="test")
        data["evidence"][0] = dict(CI, verdict="FAIL")
        errors, _ = self.report(data)
        self.assertTrue(any("evidencia no es la que había" in e for e in errors), errors)

    def test_someone_who_left_the_team(self):
        data = self.done([CI, REVIEWS[0]], by="luis")
        self.assertTrue(self.report(data)[0])
        self.approvers("ana", former_approvers=["Luis"])
        self.assertEqual(self.report(data), ([], []))

    def test_without_a_list_anyone_can_approve_but_not_an_agent(self):
        self.approvers(mode="team")
        self.assertEqual(self.report(self.done([CI, *REVIEWS, dict(HUMAN, by="luis")], by="luis", risk="critical")), ([], []))
        errors, _ = self.report(self.done([CI, *REVIEWS, dict(HUMAN, by="qa")], by="luis", risk="critical"))
        self.assertTrue(any("comprobación de una persona" in e for e in errors), errors)

    def test_a_check_that_failed_does_not_count(self):
        errors, _ = self.report(self.done([CI, *REVIEWS, dict(HUMAN, verdict="FAIL")], risk="critical"))
        self.assertTrue(any("comprobación de una persona" in e for e in errors), errors)

    def test_strict_does_not_count_what_can_no_longer_be_fixed(self):
        """`/preparar-release` usa --strict: una tarea cerrada antes de actualizar no puede impedir publicar para siempre."""
        for data in (self.done([CI, *REVIEWS], risk="critical", legacy=True), self.done([dict(CI, ref="https://github.com/otro/nombre/actions/runs/1"), REVIEWS[0]])):
            self.p.write_task(data)
            rep = rules.validate_project(Project.load(self.p.dir), strict=True)
            self.assertEqual([e for e in rep.errors if REL in e], [])
            self.assertTrue([w for w in rep.warnings if REL in w])

    def test_other_ci_has_a_way_out(self):
        errors, _ = self.report(task(evidence=[dict(CI, ref="https://app.bitrise.io/build/1234")]))
        self.assertTrue(any("test_report" in e for e in errors), errors)

    def test_an_approval_in_progress(self):
        data = task(status="in_progress", branch="task/x")
        data["approvals"] = [{"gate": "ready", "by": "desconocido", "at": "2026-12-01", "scope_sha256": scope_sha256(data)}]
        self.assertTrue(any("desconocido" in e for e in self.report(data)[0]))
        del data["approvals"][0]["scope_sha256"]  # de la v2.2.0 o anterior
        errors, warnings = self.report(data)
        self.assertEqual(errors, [])
        self.assertTrue(any("desconocido" in w for w in warnings), warnings)


class HookTest(EvidenceCase):
    def edit(self, old, new):
        self.p.write_task(old)
        return decide_file_edit(Project.load(self.p.dir), "Write", {"file_path": str(self.p.path(REL)), "content": json.dumps(new)})

    def assertDeny(self, decision, fragment):
        self.assertIsNotNone(decision)
        self.assertEqual(decision.decision, "deny")
        self.assertIn(fragment, decision.reason)

    def working(self, *evidence):
        data = task(status="in_progress", evidence=list(evidence))
        data["approvals"] = [{"gate": "ready", "by": "ana", "at": "2026-12-01", "scope_sha256": scope_sha256(data)}]
        return data

    def test_the_evidence_of_a_finished_task_is_closed(self):
        for legacy in (False, True):
            old = self.done([CI, REVIEWS[0]], legacy=legacy)
            for evidence in ([], [dict(CI, verdict="FAIL"), REVIEWS[0]], [CI, REVIEWS[0], dict(CI, verdict="FAIL")]):
                self.assertDeny(self.edit(old, {**old, "evidence": evidence}), "evidencia")
            self.assertIsNone(self.edit(old, {**old, "notes": "Publicada en la 1.2"}))

    def test_an_agent_adds_its_own_evidence(self):
        self.assertIsNone(self.edit(self.working(), self.working(CI, REVIEWS[0], dict(HUMAN, by="qa"), {k: v for k, v in HUMAN.items() if k != "by"})))

    def test_an_agent_does_not_sign_as_a_person(self):
        for evidence in (HUMAN, dict(HUMAN, by="ANA"), dict(REVIEWS[0], by="ana")):
            self.assertDeny(self.edit(self.working(CI), self.working(CI, evidence)), "firma")
        self.assertIsNone(self.edit(self.working(HUMAN), self.working(HUMAN, CI)))
        self.assertDeny(self.edit(self.working(HUMAN), self.working(dict(HUMAN, summary="Otra cosa"))), "firma")
        self.assertDeny(self.edit(task(), task(evidence=[HUMAN])), "firma")

    def test_nor_when_there_is_no_list(self):
        self.approvers(mode="team")
        self.assertDeny(self.edit(self.working(), self.working(dict(HUMAN, by="luis"))), "firma")
        for name in ("developer", "claude-code", "general-purpose"):
            self.assertIsNone(self.edit(self.working(), self.working(dict(HUMAN, by=name))), name)
        self.assertDeny(self.edit(self.working(), self.working(dict(HUMAN, by="mobile-dev"))), "developer")

    def test_a_broken_configuration_does_not_break_the_hook(self):
        config = json.loads(self.p.path("ai-project.json").read_text(encoding="utf-8"))
        for approval in (None, "solo", {"approvers": [1]}, {"approvers": 5, "former_approvers": 5}):
            self.p.write_json("ai-project.json", {**config, "approval": approval})
            self.assertIsNone(self.edit(self.working(), self.working(CI)), approval)


class GateTest(EvidenceCase):
    def found(self, before, after):
        self.p.write_task(before)
        self.p.commit_all("antes")
        self.p.git("switch", "-qc", "rama")
        self.p.write_task(after)
        self.p.write("src/a.kt", "x")
        self.p.commit_all("después")
        return [f.detail for f in gate.collect(Project.load(self.p.dir), "main") if f.category == "evidence" and f.kind == "human_gate"]

    def test_a_verdict_changed_in_a_finished_task(self):
        old = self.done([CI, REVIEWS[0]], legacy=True)
        found = self.found(old, {**old, "evidence": [dict(CI, verdict="FAIL"), REVIEWS[0]]})
        self.assertEqual(len(found), 1, found)

    def test_other_changes_do_not_warn(self):
        old = self.done([CI, REVIEWS[0]])
        self.assertEqual(self.found(old, {**old, "notes": "x"}), [])

    def test_closing_a_task(self):
        old = {**self.done([CI, REVIEWS[0]]), "status": "human_review"}
        old["approvals"] = old["approvals"][:1]
        self.assertEqual(self.found(old, self.done([CI, REVIEWS[0]])), [])

    def test_a_signature_written_behind_the_hook(self):
        old = task(status="in_progress", evidence=[CI], risk="critical")
        found = self.found(old, {**old, "evidence": [CI, HUMAN]})
        self.assertEqual(len(found), 1, found)
        self.assertIn("ana", found[0])

    def test_an_approval_of_someone_who_left(self):
        self.approvers("ana", former_approvers=["luis"])
        self.p.write_task(task())
        self.p.commit_all("antes")
        self.p.git("switch", "-qc", "rama")
        self.p.write_task(task(status="ready", approvals=[{"gate": "ready", "by": "luis", "at": "2026-12-01"}]))
        self.p.commit_all("después")
        found = [f.detail for f in gate.collect(Project.load(self.p.dir), "main") if f.category == "approval"]
        self.assertEqual(found, ["cambia el registro de aprobaciones: luis no está en approval.approvers"])

    def test_closing_a_task_by_hand(self):
        old = {**self.done([CI, REVIEWS[0]]), "status": "human_review"}
        old["approvals"] = old["approvals"][:1]
        self.assertEqual(len(self.found(old, self.done([CI, REVIEWS[0]], legacy=True))), 1)


class ApproveTest(EvidenceCase):
    def approve(self, *args):
        if self.p.git("status", "--porcelain"):
            self.p.commit_all("previo")
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            for name in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "AI_AGENT"):
                os.environ.pop(name, None)
            code = aps.main(["--root", str(self.p.dir), "approve", "TASK-001", "--pr", "https://github.com/ana/app/pull/1", "--no-commit", *args])
        return code, out.getvalue() + err.getvalue()

    def ready_to_close(self, more=(), **changes):
        data = task(status="human_review", branch="task/x", evidence=[CI, *REVIEWS, *more], **changes)
        data["approvals"] = [{"gate": "ready", "by": "ana", "at": "2026-12-01", "scope_sha256": scope_sha256(data)}]
        self.p.write_task(data)

    def saved(self):
        return json.loads(self.p.path(REL).read_text(encoding="utf-8"))

    def test_closing_saves_the_fingerprint(self):
        self.ready_to_close()
        self.assertEqual(self.approve()[0], 0)
        self.assertEqual(self.saved()["approvals"][-1]["evidence_sha256"], evidence_sha256(self.saved()))

    def test_a_critical_task_needs_what_the_person_checked(self):
        self.ready_to_close(risk="critical")
        code, out = self.approve()
        self.assertEqual((code, self.saved()["status"]), (1, "human_review"))
        self.assertIn("--comprobado", out)
        code, out = self.approve("--comprobado", "Leído línea a línea y probado con una cuenta de prueba")
        self.assertEqual(code, 0, out)
        last = self.saved()["evidence"][-1]
        self.assertEqual((last["type"], last["by"], last["verdict"]), ("manual_check", "ana", "PASS"))
        self.assertEqual(self.saved()["approvals"][-1]["evidence_sha256"], evidence_sha256(self.saved()))

    def test_a_signature_that_was_already_there_is_not_enough(self):
        self.ready_to_close(risk="critical", more=[HUMAN])
        code, out = self.approve()
        self.assertEqual((code, self.saved()["status"]), (1, "human_review"))
        self.assertIn("--comprobado", out)

    def test_a_run_of_another_repository_does_not_close(self):
        self.ready_to_close(more=[dict(CI, ref="https://github.com/otra/app/actions/runs/1")])
        code, out = self.approve()
        self.assertEqual((code, self.saved()["status"]), (1, "human_review"))
        self.assertIn("otra/app", out)

    def test_broken_evidence_is_an_error_not_a_crash(self):
        for evidence in (None, "x", {}):
            data = task(status="human_review", branch="task/x", evidence=evidence or [])
            data.update(evidence=evidence, approvals=[{"gate": "ready", "by": "ana", "at": "2026-12-01", "scope_sha256": scope_sha256(data)}])
            self.p.write_task(data)
            code, out = self.approve("--comprobado", "Lo he leído")
            self.assertEqual(code, 1, evidence)
            self.assertIn("evidence", out)

    def test_checked_is_only_for_closing(self):
        self.p.write_task(task())
        code, out = self.approve("--comprobado", "Lo he leído")
        self.assertEqual(code, 1)
        self.assertIn("--comprobado", out)

    def test_the_name_does_not_tell_case_apart(self):
        self.ready_to_close()
        self.assertEqual(self.approve("--by", "ANA")[0], 0)
        self.assertEqual(self.saved()["approvals"][-1]["by"], "ana")

    def test_removing_an_approver_keeps_what_they_approved(self):
        self.approvers("ana", "luis")
        with mock.patch.dict(os.environ), contextlib.redirect_stdout(io.StringIO()):
            for name in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "AI_AGENT"):
                os.environ.pop(name, None)
            config = lambda: json.loads(self.p.path("ai-project.json").read_text(encoding="utf-8"))["approval"]
            self.assertEqual(aps.main(["--root", str(self.p.dir), "approvers", "remove", "luis"]), 0)
            self.assertEqual((config()["approvers"], config()["former_approvers"]), (["ana"], ["luis"]))
            self.assertEqual(aps.main(["--root", str(self.p.dir), "approvers", "add", "luis"]), 0)
            self.assertEqual((config()["approvers"], config().get("former_approvers")), (["ana", "luis"], None))


if __name__ == "__main__":
    unittest.main()
