"""El tablero externo: qué se enseña de cada tarea, el conector de Trello y quién puede usar su token."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import REPO, TempProject, default_config, task  # noqa: E402

from apslib import board, github, rules  # noqa: E402
from apslib.project import Project  # noqa: E402

COLUMNS = default_config()["board"]["columns"]
PATH = "docs/06-delivery/tasks/TASK-001.json"
SECRET = "ATTAsecreto123"
ENV = {"BOARD_KEY": "clave123", "BOARD_TOKEN": SECRET, "GITHUB_REPOSITORY_ID": "77"}


def configure(project, board):
    project.write_json("ai-project.json", {**default_config(), "board": board})


def run(project, *args, **env):
    return subprocess.run([sys.executable, *args], cwd=project.dir, env={**os.environ, **env}, capture_output=True, text=True)


class CardsTest(unittest.TestCase):
    """La tarjeta enseña lo que hay en la rama principal, y de las demás solo si el trabajo está en marcha."""

    def setUp(self):
        self.p = TempProject(git=True)
        self.addCleanup(self.p.cleanup)
        self.clock = 1_700_000_000
        self.commit("main", TASK_001=dict(status="ready", title="Ver el calendario"))

    def commit(self, branch, parent="main", **tasks):
        """Un commit más tarde que el anterior. Las ramas se dejan como las que trae `git fetch`."""
        self.clock += 60
        with mock.patch.dict(os.environ, GIT_COMMITTER_DATE=f"{self.clock} +0000", GIT_AUTHOR_DATE=f"{self.clock} +0000"):
            self.p.git("checkout", "-q", "main")
            remote = f"refs/remotes/origin/{branch}"
            if branch != "main":
                exists = self.p.git("for-each-ref", remote).strip()
                self.p.git("checkout", "-q", "-B", branch, remote if exists else parent)
            for name, data in tasks.items():
                path = f"docs/06-delivery/tasks/{name.replace('_', '-')}.json"
                self.p.write(path, data if isinstance(data, str) else json.dumps(task(**{"id": name.replace("_", "-"), **data}), ensure_ascii=False))
            self.p.commit_all()
            if branch != "main":
                self.p.git("update-ref", remote, "HEAD")
                self.p.git("checkout", "-q", "main")
                self.p.git("branch", "-q", "-D", branch)

    def cards(self):
        cards, self.notes = board.cards(Project.load(self.p.dir))
        return {c.id: (c.title, c.status, c.branch) for c in cards}

    def test_work_in_progress_comes_from_its_branch(self):
        self.assertEqual(self.cards(), {"TASK-001": ("Ver el calendario", "ready", "")})
        self.commit("task/uno", TASK_001=dict(status="in_progress", title="Título sin revisar"))
        self.assertEqual(self.cards(), {"TASK-001": ("Ver el calendario", "in_progress", "task/uno")})

    def test_a_branch_cannot_show_a_decision_of_a_person(self):
        self.commit("task/uno", TASK_001=dict(status="done"))
        self.assertEqual(self.cards()["TASK-001"][1], "human_review")
        self.commit("main", TASK_001=dict(status="blocked"))
        self.commit("task/uno", TASK_001=dict(status="ready"))
        self.assertEqual(self.cards()["TASK-001"][1], "blocked")

    def test_the_latest_change_wins(self):
        self.commit("task/uno", TASK_001=dict(status="in_progress"))
        self.commit("task/dos", TASK_001=dict(status="blocked"))
        self.assertEqual(self.cards()["TASK-001"][1:], ("blocked", "task/dos"))
        self.commit("task/uno", TASK_001=dict(status="automated_validation"))
        self.assertEqual(self.cards()["TASK-001"][1:], ("automated_validation", "task/uno"))
        # Fusionar con squash deja viva la rama, que ya no cuenta.
        self.commit("main", TASK_001=dict(status="done"))
        self.assertEqual(self.cards()["TASK-001"][1:], ("done", ""))

    def test_a_branch_that_does_not_touch_the_task_does_not_count(self):
        self.commit("vieja", TASK_002=dict(status="backlog", title="Aún sin aprobar"))
        self.commit("main", TASK_001=dict(status="done", title="Ver el calendario"))
        self.assertEqual(self.cards(), {"TASK-001": ("Ver el calendario", "done", "")})

    def test_a_malformed_task_is_told_and_skipped(self):
        for number, text in enumerate(("{", "[]", "[" * 100_000, json.dumps(task(id="TASK-001", status=["done"])), json.dumps(dict(task(id="TASK-001"), id="::error::x"))), 2):
            self.commit("main", **{f"TASK_00{number}": text})
        self.assertEqual(list(self.cards()), ["TASK-001"])
        self.assertEqual(len(self.notes), 5, self.notes)
        for text in ("{", '{"status": ["in_progress"]}', '{"status": "inventado"}', json.dumps(task(id="TASK-001", status="in_progress", description="x" * board.MAX_BYTES))):
            self.commit("task/uno", TASK_001=text)
            self.assertEqual(self.cards()["TASK-001"][1], "ready", text[:40])

    def test_a_finished_task_is_not_reopened_by_a_branch(self):
        self.commit("main", TASK_001=dict(status="done"))
        self.commit("task/uno", TASK_001=dict(status="in_progress"))
        self.assertEqual(self.cards()["TASK-001"][1:], ("done", ""))

    def test_a_date_in_the_future_is_false(self):
        for branch in ("task/uno", "task/dos"):
            self.clock = 4_000_000_000 if branch == "task/uno" else 1_700_001_000
            self.commit(branch, TASK_001=dict(status="blocked" if branch == "task/uno" else "in_progress"))
        with mock.patch.object(board, "MAX_BRANCHES", 1):  # tampoco le quita el sitio a otra
            self.assertEqual(self.cards()["TASK-001"][1:], ("in_progress", "task/dos"))

    def test_the_name_of_a_branch_is_never_an_option_of_git(self):
        """git admite espacios Unicode en los nombres: al separarlos por ahí, el resto era una opción que escribía ficheros."""
        target = self.p.dir.with_suffix(".victima")
        self.addCleanup(target.unlink)
        target.write_text("intacto", encoding="utf-8")
        self.commit("task/uno", TASK_001=dict(status="in_progress"))
        sha = self.p.git("rev-parse", "refs/remotes/origin/task/uno").strip()
        self.p.git("update-ref", "-d", "refs/remotes/origin/task/uno")
        for name in (f"a\u3000--output={target}", "a\u3000v9", "a\u2028b", "--output=x"):
            self.p.git("update-ref", f"refs/remotes/origin/{name}", sha)
        for tag in (f"--output={target}", "v9"):
            self.p.git("update-ref", f"refs/tags/{tag}", sha)
        self.assertEqual(self.cards()["TASK-001"][1], "in_progress")
        self.assertEqual(target.read_text(encoding="utf-8"), "intacto")

    def test_a_task_that_is_not_a_file_is_not_opened(self):
        """Un submódulo en su lugar: `git show` volcaba el commit entero al que apunta."""
        self.commit("task/uno", TASK_001=dict(status="in_progress"))
        sha = self.p.git("rev-parse", "refs/remotes/origin/task/uno").strip()
        self.p.git("checkout", "-q", "--detach", sha)
        self.p.git("update-index", "--cacheinfo", f"160000,{sha},{PATH}")
        self.p.git("commit", "-qm", "submódulo")
        self.p.git("update-ref", "refs/remotes/origin/task/uno", "HEAD")
        self.p.git("checkout", "-qf", "main")
        self.assertEqual(self.cards()["TASK-001"][1:], ("ready", ""))

    def test_slow_branches_do_not_stop_the_board(self):
        self.commit("task/uno", TASK_001=dict(status="in_progress"))
        cards, notes = board.cards(Project.load(self.p.dir), seconds=0)
        self.assertEqual([c.status for c in cards], ["ready"])
        self.assertIn("tarda demasiado", notes[0])

    def test_the_command_reads_the_main_branch_from_any_other(self):
        self.p.git("checkout", "-q", "-b", "task/uno")
        self.p.write(PATH, json.dumps(task(id="TASK-001", status="done", title="Título sin revisar")))
        self.p.commit_all()
        out = run(self.p, "scripts/aps.py", "board").stdout
        self.assertIn("no sé cuál es la rama principal", out)
        self.p.git("update-ref", "refs/remotes/origin/main", "main")
        out = run(self.p, "scripts/aps.py", "board").stdout
        self.assertRegex(out, r"Lista para empezar +TASK-001 · Ver el calendario")
        self.assertIn("en origin/main", out)

    def test_the_command_shows_it_without_a_board(self):
        self.commit("task/uno", TASK_001=dict(status="in_progress"))
        out = run(self.p, "scripts/aps.py", "board")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertRegex(out.stdout, r"En curso +TASK-001 · Ver el calendario  \(rama task/uno\)")
        self.assertIn("No hay ningún tablero configurado", out.stdout)


class FakeTrello(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, data, code=200, **headers):
        body = json.dumps(data).encode()
        self.send_response(code)
        for name, value in {"Content-Length": str(len(body)), **headers}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def handle_any(self):
        s, url = self.server, urlsplit(self.path)
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        s.seen.append((self.command, self.path, body))
        if s.failures:
            code, headers = s.failures.pop(0)
            return self.answer({"message": f"invalid token {SECRET}"}, code, **headers)
        if self.headers.get("Authorization") != f'OAuth oauth_consumer_key="clave123", oauth_token="{SECRET}"':
            return self.answer("invalid key", 401)
        route = (self.command, url.path)
        if route == ("GET", "/boards/AbCd1234"):
            return self.answer({"id": "b1", "name": "Mi tablero"})
        if route == ("GET", "/boards/b1/lists"):
            return self.answer(s.lists)
        if route == ("GET", "/boards/b1/cards"):
            cards = sorted(s.cards, key=lambda c: c["id"], reverse=True)
            if s.pages:
                cards = [c for c in cards if c["id"] < query.get("before", "z")]
            return self.answer(cards[: int(query["limit"])])
        if route == ("POST", "/lists"):
            s.lists.append({"id": f"l{len(s.lists) + 1}", "name": body["name"]})
            return self.answer(s.lists[-1])
        if route == ("POST", "/cards"):
            s.cards.append({"id": f"c{len(s.cards) + 1:03}", "closed": False, **body})
            return self.answer(s.cards[-1])
        if self.command == "PUT" and url.path.startswith("/cards/"):
            card = next(c for c in s.cards if c["id"] == url.path.rsplit("/", 1)[1])
            card.update(body)
            return self.answer(card)
        return self.answer("no existe", 404)

    do_GET = do_POST = do_PUT = do_DELETE = handle_any


class TrelloTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeTrello)
        self.server.seen, self.server.failures, self.server.pages = [], [], True
        self.server.lists, self.server.cards = [{"id": "l1", "name": "Backlog"}, {"id": "l2", "name": "En Curso "}], []
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.sync = board.load_connector(REPO, "trello")
        self.api = self.sync.__globals__
        self.api.update(API=f"http://127.0.0.1:{self.server.server_address[1]}", PAUSE_SECONDS=0)
        patch = mock.patch.dict(os.environ, no_proxy="*")
        patch.start()
        self.addCleanup(patch.stop)

    def run_sync(self, *states, env=ENV, columns=COLUMNS, url="https://trello.com/b/AbCd1234/mi-tablero"):
        cards = [board.Card(f"TASK-{n:03}", f"Tarea {n}", state, f"docs/tareas/TASK-{n:03}.json") for n, state in enumerate(states, 1)]
        self.server.seen.clear()
        done = self.sync(cards, columns, url, "https://github.com/yo/app/blob/HEAD/", env)
        self.assertNotIn(SECRET, unquote(json.dumps(self.server.seen)) + str(done))
        return done

    def board(self):
        names = {item["id"]: item["name"].strip() for item in self.server.lists}
        return [(c["name"], names[c["idList"]]) for c in self.server.cards]

    def writes(self):
        return [s for s in self.server.seen if s[0] != "GET"]

    def test_it_creates_what_is_missing_and_nothing_else(self):
        self.run_sync("ready", "in_progress")
        self.assertEqual(self.board(), [("TASK-001 · Tarea 1", "Lista para empezar"), ("TASK-002 · Tarea 2", "En Curso")])
        self.assertEqual([item["name"].strip() for item in self.server.lists][:3], ["Backlog", "En Curso", "Por definir"])
        self.assertEqual(len(self.server.lists), 8)
        self.assertIn("https://github.com/yo/app/blob/HEAD/docs/tareas/TASK-001.json", self.server.cards[0]["desc"])
        self.assertEqual((self.run_sync("ready", "in_progress"), self.writes()), ([], []))

    def test_it_moves_the_card_and_keeps_what_the_person_wrote(self):
        self.run_sync("ready")
        self.server.cards[0].update(name="TASK-001 · Otro nombre", desc="Mis notas")
        self.assertEqual(self.run_sync("done"), ["TASK-001: pasa a «Hecho»"])
        self.assertEqual((self.board(), self.server.cards[0]["desc"]), ([("TASK-001 · Tarea 1", "Hecho")], "Mis notas"))

    def test_other_cards_and_archived_ones_are_left_alone(self):
        self.run_sync("ready", "ready")
        self.server.cards[0]["closed"] = True
        self.server.cards += [{"id": f"x{n}", "name": name, "idList": "l1", "closed": False} for n, name in enumerate(("Comprar pan", "TASK-0022 x", "Revisar TASK-003", "TASK-004-bis"))]
        before = json.dumps(self.server.cards)
        self.assertEqual((self.run_sync("done", "ready"), json.dumps(self.server.cards)), ([], before))

    def test_two_projects_can_share_a_board(self):
        """Todos tienen una TASK-001. El número del repositorio no cambia si se renombra."""
        self.run_sync("ready")
        self.assertTrue(self.server.cards[0]["desc"].endswith("[aps:77]"))
        self.run_sync("done", env={**ENV, "GITHUB_REPOSITORY_ID": "88"})
        self.assertEqual([column for _, column in self.board()], ["Lista para empezar", "Hecho"])
        self.assertEqual((self.run_sync("ready"), self.writes()), ([], []))

    def test_a_repeated_card_uses_the_oldest_open_one(self):
        self.run_sync("ready")
        self.server.cards += [{**self.server.cards[0], "id": "c000", "closed": True}, {**self.server.cards[0], "id": "c009"}]
        self.run_sync("done")
        self.assertEqual([w[1] for w in self.writes()], ["/cards/c001"])

    def test_several_states_can_share_a_column(self):
        columns = {**dict.fromkeys(COLUMNS, "Doing"), "backlog": "To do", "done": "Done"}
        self.run_sync("backlog", "human_review", "blocked", "done", columns=columns)
        self.assertEqual([column for _, column in self.board()], ["To do", "Doing", "Doing", "Done"])
        self.assertEqual(len(self.server.lists), 5)

    def test_a_board_with_many_cards_is_read_whole(self):
        self.run_sync(*["ready"] * 7)
        self.api["PAGE"] = 3
        self.assertEqual((self.run_sync(*["ready"] * 7), self.writes()), ([], []))
        self.server.pages = False  # si Trello no diera la página siguiente, no se puede saber qué falta
        with self.assertRaisesRegex(board.BoardError, "no se han podido leer todas"):
            self.run_sync(*["ready"] * 7)
        self.assertEqual(self.writes(), [])

    def test_errors_are_explained_without_the_token(self):
        cases = [([(401, {})], "genera un token nuevo"), ([(404, {})], "board.url"), ([(500, {})], "HTTP 500"), ([(429, {})] * 4, "pide esperar"),
                 ([(302, {"Location": f"http://127.0.0.1:{self.server.server_address[1]}/robo"})], "HTTP 302")]
        for failures, text in cases:
            with self.subTest(text):
                self.server.failures[:] = failures
                with self.assertRaisesRegex(board.BoardError, text) as caught:
                    self.run_sync("ready")
                self.assertNotIn(SECRET, str(caught.exception))
                self.assertNotIn("/robo", json.dumps(self.server.seen))
        self.server.failures[:] = [(429, {})] * 3
        self.assertIn("TASK-001: tarjeta nueva en «Lista para empezar»", self.run_sync("ready"))

    def test_wrong_settings_are_explained(self):
        cases = [(dict(env={}), "falta el secreto BOARD_KEY"), (dict(env={"BOARD_KEY": "k"}), "BOARD_TOKEN"), (dict(env={**ENV, "BOARD_TOKEN": 'x"\ny'}), "caracteres raros"),
                 (dict(url="https://trello.com.malo.es/b/AbCd1234"), "board.url"), (dict(url="https://trello.com/w/espacio"), "board.url")]
        for settings, text in cases:
            with self.subTest(text), self.assertRaisesRegex(board.BoardError, text) as caught:
                self.run_sync("ready", **settings)
            self.assertNotIn("\n", str(caught.exception))
        self.assertEqual(self.server.seen, [])

    def test_the_whole_script_as_github_runs_it(self):
        p = TempProject(git=True)
        self.addCleanup(p.cleanup)
        p.write(PATH, json.dumps(task(id="TASK-001", status="ready", title="Ver el calendario")))
        configure(p, {"connector": "trello", "url": "https://trello.com/b/AbCd1234/x", "columns": COLUMNS})
        connector = p.path("scripts/connectors/trello.py")
        connector.write_text(connector.read_text(encoding="utf-8").replace("https://api.trello.com/1", self.api["API"]).replace("PAUSE_SECONDS, RETRIES = 10", "PAUSE_SECONDS, RETRIES = 0"), encoding="utf-8")
        p.commit_all()

        def script(**env):
            return run(p, "scripts/ci/sync_board.py", GITHUB_REPOSITORY="yo/app", **env)
        out = script(**ENV)
        self.assertEqual((out.returncode, self.board()), (0, [("TASK-001 · Ver el calendario", "Lista para empezar")]), out.stdout + out.stderr)
        self.assertIn("1 tarea(s), 7 cambio(s)", out.stdout)  # seis columnas y una tarjeta
        out = script()
        self.assertEqual(out.returncode, 1)
        self.assertIn("::error::Tablero sin actualizar: falta el secreto BOARD_KEY", out.stdout)


class ConfigTest(unittest.TestCase):
    def errors(self, **settings):
        p = TempProject()
        self.addCleanup(p.cleanup)
        configure(p, {"connector": "trello", "url": "https://trello.com/b/AbCd1234", "columns": COLUMNS, **settings})
        return "\n".join(e for e in rules.validate_project(Project.load(p.dir)).errors)

    def test_a_half_configured_board_is_an_error(self):
        self.assertEqual(self.errors(), "")
        self.assertEqual(self.errors(connector="", url=""), "")
        self.assertIn("no existe scripts/connectors/jira.py", self.errors(connector="jira"))
        self.assertIn("board.url", self.errors(url=""))
        for wrong in (dict(connector="../x"), dict(columns={**COLUMNS, "done": " "}), dict(columns={"done": "Hecho"}), dict(columns={**COLUMNS, "otro": "x"})):
            with self.subTest(wrong):
                self.assertIn("board", self.errors(**wrong))

    def test_a_project_from_an_older_version_has_no_board(self):
        config = default_config()
        del config["board"]
        self.assertEqual(rules.board_errors(Project(root=REPO, config=config)), [])

    def test_a_connector_is_only_a_file_of_that_folder(self):
        for name in ("", "../ci/sync_board", "no_existe", "trello.py"):
            with self.subTest(name), self.assertRaises(board.BoardError):
                board.load_connector(REPO, name)


class GitHubTest(unittest.TestCase):
    """El token del tablero abre toda la cuenta de una persona: solo lo puede usar la rama principal."""

    def setUp(self):
        self.p = TempProject()
        self.addCleanup(self.p.cleanup)
        for name in board.WORKFLOWS:
            self.p.write(name, "name: x\n")
        configure(self.p, {"connector": "trello", "url": "https://trello.com/b/AbCd1234", "columns": COLUMNS})
        self.project = Project.load(self.p.dir)
        env = "repos/yo/app/environments/tablero"
        self.good = {env: {"deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True}},
                     f"{env}/deployment-branch-policies": {"branch_policies": [{"name": "main"}]},
                     f"{env}/secrets": {"secrets": [{"name": "BOARD_KEY"}, {"name": "BOARD_TOKEN"}]},
                     "repos/yo/app/actions/secrets": {"secrets": [{"name": "OTRO"}]},
                     "repos/yo/app/actions/organization-secrets": {"total_count": 0, "secrets": []}}
        self.env = env

    def runner(self, **changes):
        answers = {**self.good, **{k.replace("ENV", self.env).replace("__", "/").replace("_policies", "deployment-branch-policies"): v for k, v in changes.items()}}

        def run(args, stdin=None):
            found = answers.get(args[-1].split("?")[0])
            return (0, json.dumps(found), "") if found is not None else (1, "", "gh: Not Found (HTTP 404)")
        return run

    def checks(self, runner):
        return [(c.level, c.text) for c in github.board_checks(self.project, "yo/app", "main", runner)]

    def test_everything_in_place(self):
        self.assertEqual(self.checks(self.runner()), [("ok", "Tablero: solo main puede usar su token")])
        self.assertEqual(github.board_steps(self.project, "yo/app", "main", self.runner()), [])

    def test_what_would_let_another_branch_read_the_token(self):
        everyone, token = {"deployment_branch_policy": None}, {"secrets": [{"name": "BOARD_TOKEN"}]}
        for runner, text in ((self.runner(ENV=everyone), "cualquier rama puede usar"), (self.runner(ENV___policies={"branch_policies": [{"name": "main"}, {"name": "*"}]}), r"\['branch \*'\]"),
                             (self.runner(ENV={"deployment_branch_policy": {"protected_branches": True, "custom_branch_policies": False}}), "cualquier rama"),
                             (self.runner(ENV___policies={"branch_policies": [{"name": "main", "type": "branch"}, {"name": "main", "type": "tag"}]}), r"\['tag main'\]"),
                             (self.runner(ENV___policies={"branch_policies": []}), "ninguna rama"),
                             (self.runner(repos__yo__app__actions__secrets=token), "secretos del repositorio"), (self.runner(**{"repos__yo__app__actions__organization-secrets": token}), "de la organización"),
                             (self.runner(ENV__secrets={"secrets": []}), "faltan secretos"), (self.runner(ENV=None), "falta el entorno")):
            with self.subTest(text):
                failed = [t for level, t in self.checks(runner) if level == "fail"]
                self.assertEqual(len(failed), 1, failed)
                self.assertRegex(failed[0], text)

    def test_what_cannot_be_seen_is_not_ok(self):
        for name, answer in (("repos__yo__app__actions__organization-secrets", None), ("repos__yo__app__actions__secrets", {"total_count": 101, "secrets": [{"name": "OTRO"}]})):
            with self.subTest(name):
                self.assertEqual([level for level, _ in self.checks(self.runner(**{name: answer}))], ["warn"])

    def test_apply_closes_the_environment(self):
        steps = github.board_steps(self.project, "yo/app", "main", self.runner(ENV___policies={"branch_policies": [{"name": "main", "type": "tag"}]}))
        self.assertEqual([args[2] for _, args, _ in steps], ["POST"])
        for env in (None, {"deployment_branch_policy": None}):
            steps = github.board_steps(self.project, "yo/app", "main", self.runner(ENV=env))
            self.assertEqual([args[2] for _, args, _ in steps], ["PUT", "POST"])
            self.assertEqual(json.loads(steps[0][2]), {"deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True}})
            self.assertEqual(json.loads(steps[1][2])["name"], "main")

    def test_without_a_board_nothing_is_asked(self):
        configure(self.p, {"connector": "", "url": "", "columns": COLUMNS})
        self.project = Project.load(self.p.dir)
        self.assertEqual((self.checks(None), github.board_steps(self.project, "yo/app", "main", None)), ([], []))

    def test_missing_workflows_are_told(self):
        self.p.path(board.WORKFLOWS[0]).unlink()
        self.assertIn("board.yml", self.checks(None)[0][1])


@unittest.skipUnless((REPO / board.WORKFLOWS[0]).exists(), "el proyecto no usa tablero")
class WorkflowTest(unittest.TestCase):
    def test_only_code_of_the_main_branch_sees_the_token(self):
        sync, signal = ((REPO / name).read_text(encoding="utf-8") for name in board.WORKFLOWS)
        self.assertNotIn("secrets.", signal)
        self.assertNotIn("uses:", signal)
        self.assertIn("\npermissions: {}\n", signal)
        self.assertIn("      name: tablero\n", sync)
        self.assertIn("ref: ${{ github.event.repository.default_branch }}", sync)
        events = sync.split("\non:\n")[1].split("\npermissions:")[0]
        self.assertEqual([line.strip() for line in events.splitlines() if line.startswith("  ") and not line.startswith("    ")], ["workflow_run:", "workflow_dispatch:"])
        self.assertIn(f"workflows: [{signal.split('name: ')[1].split()[0]}]", sync)


if __name__ == "__main__":
    unittest.main()
