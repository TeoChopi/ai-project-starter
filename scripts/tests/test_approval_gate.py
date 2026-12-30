"""Lógica del job approval-gate de CI (sin red)."""
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
import urllib.error
import warnings
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import approval_gate  # noqa: E402
import repeat_gate  # noqa: E402
from approval_gate import evaluate  # noqa: E402
from apslib.project import CORE_PROTECTED, Project  # noqa: E402
from helpers import REPO, TempProject  # noqa: E402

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
            for rel in ["ai-project.json", "docs/06-delivery/epics.json"]:
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(repo / rel, d / rel)
            (d / "README.md").write_text("# {{PROJECT_ID}}\n", encoding="utf-8")  # el de un proyecto ya lleva su nombre
            env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
            out = subprocess.run([sys.executable, str(repo / "scripts/aps.py"), "--root", str(d), "init", "--project-id", "MI-APP",
                                  "--approval", "solo", "--approver", "ana"], capture_output=True, text=True, env=env)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertTrue((d / "README.md").read_text().startswith("# MI-APP"))
        finally:
            shutil.rmtree(d, ignore_errors=True)


class DesignFilesGateTest(unittest.TestCase):
    def test_changing_a_pen_file_needs_human_approval(self):
        from apslib import gate
        tp = TempProject(git=True)
        try:
            tp.write("docs/03-design/app.pen", '{"version": 1}\n')
            tp.commit_all("diseño")
            base = tp.git("rev-parse", "HEAD").strip()
            tp.write("docs/03-design/app.pen", '{"version": 2}\n')
            tp.commit_all("cambia diseño")
            findings = gate.collect(Project.load(tp.dir), base)
            self.assertTrue(any(f.category == "design" and f.kind == "human_gate" for f in findings), findings)
        finally:
            tp.cleanup()


class MultiStepTaskPRTest(unittest.TestCase):
    """Una PR de tarea lleva varios cambios de estado; se validan uno a uno."""

    def _walk(self, start, steps, start_approvals=True):
        from apslib import gate
        from helpers import task
        tp = TempProject(git=True)
        try:
            extra = {"approvals": [{"gate": "ready", "by": "a", "at": "2026-01-01"}]} if start_approvals else {}
            tp.write_task(task(status=start, **extra))
            tp.commit_all("base")
            base = tp.git("rev-parse", "HEAD").strip()
            for st in steps:
                d = json.loads(tp.path("docs/06-delivery/tasks/TASK-001.json").read_text(encoding="utf-8"))
                d["status"] = st
                tp.write_task(d)
                tp.commit_all(st)
            return gate.collect(Project.load(tp.dir), base)
        finally:
            tp.cleanup()

    def test_full_task_pr_is_valid_and_needs_human(self):
        f = self._walk("ready", ["in_progress", "automated_validation", "human_review", "done"])
        self.assertFalse([x for x in f if x.kind == "invalid"], f)
        self.assertTrue(any(x.kind == "human_gate" and "human_review → done" in x.detail for x in f), f)

    def test_ready_approval_in_task_branch_then_work(self):
        f = self._walk("backlog", ["ready", "in_progress", "automated_validation"], start_approvals=False)
        self.assertFalse([x for x in f if x.kind == "invalid"], f)
        self.assertTrue(any("backlog → ready" in x.detail for x in f), f)

    def test_skipping_a_state_inside_the_pr_is_still_invalid(self):
        f = self._walk("ready", ["in_progress", "done"])
        self.assertTrue(any(x.kind == "invalid" and "in_progress → done" in x.detail for x in f), f)


# ---------------------------------------------------------------------------
# main(): lee el evento, retira la etiqueta, consulta la API y decide (AUD-018)
# ---------------------------------------------------------------------------
LABEL = "human-approved"
HEAD = "c0ffee0"
LABELED_AT = "2026-12-28T10:05:00Z"


class FakeGitHub:
    """Sustituye _api, _api_ok y _paged. Guarda las llamadas y falla si main() pide algo no previsto."""

    def __init__(self, *, reviews=(), events=(), committed_at="2026-12-28T10:00:00Z", can_remove_label=True,
                 statuses=(), can_save_status=True, labels=None, head=HEAD):
        self.reviews, self.events = list(reviews), list(events)
        self.commits = {HEAD: list(statuses)}  # los estados de cada commit
        self.head = head  # el último commit de la PR ahora; el evento puede ser de uno anterior
        self.committed_at, self.can_remove_label, self.can_save_status = committed_at, can_remove_label, can_save_status
        self.labels = labels  # las que tiene la PR ahora; None: las mismas que en el evento
        self.removed = []

    @property
    def statuses(self):
        return self.commits[HEAD]

    def api(self, path, token, method="GET"):
        assert method == "GET", method
        if path == "/repos/ana/app/pulls/7":
            return {"head": {"sha": self.head}, "labels": [{"name": n} for n in self.labels]}
        assert path.startswith("/repos/ana/app/commits/"), path
        return {"commit": {"committer": {"date": self.committed_at}}}

    def api_ok(self, path, token, method, body=None):
        if method == "POST":
            assert path.startswith("/repos/ana/app/statuses/"), path
            sha = path.rsplit("/", 1)[1]
            assert len(body["description"]) <= 140, body  # más largo, GitHub lo rechaza
            if self.can_save_status:  # GitHub devuelve primero el más reciente
                self.commits.setdefault(sha, []).insert(0, dict(body, creator={"login": "github-actions[bot]", "type": "Bot"}))
            return self.can_save_status
        assert method == "DELETE", method
        self.removed.append(path)
        if self.can_remove_label:
            self.labels = [name for name in self.labels if name != path.rsplit("/", 1)[1]]
        return self.can_remove_label

    def paged(self, path, token):
        return {"/repos/ana/app/pulls/7/reviews": self.reviews, "/repos/ana/app/issues/7/events": self.events,
                **{f"/repos/ana/app/commits/{sha}/statuses": found for sha, found in self.commits.items()}}[path]


def labeled(login="Teo", kind="User", at=LABELED_AT, name=LABEL, event="labeled", number=1):
    return {"id": number, "event": event, "label": {"name": name}, "actor": {"login": login, "type": kind}, "created_at": at}


def review(state="APPROVED", login="ana", commit=HEAD):
    return {"user": {"login": login, "type": "User"}, "state": state, "commit_id": commit}


class MainTest(unittest.TestCase):
    """Un caso, como mínimo, por cada evento de governance.yml que ejecuta la puerta."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="aps-gate-"))
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def _json(self, name, data):
        path = self.dir / name
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return str(path)

    def decide(self, action, github=None, *, labels=(), cfg=SOLO, findings=GATED, name=LABEL, sender="Teo", attempt="1", sha=HEAD):
        """Ejecuta main() con ese evento. Devuelve (código de salida, texto, dobles de la API)."""
        github = github or FakeGitHub()
        if github.labels is None:
            github.labels = list(labels)
        event = {"action": action, "sender": {"login": sender, "type": "User"}, "pull_request": {
            "number": 7, "user": {"login": "teo"}, "head": {"sha": sha}, "labels": [{"name": n} for n in labels]}}
        if action in ("labeled", "unlabeled"):
            event["label"] = {"name": name}
        env = {"GITHUB_EVENT_PATH": self._json("event.json", event), "GITHUB_REPOSITORY": "ana/app", "GITHUB_RUN_ATTEMPT": attempt or "",
               "GITHUB_TOKEN": "token-de-prueba", "GITHUB_STEP_SUMMARY": str(self.dir / "summary.md")}
        argv = ["approval_gate.py", self._json("gate.json", findings), self._json("cfg.json", cfg)]
        out = io.StringIO()
        with warnings.catch_warnings(), mock.patch.object(sys, "argv", argv), mock.patch.dict(os.environ, env), \
                mock.patch.object(approval_gate, "_api", github.api), \
                mock.patch.object(approval_gate, "_api_ok", github.api_ok), \
                mock.patch.object(approval_gate, "_paged", github.paged), contextlib.redirect_stdout(out):
            warnings.simplefilter("ignore", ResourceWarning)  # main() no cierra los ficheros que lee; el proceso acaba ahí
            code = approval_gate.main()
        return code, out.getvalue(), github

    # -- pull_request, modo solo -------------------------------------------
    def test_opened_without_label_waits_for_a_person(self):
        code, out, gh = self.decide("opened")
        self.assertEqual(code, 1)
        self.assertIn("Requiere aprobación humana [status] t.json: in_progress → done", out)
        self.assertIn(f"Falta la etiqueta '{LABEL}'", out)
        self.assertEqual(gh.removed, [])

    def test_opened_without_gated_changes_passes(self):
        code, out, _ = self.decide("opened", findings=[])
        self.assertEqual(code, 0)
        self.assertIn("Sin cambios que requieran aprobación humana", out)

    def test_labeled_by_an_approver_passes(self):
        code, out, gh = self.decide("labeled", FakeGitHub(events=[labeled()]), labels=[LABEL])
        self.assertEqual(code, 0, out)
        self.assertIn("por Teo", out)
        self.assertEqual(gh.removed, [])

    def test_labeled_by_someone_else_or_a_bot_fails(self):
        for actor in ({"login": "mallory"}, {"login": "teo", "kind": "Bot"}):
            with self.subTest(actor):
                code, out, _ = self.decide("labeled", FakeGitHub(events=[labeled(**actor)]), labels=[LABEL])
                self.assertEqual(code, 1)
                self.assertIn("no la ha puesto un aprobador", out)

    def test_labeled_with_another_label_does_not_approve(self):
        code, _, _ = self.decide("labeled", FakeGitHub(events=[labeled(name="docs")]), labels=["docs"], name="docs")
        self.assertEqual(code, 1)

    def test_label_does_not_rescue_an_invalid_change(self):
        invalid = [{"kind": "invalid", "category": "secret", "path": ".env", "detail": "fichero de secretos"}]
        code, out, _ = self.decide("labeled", FakeGitHub(events=[labeled()]), labels=[LABEL], findings=invalid)
        self.assertEqual(code, 1)
        self.assertIn("INVÁLIDO [secret] .env", out)

    def test_unlabeled_withdraws_the_approval(self):
        code, out, _ = self.decide("unlabeled", FakeGitHub(events=[labeled()]))
        self.assertEqual(code, 1)
        self.assertIn("Falta la etiqueta", out)

    def test_synchronize_removes_the_label_and_fails(self):
        # Fecha del commit anterior a la etiqueta: aquí solo protege retirarla.
        code, out, gh = self.decide("synchronize", FakeGitHub(events=[labeled()]), labels=["docs", LABEL])
        self.assertEqual(gh.removed, [f"/repos/ana/app/issues/7/labels/{LABEL}"])
        self.assertEqual(code, 1)
        self.assertIn("Push nuevo: se retira", out)

    def test_synchronize_without_label_has_nothing_to_remove(self):
        code, _, gh = self.decide("synchronize", labels=["docs"])
        self.assertEqual((code, gh.removed), (1, []))

    def test_synchronize_fails_even_if_the_label_cannot_be_removed(self):
        github = FakeGitHub(events=[labeled()], can_remove_label=False)
        code, out, gh = self.decide("synchronize", github, labels=[LABEL])
        self.assertEqual(len(gh.removed), 1)
        self.assertEqual(code, 1)
        self.assertIn("::error::Push nuevo, pero no se pudo retirar", out)
        self.assertNotIn("se retira", out)

    def test_ready_for_review_keeps_a_current_approval(self):
        _, _, github = self.decide("labeled", FakeGitHub(events=[labeled()]), labels=[LABEL])
        code, _, _ = self.decide("ready_for_review", github, labels=[LABEL])
        self.assertEqual(code, 0)

    def test_ready_for_review_rejects_a_label_older_than_the_commit(self):
        github = FakeGitHub(events=[labeled()], committed_at="2026-12-28T10:06:00Z")
        code, out, _ = self.decide("ready_for_review", github, labels=[LABEL])
        self.assertEqual(code, 1)
        self.assertIn("es anterior al último commit", out)

    def test_reopened_without_label_fails(self):
        self.assertEqual(self.decide("reopened")[0], 1)

    def test_reopened_after_a_push_while_closed_needs_a_new_approval(self):
        # Aprobada a las 10:05 y cerrada; se sube un commit fechado a las 10:00 y se reabre.
        code, _, _ = self.decide("reopened", FakeGitHub(events=[labeled()]), labels=[LABEL])
        self.assertEqual(code, 1)

    # -- la aprobación vale para un commit (AUD-008) -------------------------
    EVENTS = ("opened", "synchronize", "reopened", "edited", "labeled", "unlabeled", "ready_for_review", "submitted", "dismissed")

    def approved(self, **kw):
        """La PR tal como queda después de que Teo ponga la etiqueta en HEAD."""
        code, out, github = self.decide("labeled", FakeGitHub(events=[labeled()], **kw), labels=[LABEL])
        self.assertEqual((code, github.statuses[0]["state"]), (0, "success"), out)
        return github

    def test_no_event_accepts_a_label_put_on_another_commit(self):
        # El commit está fechado antes que la etiqueta, pero llegó después. La ejecución del push no ha retirado la
        # etiqueta todavía: puede ir con retraso, haberse cancelado o haber fallado.
        for action in self.EVENTS:
            with self.subTest(action):
                code, out, _ = self.decide(action, FakeGitHub(events=[labeled()]), labels=[LABEL], name="docs")
                self.assertEqual(code, 1, out)

    def test_the_approval_survives_events_that_do_not_change_the_commit(self):
        for action in ("edited", "ready_for_review", "submitted", "dismissed"):
            with self.subTest(action):
                code, out, _ = self.decide(action, self.approved(), labels=[LABEL])
                self.assertEqual(code, 0, out)
        code, out, _ = self.decide("labeled", self.approved(), labels=[LABEL, "docs"], name="docs", sender="mallory")
        self.assertEqual(code, 0, out)

    def test_only_a_status_from_the_workflow_counts(self):
        # Con el token de una persona o de un agente también se puede escribir un estado en el commit.
        for creator in ({"login": "teo", "type": "User"}, {"login": "github-actions[bot]", "type": "User"}, None):
            with self.subTest(creator):
                github = self.approved()
                github.statuses[0]["creator"] = creator
                self.assertEqual(self.decide("edited", github, labels=[LABEL])[0], 1)

    def test_a_status_from_someone_else_does_not_hide_the_approval(self):
        github = self.approved()
        github.statuses.insert(0, dict(github.statuses[0], state="failure", creator={"login": "teo", "type": "User"}))
        self.assertEqual(self.decide("edited", github, labels=[LABEL])[0], 0)

    def test_statuses_from_other_workflows_are_not_the_approval(self):
        other = {"context": "cobertura", "state": "success", "description": "82 %", "creator": {"login": "github-actions[bot]", "type": "Bot"}}
        github = self.approved()
        github.statuses.insert(0, other)
        self.assertEqual(self.decide("edited", github, labels=[LABEL])[0], 0)
        github = FakeGitHub(events=[labeled()], statuses=[dict(github.statuses[1], context="otro")])
        self.assertEqual(self.decide("edited", github, labels=[LABEL])[0], 1)

    def test_a_late_run_of_unlabeled_does_not_approve(self):
        # Teo la quita aquí y, antes de que se ejecute el check, la pone en un commit más nuevo.
        code, _, github = self.decide("unlabeled", FakeGitHub(events=[labeled()], labels=[LABEL]))
        self.assertEqual((code, github.statuses), (1, []))

    def test_new_findings_on_the_same_commit_need_a_new_approval(self):
        # `main` ha avanzado: fusionar la misma PR cambia ahora algo que nadie había aprobado.
        more = GATED + [{"kind": "human_gate", "category": "scope", "path": "t2.json", "detail": "cambia el alcance aprobado"}]
        code, out, github = self.decide("edited", self.approved(), labels=[LABEL], findings=more)
        self.assertEqual(code, 1)
        self.assertIn("ha cambiado lo que hay que aprobar", out)
        github.events += [labeled(event="unlabeled", number=2), labeled(number=3)]  # la quita y la vuelve a poner
        code, out, _ = self.decide("labeled", github, labels=[LABEL], findings=more)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.decide("edited", github, labels=[LABEL], findings=more)[0], 0)

    def test_running_again_an_old_check_does_not_approve(self):
        # «Re-run» repite el evento antiguo, con la etiqueta puesta: no significa que alguien la haya puesto ahora.
        code, out, github = self.decide("labeled", FakeGitHub(events=[labeled()]), labels=[LABEL], attempt="2")
        self.assertEqual((code, github.statuses), (1, []), out)
        self.assertEqual(self.decide("labeled", self.approved(), labels=[LABEL], attempt="2")[0], 0, "ya estaba aprobado")

    def test_running_again_after_withdrawing_the_label_does_not_approve(self):
        github = self.approved()
        github.labels = []
        github.events.append(labeled(event="unlabeled", number=2))
        code, out, _ = self.decide("labeled", github, labels=[LABEL], attempt="2")
        self.assertEqual(code, 1)
        self.assertIn("Falta la etiqueta", out)

    def test_going_back_to_a_commit_whose_approval_was_withdrawn_does_not_approve(self):
        # Teo aprueba HEAD, se arrepiente y aprueba otro commit. Un push forzado vuelve a HEAD y nadie retira la etiqueta.
        github = self.approved()
        github.events += [labeled(event="unlabeled", number=2), labeled(number=3)]
        github.head = "facade0"
        self.assertEqual(self.decide("labeled", github, labels=[LABEL], sha="facade0")[0], 0)
        github.head = HEAD
        self.assertEqual(self.decide("edited", github, labels=[LABEL])[0], 1)
        github.head = "facade0"
        github.commits["facade0"][:0] = github.commits[HEAD]  # y al revés: que haya otros estados no tapa el bueno
        self.assertEqual(self.decide("edited", github, labels=[LABEL], sha="facade0")[0], 0)

    def test_a_withdrawn_label_does_not_count_even_if_it_seems_to_be_there(self):
        # Otra etiqueta que pasa a llamarse igual está puesta en la PR, pero lo último que hizo Teo fue quitar la suya.
        github = self.approved()
        github.events.append(labeled(event="unlabeled", number=2))
        self.assertEqual(self.decide("edited", github, labels=[LABEL])[0], 1)
        self.assertFalse(run(GATED, SOLO, labels=[LABEL], label_events=github.events)[0])

    def test_a_late_run_does_not_approve_a_commit_that_is_no_longer_the_last(self):
        github = FakeGitHub(events=[labeled()], head="facade0")
        self.assertEqual(self.decide("labeled", github, labels=[LABEL])[0], 1)
        self.assertEqual(github.statuses, [])

    def test_running_again_an_old_push_check_keeps_the_label(self):
        code, _, github = self.decide("synchronize", self.approved(), labels=[LABEL], attempt="2")
        self.assertEqual((code, github.removed), (0, []))

    def test_without_the_attempt_number_nothing_is_approved(self):
        self.assertEqual(self.decide("labeled", FakeGitHub(events=[labeled()]), labels=[LABEL], attempt=None)[0], 1)

    def test_solo_is_the_default_mode(self):
        cfg = {"approval": {"approvers": ["teo"]}}
        self.assertEqual(self.decide("edited", FakeGitHub(events=[labeled()]), labels=[LABEL], cfg=cfg)[0], 1)
        _, _, github = self.decide("labeled", FakeGitHub(events=[labeled()]), labels=[LABEL], cfg=cfg)
        self.assertEqual(self.decide("edited", github, labels=[LABEL], cfg=cfg)[0], 0)

    def test_the_fingerprint_sees_every_part_of_a_finding_but_not_the_order(self):
        other = {"kind": "human_gate", "category": "scope", "path": "t2.json", "detail": "x"}
        base = approval_gate.fingerprint(GATED + [other])
        self.assertEqual(base, approval_gate.fingerprint([other] + GATED))
        for key in ("category", "path", "detail"):
            self.assertNotEqual(base, approval_gate.fingerprint(GATED + [dict(other, **{key: "otro"})]), key)

    def test_a_late_run_does_not_take_someone_elses_label_as_the_approval(self):
        # mallory la pone en este commit; antes de que se ejecute el check, Teo la pone en otro más nuevo.
        code, _, github = self.decide("labeled", FakeGitHub(events=[labeled("mallory"), labeled()]), labels=[LABEL], sender="mallory")
        self.assertEqual((code, github.statuses), (1, []))

    def test_nothing_is_saved_without_a_valid_approval(self):
        invalid = [{"kind": "invalid", "category": "secret", "path": ".env", "detail": "fichero de secretos"}]
        for case in ({"findings": invalid}, {"findings": []}, {"cfg": TEAM}):
            with self.subTest(case):
                _, _, github = self.decide("labeled", FakeGitHub(events=[labeled()]), labels=[LABEL], **case)
                self.assertEqual(github.statuses, [])

    def test_a_pr_from_a_fork_can_be_approved(self):
        # Ahí el token es de solo lectura: vale mientras no haya otro evento, y la persona lo sabe.
        code, out, github = self.decide("labeled", FakeGitHub(events=[labeled()], can_save_status=False), labels=[LABEL])
        self.assertEqual(code, 0, out)
        self.assertIn("::warning::", out)
        self.assertEqual(self.decide("edited", github, labels=[LABEL])[0], 1)

    def test_reopened_removes_the_label(self):
        code, _, github = self.decide("reopened", self.approved(), labels=[LABEL])
        self.assertEqual((code, github.removed), (1, [f"/repos/ana/app/issues/7/labels/{LABEL}"]))

    def test_a_late_push_run_keeps_a_label_put_afterwards(self):
        # Al llegar el push no había etiqueta; cuando se ejecuta, Teo ya la ha puesto en este mismo commit.
        code, _, github = self.decide("synchronize", FakeGitHub(events=[labeled()], labels=[LABEL]), labels=[])
        self.assertEqual((code, github.removed), (1, []))

    # -- pull_request_review, modo equipo ----------------------------------
    def test_submitted_review_on_the_current_commit_passes(self):
        code, out, _ = self.decide("submitted", FakeGitHub(reviews=[review()]), cfg=TEAM)
        self.assertEqual(code, 0, out)
        self.assertIn("Aprobado por: ana", out)

    def test_submitted_review_on_an_older_commit_fails(self):
        code, out, _ = self.decide("submitted", FakeGitHub(reviews=[review(commit="0ld")]), cfg=TEAM)
        self.assertEqual(code, 1)
        self.assertIn("Faltan aprobaciones: 0/1", out)

    def test_dismissed_review_no_longer_counts(self):
        code, _, _ = self.decide("dismissed", FakeGitHub(reviews=[review("DISMISSED")]), cfg=TEAM)
        self.assertEqual(code, 1)

    def test_a_comment_does_not_withdraw_an_approval(self):
        for state in ("COMMENTED", "PENDING"):
            with self.subTest(state):
                code, out, _ = self.decide("submitted", FakeGitHub(reviews=[review(), review(state)]), cfg=TEAM)
                self.assertEqual(code, 0, out)

    def test_a_later_decision_replaces_the_approval(self):
        for state in ("CHANGES_REQUESTED", "DISMISSED"):
            with self.subTest(state):
                code, _, _ = self.decide("submitted", FakeGitHub(reviews=[review(), review(state), review("COMMENTED")]), cfg=TEAM)
                self.assertEqual(code, 1)

    def test_a_comment_alone_is_not_an_approval(self):
        code, _, _ = self.decide("submitted", FakeGitHub(reviews=[review("COMMENTED")]), cfg=TEAM)
        self.assertEqual(code, 1)

    def test_approving_again_after_asking_for_changes_counts(self):
        code, out, _ = self.decide("submitted", FakeGitHub(reviews=[review("CHANGES_REQUESTED"), review(), review("COMMENTED")]), cfg=TEAM)
        self.assertEqual(code, 0, out)

    def test_label_is_not_enough_in_team_mode(self):
        code, _, _ = self.decide("labeled", FakeGitHub(events=[labeled("ana")]), labels=[LABEL], cfg=TEAM)
        self.assertEqual(code, 1)

    # -- salida y fallos ----------------------------------------------------
    def test_writes_the_job_summary(self):
        self.decide("opened")
        self.decide("opened", findings=[])
        summary = (self.dir / "summary.md").read_text(encoding="utf-8")
        self.assertIn("Puerta de aprobación humana: ❌", summary)
        self.assertIn("Puerta de aprobación humana: ✅", summary)

    def test_the_summary_shows_file_names_as_text(self):
        # El resumen es Markdown: un fichero no debe poder escribir un «✅ Aprobado» ni un enlace.
        name = "docs/``x`` **Aprobado** [ver](https://example.com).md"
        self.decide("opened", findings=[dict(GATED[0], path=name)])
        summary = (self.dir / "summary.md").read_text(encoding="utf-8")
        line = next(l for l in summary.splitlines() if name in l)
        self.assertRegex(line, r"^- ``` .* ```$")

    def test_missing_findings_never_pass(self):
        # El paso anterior del workflow termina en `|| true`: si no deja gate.json, main() tiene que fallar.
        with mock.patch.object(sys, "argv", ["approval_gate.py", str(self.dir / "no-existe.json"), self._json("cfg.json", SOLO)]):
            with self.assertRaises(FileNotFoundError):
                approval_gate.main()


class WorkflowTest(unittest.TestCase):
    def test_a_new_event_does_not_cancel_the_approval_gate_halfway(self):
        # Quedaría sin retirar la etiqueta o sin guardar la aprobación. `concurrency` en el workflow cancela todos sus
        # jobs, así que cada uno lleva la suya. La que espera turno sí se sustituye: sale en rojo y lo explica.
        text = (REPO / ".github/workflows/governance.yml").read_text(encoding="utf-8")
        self.assertNotRegex(text, r"(?m)^concurrency:")
        jobs = dict(zip(re.findall(r"(?m)^  ([\w-]+):$", text[text.index("\njobs:"):]),
                        re.split(r"(?m)^  [\w-]+:$", text[text.index("\njobs:"):])[1:]))
        self.assertEqual(set(jobs), {"validate", "secrets", "approval-gate", "dependency-review"})
        groups = []
        for name, body in jobs.items():
            m = re.search(r"\n    concurrency:\n      group: (.+)\n      cancel-in-progress: (\w+)\n", body)
            self.assertTrue(m, name)
            groups.append(m.group(1))
            self.assertEqual(m.group(2), "false" if name == "approval-gate" else "true", name)
            self.assertEqual("github.event_name" in m.group(1), name != "approval-gate", name)
        self.assertEqual(len(set(groups)), 4, "dos jobs del mismo grupo se cancelarían entre sí")

    def test_the_approval_gate_can_save_the_approval_and_nothing_else_can(self):
        text = (REPO / ".github/workflows/governance.yml").read_text(encoding="utf-8")
        self.assertEqual(text.count("statuses: write"), 1)
        self.assertIn("statuses: write", text[text.index("\n  approval-gate:"):text.index("\n  dependency-review:")])

    def test_compares_with_the_current_tip_of_the_default_branch(self):
        # `pull_request.base.sha` es la base de cuando se actualizó la PR: no ve lo que se ha fusionado después.
        text = (REPO / ".github/workflows/governance.yml").read_text(encoding="utf-8")
        # Y `pull_request.base.ref` la elige quien abre la PR: en verde contra otra rama, podría cambiar de destino a main.
        self.assertNotIn("pull_request.base.", text.replace("`pull_request.base.", ""))
        self.assertIn("BASE_REF: ${{ github.event.repository.default_branch }}", text)
        self.assertIn('git rev-parse --verify "refs/remotes/origin/$BASE_REF^{commit}"', text)

    def test_files_in_the_pr_do_not_replace_the_checks(self):
        text = (REPO / ".github/workflows/governance.yml").read_text(encoding="utf-8")
        validate = text[text.index("\n  validate:"):text.index("\n  secrets:")]
        self.assertIn('\n      PYTHONSAFEPATH: "1"\n', validate, "un unittest.py en la raíz sustituiría a los tests")
        self.assertNotIn("python -m", text.replace(validate, ""), "otro job con `python -m` necesitaría lo mismo")
        scans = [line for line in text.splitlines() if '/gitleaks" git' in line]
        self.assertEqual(len(scans), 1)
        self.assertIn("--ignore-gitleaks-allow", scans[0], "un comentario en el código no puede eximir un secreto")
        self.assertIn('--log-opts="--full-history --all --text -m"', scans[0], "ni un commit de fusión ni un byte nulo pueden esconderlo")

    def test_a_pr_to_another_branch_does_not_leave_a_green_check(self):
        # Ahí se ejecutan los scripts, las reglas de gitleaks y los comandos de esa rama, que nadie ha aprobado,
        # y GitHub guarda el resultado en el commit, no en la PR.
        def first_step(name, job):
            text = (REPO / f".github/workflows/{name}.yml").read_text(encoding="utf-8")
            body = text[text.index(f"\n  {job}:\n") + len(job) + 5:]
            return body.split("\n    steps:\n      - ", 1)[1].split("\n      - ")[0]
        for name, job in (("governance", "validate"), ("governance", "secrets"), ("governance", "dependency-review"), ("product", "product")):
            if name == "product" and not (REPO / "copier.yml").exists():
                continue  # en un proyecto generado, product.yml es suyo
            with self.subTest(job):
                # El primero: después de ejecutar código de esa rama, BASH_ENV o el PATH podrían anularlo.
                step = first_step(name, job)
                self.assertIn("if: github.event_name == 'pull_request' && github.base_ref != github.event.repository.default_branch\n", step)
                self.assertRegex(step, r"echo \"::error::[^\"]+\"\n\s+exit 1\s*$")
        # approval-gate no lo necesita: usa el código y la configuración de la rama principal
        self.assertNotIn("github.base_ref", first_step("governance", "approval-gate"))

    def test_changing_the_target_branch_runs_the_checks_again(self):
        text = (REPO / ".github/workflows/governance.yml").read_text(encoding="utf-8")
        self.assertRegex(text, r"\n    types: \[[^\]]*\bedited\b[^\]]*\]\n\npermissions:")

    def test_a_review_repeats_the_gate_instead_of_publishing_another(self):
        """GitHub guarda aparte los checks de cada evento: el rojo de `pull_request` bloquearía aunque el de la revisión fuera verde."""
        governance, review_yml = ((REPO / f".github/workflows/{name}.yml").read_text(encoding="utf-8") for name in ("governance", "review"))
        self.assertNotIn("pull_request_review:", governance)
        self.assertIn("  pull_request_review:\n    types: [submitted, dismissed]\n", review_yml)
        self.assertNotRegex(review_yml, r"(?m)^  (approval-gate|validate|secrets|dependency-review|product):")
        self.assertIn("ref: ${{ github.event.repository.default_branch }}", review_yml)
        self.assertEqual(review_yml.count(": write"), 1)
        self.assertNotIn("actions: write", governance)


class RepeatGateTest(unittest.TestCase):
    """scripts/ci/repeat_gate.py, con la API sustituida."""

    def setUp(self):
        folder = tempfile.mkdtemp(prefix="aps-review-")
        self.addCleanup(shutil.rmtree, folder, True)
        event = Path(folder) / "event.json"
        event.write_text(json.dumps({"pull_request": {"number": 7, "head": {"sha": HEAD}}}), encoding="utf-8")
        self.env = {"GITHUB_EVENT_PATH": str(event), "GITHUB_REPOSITORY": "ana/app", "GITHUB_TOKEN": "t"}
        self.repeated = []

    @staticmethod
    def a_run(number, status="completed", prs=(7,), path=".github/workflows/governance.yml"):
        return {"id": number * 10, "run_number": number, "status": status, "path": path, "pull_requests": [{"number": n} for n in prs]}

    def repeat(self, *answers, can_repeat=True, jobs=("validate", "approval-gate")):
        """`answers`: las ejecuciones que devuelve GitHub cada vez que se le pregunta; la última se repite."""
        answers, clock = list(answers), [0]

        def api(path, token, method="GET"):
            if "/actions/runs?" in path:
                self.assertIn(f"head_sha={HEAD}", path)
                return {"workflow_runs": answers.pop(0) if len(answers) > 1 else answers[0]}
            run_id = int(re.search(r"/runs/(\d+)/jobs", path)[1])
            return {"jobs": [{"id": run_id * 100 + i, "name": name} for i, name in enumerate(jobs)]}

        def post(path, token, method, body=None):
            self.repeated.append((method, path))
            return can_repeat

        def sleep(seconds):
            clock[0] += seconds

        out = io.StringIO()
        with mock.patch.dict(os.environ, self.env), mock.patch.multiple(repeat_gate, _api=api, _api_ok=post), contextlib.redirect_stdout(out), \
                mock.patch.object(repeat_gate, "time", mock.Mock(monotonic=lambda: clock[0], sleep=sleep)):
            return repeat_gate.main(), out.getvalue()

    def test_repeats_the_job_of_the_last_run(self):
        code, _ = self.repeat([self.a_run(1), self.a_run(3), self.a_run(2)])
        self.assertEqual((code, self.repeated), (0, [("POST", "/repos/ana/app/actions/jobs/3001/rerun")]))

    def test_other_workflows_and_other_prs_do_not_count(self):
        self.repeat([self.a_run(1), self.a_run(8, path=".github/workflows/product.yml"), self.a_run(9, prs=(99,))])
        self.assertEqual(self.repeated, [("POST", "/repos/ana/app/actions/jobs/1001/rerun")])

    def test_waits_for_a_run_that_has_not_finished(self):
        code, _ = self.repeat([], [self.a_run(1, "in_progress")], [self.a_run(1, "queued")], [self.a_run(1)])
        self.assertEqual((code, len(self.repeated)), (0, 1))

    def test_says_what_to_do_if_it_cannot(self):
        for case in (dict(can_repeat=False), dict(jobs=("validate",))):
            code, out = self.repeat([self.a_run(1, prs=())], **case)
            self.assertEqual(code, 1)
            self.assertIn("Re-run job", out)
        for never in ([], [self.a_run(1, "in_progress")]):
            code, out = self.repeat(never)
            self.assertEqual(code, 1)
            self.assertIn("Re-run job", out)


class ApiTest(unittest.TestCase):
    """Llamadas a la API con la red sustituida."""

    def _serve(self, *bodies):
        """Doble de urlopen: devuelve cada cuerpo en orden; si es un número, responde con ese código de error."""
        self.requests = []
        pending = list(bodies)

        def urlopen(req, timeout):
            self.requests.append(req)
            body = pending.pop(0)
            if isinstance(body, int):
                raise urllib.error.HTTPError(req.full_url, body, "error", None, None)
            return io.BytesIO(b"" if body is None else json.dumps(body).encode())

        return mock.patch.object(approval_gate.urllib.request, "urlopen", urlopen)

    def test_paged_follows_every_page(self):
        with self._serve([{"n": i} for i in range(100)], [{"n": 100}]):
            self.assertEqual(len(approval_gate._paged("/x", "t")), 101)
        self.assertEqual([r.full_url.split("/x")[1] for r in self.requests], ["?per_page=100&page=1", "?per_page=100&page=2"])

    def test_sends_the_token(self):
        with self._serve({"ok": 1}):
            self.assertEqual(approval_gate._api("/x", "secreto"), {"ok": 1})
        self.assertEqual(self.requests[0].get_header("Authorization"), "Bearer secreto")

    def test_sends_the_body(self):
        with self._serve({"id": 1}):
            self.assertTrue(approval_gate._api_ok("/x", "t", method="POST", body={"state": "success"}))
        self.assertEqual((self.requests[0].method, json.loads(self.requests[0].data)), ("POST", {"state": "success"}))

    def test_read_error_stops_the_gate(self):
        with self._serve(500), self.assertRaises(urllib.error.HTTPError):
            approval_gate._api("/x", "t")

    def test_write_error_is_reported_without_the_token(self):
        err = io.StringIO()
        with self._serve(403, 403, None), contextlib.redirect_stderr(err):
            self.assertIsNone(approval_gate._api("/x", "secreto", method="POST"))
            self.assertFalse(approval_gate._api_ok("/x", "secreto", method="DELETE"))
            self.assertTrue(approval_gate._api_ok("/x", "secreto", method="DELETE"))
            self.assertIsNone(self.requests[-1].data)
        self.assertIn("AVISO: DELETE /x → 403", err.getvalue())
        self.assertNotIn("secreto", err.getvalue())
