"""`classkit server deploy` and `classkit server check` (D-057, stage 3): the companion's server.

`deploy` drives Cloudflare's `wrangler`; here a fake runner stands in for it and records what would
run, so the sequence, the settings it is given and what it returns are checked without an account.
`check` is run against a small local server that implements the contract, and against ones that
break it. The Worker itself (`servers/cloudflare/worker.js`) is JavaScript: it was checked by hand
under `wrangler dev`, origin filter included.
"""

from __future__ import annotations

import json
import re
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import yaml

from classkit import companion_server
from classkit.cli import main
from classkit.model import load_course
from classkit.scaffold import scaffold_course

FRAMEWORK_ROOT = Path(__file__).resolve().parents[1] / "plugin"
DB_ID = "fdcf5e2c-f4a2-41e7-9a69-1fdbdca15bcd"


@pytest.fixture
def course_root(tmp_path: Path) -> Path:
    root = tmp_path / "course"
    scaffold_course(root, FRAMEWORK_ROOT, code="DS 27", title="Data Structures", institution="Test University",
                    instructor="Test Instructor", units=13, methodology="question-driven-25")
    return root


def set_companion(root: Path, block: dict) -> None:
    path = root / "course.yaml"
    path.write_text(path.read_text(encoding="utf-8") + yaml.safe_dump({"companion": block}, sort_keys=False),
                    encoding="utf-8")


class Wrangler:
    """Stands in for node, npx and wrangler: answers as they would, and records each command."""

    def __init__(self, *, node="v22.19.0", logged_in=True, accounts=1, databases=(), deploy_ok=True):
        self.node, self.logged_in, self.deploy_ok = node, logged_in, deploy_ok
        self.accounts = [{"name": f"Account {i}", "id": f"{i:032x}"} for i in range(1, accounts + 1)]
        self.databases = [{"name": name, "uuid": DB_ID} for name in databases]
        self.commands: list[list[str]] = []
        self.configs: list[str] = []
        self.rows: list[dict] = []
        self.upgraded = False

    def __call__(self, command, *, cwd=None, timeout=None):
        self.commands.append(list(command))
        if cwd is not None and (Path(cwd) / "wrangler.toml").exists():
            self.configs.append((Path(cwd) / "wrangler.toml").read_text(encoding="utf-8"))
        done = lambda out="", code=0, err="": subprocess.CompletedProcess(command, code, out, err)  # noqa: E731
        if command[0] == "node":
            return done(self.node) if self.node else done(code=127, err="node: not found")
        args = command[len(companion_server.WRANGLER):]
        if args[:1] == ["whoami"]:
            if not self.logged_in:
                return done('{"loggedIn": false}', 1)
            return done("Getting User settings...\n" + json.dumps({"loggedIn": True, "accounts": self.accounts}))
        if args[:2] == ["d1", "list"]:
            return done(json.dumps(self.databases))
        if args[:2] == ["d1", "create"]:
            self.databases.append({"name": args[2], "uuid": DB_ID})
            return done("✅ Successfully created DB")
        if args[:2] == ["d1", "execute"] and "--command" in args:
            assert "--remote" in args and "--json" in args
            sql = args[args.index("--command") + 1]
            rows = [r for r in self.rows if f"course = '{r['course']}'" in sql and f"unit = '{r['unit']}'" in sql]
            return done(json.dumps([{"results": rows, "success": True}]))
        if args[:2] == ["d1", "execute"] and args[-1] == "upgrade.sql":
            assert (Path(cwd) / "upgrade.sql").is_file() and "--remote" in args
            if self.upgraded:
                return done(code=1, err="✘ [ERROR] duplicate column name: item: SQLITE_ERROR")
            return done("🚣 1 command executed successfully.")
        if args[:2] == ["d1", "execute"]:
            assert (Path(cwd) / "schema.sql").is_file() and "--remote" in args
            return done("🚣 1 command executed successfully.")
        if args[:1] == ["deploy"]:
            if not self.deploy_ok:
                return done(code=1, err="✘ [ERROR] A request to the Cloudflare API failed.")
            return done("Uploaded companion-ds-27\nDeployed companion-ds-27 triggers\n"
                        "  https://companion-ds-27.shira.workers.dev\n")
        raise AssertionError(f"unexpected command: {command}")


def deploy(root: Path, fake: Wrangler, **kwargs):
    return companion_server.deploy(load_course(root, FRAMEWORK_ROOT), runner=fake, **kwargs)


def test_the_plugin_carries_the_worker_and_its_table():
    worker = (companion_server.SERVER_FILES / "worker.js").read_text(encoding="utf-8")
    assert "/v1/feedback" in worker and "ALLOWED_ORIGINS" in worker and "env.DB.prepare" in worker
    assert "WHERE NOT EXISTS" in worker and "env.DB.batch" in worker      # one like per browser and question
    schema = (companion_server.SERVER_FILES / "schema.sql").read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS feedback" in schema and "feedback_by_browser" in schema


def test_a_first_deploy_creates_the_database_its_table_and_the_worker(course_root):
    fake = Wrangler()
    done = deploy(course_root, fake, origins=["https://bgu-cse.github.io/"])
    wrangler = [c[len(companion_server.WRANGLER):] for c in fake.commands if c[0] == "npx"]
    assert [w[:2] for w in wrangler] == [["whoami", "--json"], ["d1", "list"], ["d1", "create"], ["d1", "list"],
                                         ["d1", "execute"], ["d1", "execute"], ["deploy"]]
    assert [w[-1] for w in wrangler if w[:2] == ["d1", "execute"]] == ["schema.sql", "upgrade.sql"]
    assert done.url == "https://companion-ds-27.shira.workers.dev"
    assert done.name == "companion-ds-27" and done.database_id == DB_ID and done.created_database
    assert done.origins == ["https://bgu-cse.github.io"]
    final = fake.configs[-1]
    assert 'name = "companion-ds-27"' in final and f'database_id = "{DB_ID}"' in final
    assert 'ALLOWED_ORIGINS = "https://bgu-cse.github.io"' in final and 'binding = "DB"' in final
    assert f'account_id = "{1:032x}"' in final
    assert done.settings() == {"api_url": done.url, "server": {
        "provider": "cloudflare", "name": "companion-ds-27", "database_id": DB_ID, "account_id": f"{1:032x}",
        "allowed_origins": ["https://bgu-cse.github.io"]}}


def test_a_second_deploy_keeps_the_database_and_the_recorded_settings(course_root):
    set_companion(course_root, {"server": {"provider": "cloudflare", "name": "my-feedback",
                                           "allowed_origins": ["https://bgu-cse.github.io"]}})
    fake = Wrangler(databases=["my-feedback"])
    fake.upgraded = True               # the table has `item` already: SQLite says so, and that is fine
    done = deploy(course_root, fake)
    assert "table feedback ready" in done.steps
    assert not done.created_database and done.name == "my-feedback"
    assert not [c for c in fake.commands if "create" in c]
    assert done.origins == ["https://bgu-cse.github.io"]


@pytest.mark.parametrize("fake, words", [
    (Wrangler(node=""), "Node.js is not installed"),
    (Wrangler(node="v18.20.0"), "too old"),
    (Wrangler(logged_in=False), "wrangler@4 login"),
    (Wrangler(accounts=2), "--account-id"),
    (Wrangler(deploy_ok=False), "deploying the Worker"),
])
def test_deploy_stops_with_what_to_do(course_root, fake, words):
    with pytest.raises(companion_server.ServerError, match=re.escape(words)):
        deploy(course_root, fake)


def test_names_and_sites_are_checked_before_anything_runs(course_root):
    fake = Wrangler()
    with pytest.raises(companion_server.ServerError, match="cannot name a Cloudflare Worker"):
        deploy(course_root, fake, name="My Feedback")
    with pytest.raises(companion_server.ServerError, match="scheme and host only"):
        deploy(course_root, fake, origins=["https://bgu-cse.github.io/Data-structures-27-students-/"])
    assert fake.commands == []
    assert companion_server.pages_origin("BGU-CSE/Data-structures-27-students-") == "https://bgu-cse.github.io"


# -- check, against a local server ---------------------------------------------------------------

class Contract(BaseHTTPRequestHandler):
    """A server that keeps the contract — or, by its class attributes, breaks it."""
    cors = True
    validates = True
    received: list = []
    agents: list = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).agents.append(self.headers.get("User-Agent", ""))
        if self.path != "/v1/feedback":
            self.send_response(404)
        elif self.validates and body.get("value") not in (1, -1):
            self.send_response(400)
        else:
            type(self).received.append(body)
            self.send_response(204)
        if self.cors:
            self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()


@pytest.fixture
def server(request):
    handler = type("Handler", (Contract,), dict(request.param, received=[], agents=[]))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}", handler
    httpd.shutdown()


@pytest.mark.parametrize("server", [{}], indirect=True)
def test_check_passes_a_server_that_keeps_the_contract(server, monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    url, handler = server
    findings = companion_server.check(url + "/")
    assert all(f.ok is not False for f in findings)
    assert any("wrong value is refused" in f.text for f in findings)
    assert handler.received[0]["course"] == companion_server.CHECK_COURSE
    assert handler.received[0]["kind"] == "vote" and handler.received[0]["v"] == 1
    # Cloudflare refuses Python's default name (error 1010) before the Worker sees the request.
    assert all(agent.startswith("classkit/") for agent in handler.agents)


@pytest.mark.parametrize("server", [{"cors": False, "validates": False}], indirect=True)
def test_check_fails_a_server_a_browser_cannot_read(server, monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    url, _ = server
    findings = companion_server.check(url)
    assert [f.ok for f in findings][:2] == [True, False]
    assert "Access-Control-Allow-Origin: missing" in findings[1].text
    assert any(f.ok is None and "stores whatever it is sent" in f.text for f in findings)


def test_check_reports_a_server_that_does_not_answer():
    findings = companion_server.check("http://127.0.0.1:9", timeout=2)
    assert len(findings) == 1 and findings[0].ok is False and "no answer" in findings[0].text


@pytest.mark.parametrize("server", [{}], indirect=True)
def test_classkit_server_check_uses_the_course_address(server, course_root, monkeypatch, capsys):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    url, _ = server
    set_companion(course_root, {"api_url": url})
    assert main(["server", "check", "--course", str(course_root)]) == 0
    assert "It accepts what the page sends." in capsys.readouterr().out


def test_course_yaml_records_the_server_and_the_repository(course_root):
    from classkit.validate import Validator  # noqa: PLC0415
    set_companion(course_root, {"repo": "BGU-CSE/Data-structures-27-students-",
                                "api_url": "https://companion-ds-27.shira.workers.dev",
                                "server": {"provider": "cloudflare", "name": "companion-ds-27", "database_id": DB_ID,
                                           "account_id": f"{1:032x}",
                                           "allowed_origins": ["https://bgu-cse.github.io"]}})
    validator = Validator(load_course(course_root, FRAMEWORK_ROOT), FRAMEWORK_ROOT)
    validator.run()
    assert not [f for f in validator.ordered() if f.level == "error"]
    course = load_course(course_root, FRAMEWORK_ROOT)
    assert course.companion_settings["repo"] == "BGU-CSE/Data-structures-27-students-"
    assert course.companion_server["name"] == "companion-ds-27"


def test_a_site_with_a_path_is_not_an_allowed_origin(course_root):
    from classkit.validate import Validator  # noqa: PLC0415
    set_companion(course_root, {"server": {"provider": "cloudflare",
                                           "allowed_origins": ["https://bgu-cse.github.io/students/"]}})
    validator = Validator(load_course(course_root, FRAMEWORK_ROOT), FRAMEWORK_ROOT)
    validator.run()
    assert [f for f in validator.ordered() if f.level == "error" and "course.yaml" in str(f)]


class Filtered(BaseHTTPRequestHandler):
    """What Cloudflare's filter answers a refused client: 403, `error code: 1010`."""

    def log_message(self, *args):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(403)
        self.end_headers()
        self.wfile.write(b"error code: 1010")


def test_check_says_when_cloudflares_filter_refused_it(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Filtered)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        findings = companion_server.check(f"http://127.0.0.1:{httpd.server_address[1]}")
    finally:
        httpd.shutdown()
    assert findings[0].ok is False and "error code: 1010" in findings[0].text
    assert "Cloudflare's filter refused it" in findings[0].text


# -- classkit feedback: the teacher's view ----------------------------------------------------------

def feedback_course(tmp_path: Path, server: dict) -> Path:
    from test_companion_export import PARTS  # noqa: PLC0415 — the same companion as the export tests
    from classkit.scaffold import scaffold_unit  # noqa: PLC0415
    root = tmp_path / "course"
    scaffold_course(root, FRAMEWORK_ROOT, code="TEST-101", title="Test Course", institution="Test University",
                    instructor="Test Instructor", units=13, methodology="question-driven-25")
    scaffold_unit(root, FRAMEWORK_ROOT, 1, "First Unit")
    (next(root.glob("units/01-*")) / "companion.md").write_text(
        f"---\nunit: U01\ntitle: Growth beats speed\nparts:\n{PARTS}---\n", encoding="utf-8")
    media = root / "companion" / "media"
    media.mkdir(parents=True)
    (media / "race.mp4").write_bytes(b"")
    set_companion(root, {"server": server})
    return root


SERVER = {"provider": "cloudflare", "name": "companion-test-101", "database_id": DB_ID, "account_id": f"{1:032x}"}


def row(goal, kind, value=None, text="", client="a", course="TEST-101", unit="U01", at="2026-12-21T10:00:00Z"):
    return {"course": course, "unit": unit, "goal": goal, "kind": kind, "value": value, "text": text,
            "client": client, "at": at}


def test_feedback_is_read_and_counted_per_question(tmp_path):
    root = feedback_course(tmp_path, SERVER)
    fake = Wrangler()
    fake.rows = [row("U01-S01-G1", "vote", 1, client="a"), row("U01-S01-G1", "vote", -1, client="b"),
                 row("U01-S01-G1", "rating", 4, client="a"), row("U01-S01-G1", "rating", 5, client="b"),
                 row("U01-S01-G1", "comment", None, "the video was too fast", client="b"),
                 row("U01-S01-G2", "vote", 1, client="c"),
                 row("U01-S01-G1", "vote", 1, course="classkit-check"), row("U02-S01-G1", "vote", 1, unit="U02")]
    got = companion_server.read_feedback(load_course(root, FRAMEWORK_ROOT), "U01", runner=fake)
    first = got.goals["U01-S01-G1"]
    assert (first.helpful, first.not_helpful, first.average) == (1, 1, 4.5)
    assert first.comments == [("2026-12-21", "the video was too fast")]
    assert got.goals["U01-S01-G2"].helpful == 1 and got.browsers == 3
    sql = [c for c in fake.commands if "--command" in c][0]
    assert "course = 'TEST-101'" in sql[-1] and "unit = 'U01'" in sql[-1]


def test_feedback_needs_the_plugins_server(tmp_path):
    root = feedback_course(tmp_path, {"provider": "other"})
    with pytest.raises(companion_server.ServerError, match="teacher's own"):
        companion_server.read_feedback(load_course(root, FRAMEWORK_ROOT), "U01", runner=Wrangler())
    root2 = feedback_course(tmp_path / "b", {})
    with pytest.raises(companion_server.ServerError, match="server deploy"):
        companion_server.read_feedback(load_course(root2, FRAMEWORK_ROOT), "U01", runner=Wrangler())


def test_classkit_feedback_names_each_question_by_its_words(tmp_path, monkeypatch, capsys):
    root = feedback_course(tmp_path, SERVER)
    fake = Wrangler()
    fake.rows = [row("U01-S01-G1", "rating", 3), row("U01-S01-G1", "comment", None, "more examples, please"),
                 {**row("U01-S01-G1", "rating", 5, client="b"), "item": "U01-S01-G1-1"},
                 {**row("U01-S01-G1", "rating", 4, client="c"), "item": "U01-S01-G1-1"}]
    real = companion_server.read_feedback
    monkeypatch.setattr(companion_server, "read_feedback", lambda *a, **k: real(*a, **{**k, "runner": fake}))
    assert main(["feedback", "1", "--course", str(root)]) == 0
    out = capsys.readouterr().out
    assert "Feedback on unit 1, Growth beats speed — from 3 browsers" in out
    assert "(U01-S01-G1)" in out and "“more examples, please” (2026-12-21)" in out
    assert "Watch: Why tests are not proof — rated 4.5 of 5 by 2" in out
    assert "the whole part rated 3.0 of 5 by 1 (an earlier page)" in out
    assert "nothing yet" in out
