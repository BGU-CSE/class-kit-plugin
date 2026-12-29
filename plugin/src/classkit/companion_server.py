"""The Home Session Companion's server (D-057, spec §8.11): `classkit server deploy` and
`classkit server check`.

A companion page sends its likes, ratings and comments to `course.yaml` `companion.api_url` by a fixed
contract — `POST <api_url>/v1/feedback`, a JSON body sent as `text/plain`. Any server that accepts it
will do. The plugin carries one ready to deploy:

* **`deploy`** puts the plugin's Cloudflare Worker (`servers/cloudflare/`) and a D1 database on the
  teacher's own free Cloudflare account, with Cloudflare's `wrangler` run through `npx` (Node.js).
  The teacher creates the account and signs `wrangler` in (`npx --yes wrangler@4 login`); this module
  never signs in or handles a token. It is safe to run again: an existing database is kept, its
  table created only if missing, and the Worker replaced by the plugin's current code. What differs
  from course to course — the Worker's name, the database's id, the account, the sites allowed to
  send — is returned, for the command to record in `course.yaml` `companion.server`; the code stays
  in the plugin.
* **`check`** tests any server against the contract — the plugin's, or one the teacher already has —
  by sending it one like (course `classkit-check`, so it can be told apart) and one wrong value.

Nothing is deployed without the teacher's word: the command asks before running `deploy`.
"""

from __future__ import annotations

import datetime
import json
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from .model import Course
from .version import PLUGIN_ROOT, running

#: The plugin's Cloudflare server: the Worker's code and its table.
SERVER_FILES = PLUGIN_ROOT / "servers" / "cloudflare"
#: Cloudflare's tool, fetched by npx on first use; the major version the plugin was written for.
WRANGLER = ("npx", "--yes", "wrangler@4")
#: wrangler 4 needs this Node.js, or newer.
NODE_MAJOR = 22
COMPATIBILITY_DATE = "2026-12-01"
FEEDBACK_PATH = "/v1/feedback"
#: The course name `check` sends, so its test like can be told apart from students' feedback.
CHECK_COURSE = "classkit-check"
#: A Worker's name: what Cloudflare accepts, and the database gets the same.
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
ORIGIN = re.compile(r"^https?://[^/\s]+$")
WORKERS_DEV = re.compile(r"https://[A-Za-z0-9.-]+\.workers\.dev")
#: How `check` names itself. Cloudflare's filter refuses Python's default (`Python-urllib/…`) with its
#: error 1010 before a request reaches the Worker; a browser — a student's — is not refused.
USER_AGENT = f"classkit/{running() or 'dev'} (+https://github.com/BGU-CSE/class-kit-plugin)"

Runner = Callable[..., subprocess.CompletedProcess]


class ServerError(Exception):
    """The server cannot be deployed or checked as asked; the message says why and what to do."""


def run(command: Sequence[str], *, cwd: Path | None = None, timeout: float = 900) -> subprocess.CompletedProcess:
    """Run a program, its output captured. A program that is not installed returns 127."""
    program = shutil.which(command[0]) or command[0]
    try:
        return subprocess.run([program, *command[1:]], cwd=cwd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout, check=False)
    except FileNotFoundError:
        return subprocess.CompletedProcess(list(command), 127, "", f"{command[0]}: not found")
    except subprocess.TimeoutExpired as exc:
        return subprocess.CompletedProcess(list(command), 124, str(exc.stdout or ""),
                                           f"{command[0]}: stopped after {timeout:g} seconds")


def _tail(result: subprocess.CompletedProcess, lines: int = 15) -> str:
    text = "\n".join(part for part in (result.stdout, result.stderr) if part).strip()
    return "\n".join(text.splitlines()[-lines:])


def default_name(course: Course) -> str:
    """`companion-<the course's code, else its title>`, in the characters Cloudflare accepts."""
    base = str(course.config.get("code") or course.config.get("title") or "course")
    slug = re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-")[:40].strip("-") or "course"
    return f"companion-{slug}"


def normal_origins(origins: Sequence[str]) -> list[str]:
    """Sites as a browser names them — scheme and host, no path, no trailing slash."""
    result = []
    for origin in origins:
        origin = str(origin).strip().rstrip("/")
        if not ORIGIN.match(origin):
            raise ServerError(f"{origin!r} is not a site's address — give its scheme and host only, "
                              "e.g. https://bgu-cse.github.io")
        if origin not in result:
            result.append(origin)
    return result


def pages_origin(repo: str) -> str:
    """The site a GitHub Pages repository's pages are served from: `https://<owner>.github.io`."""
    owner = repo.split("/", 1)[0].strip().lower()
    if not owner:
        raise ServerError(f"{repo!r} is not a repository — give it as owner/name")
    return f"https://{owner}.github.io"


def _json_in(text: str, opener: str, closer: str):
    start, end = text.find(opener), text.rfind(closer)
    if start < 0 or end < start:
        raise ValueError("no JSON")
    return json.loads(text[start:end + 1])


@dataclass
class Deployment:
    url: str
    name: str
    database_id: str
    account_id: str
    origins: list[str]
    created_database: bool
    steps: list[str] = field(default_factory=list)

    def settings(self) -> dict:
        """What `course.yaml` `companion` records of it."""
        return {"api_url": self.url,
                "server": {"provider": "cloudflare", "name": self.name, "database_id": self.database_id,
                           "account_id": self.account_id, "allowed_origins": list(self.origins)}}


def require_node(runner: Runner = run) -> str:
    result = runner(["node", "--version"])
    version = (result.stdout or "").strip()
    match = re.match(r"v?(\d+)\.", version)
    if result.returncode != 0 or not match:
        raise ServerError("Node.js is not installed here, and Cloudflare's tool (wrangler) needs it. "
                          f"Install Node.js {NODE_MAJOR} or newer — the LTS from https://nodejs.org — "
                          "then open a new terminal or Claude Code session and run this again.")
    if int(match.group(1)) < NODE_MAJOR:
        raise ServerError(f"Node.js {version} is too old for Cloudflare's tool (wrangler 4): install "
                          f"Node.js {NODE_MAJOR} or newer — the LTS from https://nodejs.org.")
    return version


def accounts(runner: Runner = run, cwd: Path | None = None) -> list[dict]:
    """The Cloudflare accounts `wrangler` is signed in to; ServerError when it is not."""
    result = runner([*WRANGLER, "whoami", "--json"], cwd=cwd)
    try:
        info = _json_in(result.stdout or "", "{", "}")
    except ValueError:
        info = {}
    if result.returncode != 0 or not info.get("loggedIn"):
        raise ServerError("Cloudflare's tool is not signed in on this computer. The teacher creates a free "
                          "account at https://dash.cloudflare.com/sign-up if they have none, then runs "
                          "`npx --yes wrangler@4 login` and clicks Allow in the browser that opens.")
    return [a for a in info.get("accounts") or [] if isinstance(a, dict) and a.get("id")]


def pick_account(available: list[dict], wanted: str = "") -> str:
    ids = [str(a["id"]) for a in available]
    if wanted:
        if ids and wanted not in ids:
            raise ServerError(f"account {wanted} is not one this sign-in can use: "
                              + ", ".join(f"{a.get('name', '?')} ({a['id']})" for a in available))
        return wanted
    if len(ids) == 1:
        return ids[0]
    if not ids:
        raise ServerError("this Cloudflare sign-in has no account to deploy to.")
    raise ServerError("this sign-in can use several Cloudflare accounts — say which with --account-id: "
                      + ", ".join(f"{a.get('name', '?')} ({a['id']})" for a in available))


def config_text(name: str, account_id: str, origins: Sequence[str], database_id: str = "") -> str:
    """The Worker's wrangler.toml, made for each run from the course's settings."""
    lines = [f'name = "{name}"', 'main = "worker.js"', f'compatibility_date = "{COMPATIBILITY_DATE}"',
             f'account_id = "{account_id}"', "workers_dev = true", "",
             "[vars]", f'ALLOWED_ORIGINS = "{",".join(origins)}"']
    if database_id:
        lines += ["", "[[d1_databases]]", 'binding = "DB"', f'database_name = "{name}"',
                  f'database_id = "{database_id}"']
    return "\n".join(lines) + "\n"


def _wrangler(runner: Runner, work: Path, *args: str, what: str) -> subprocess.CompletedProcess:
    result = runner([*WRANGLER, *args], cwd=work)
    if result.returncode != 0:
        raise ServerError(f"{what} failed (wrangler {' '.join(args)}):\n{_tail(result)}")
    return result


def find_database(runner: Runner, work: Path, name: str) -> str:
    result = _wrangler(runner, work, "d1", "list", "--json", what="listing the account's databases")
    try:
        databases = _json_in(result.stdout or "", "[", "]")
    except ValueError as exc:
        raise ServerError(f"could not read wrangler's list of databases:\n{_tail(result)}") from exc
    for database in databases:
        if isinstance(database, dict) and database.get("name") == name:
            return str(database.get("uuid") or database.get("id") or "")
    return ""


def deploy(course: Course, *, name: str | None = None, origins: Sequence[str] | None = None,
           account_id: str | None = None, runner: Runner = run) -> Deployment:
    """Deploy the plugin's server on the teacher's Cloudflare account; see the module's docstring."""
    recorded = course.companion_server
    name = (name or recorded.get("name") or default_name(course)).strip()
    if not NAME.match(name):
        raise ServerError(f"{name!r} cannot name a Cloudflare Worker: lowercase letters, digits and "
                          "dashes, at most 63, starting with a letter or a digit.")
    chosen = origins if origins is not None else (recorded.get("allowed_origins") or [])
    allowed = normal_origins(chosen if isinstance(chosen, list) else [chosen])
    steps = [f"Node.js {require_node(runner)}"]
    with tempfile.TemporaryDirectory(prefix="classkit-server-", ignore_cleanup_errors=True) as tmp:
        work = Path(tmp)
        account = pick_account(accounts(runner, work), account_id or str(recorded.get("account_id") or ""))
        steps.append(f"signed in to Cloudflare, account {account}")
        for file in ("worker.js", "schema.sql", "upgrade.sql"):
            shutil.copyfile(SERVER_FILES / file, work / file)
        (work / "wrangler.toml").write_text(config_text(name, account, allowed), encoding="utf-8")
        database_id = find_database(runner, work, name)
        created = not database_id
        if created:
            _wrangler(runner, work, "d1", "create", name, what=f"creating the database {name}")
            database_id = find_database(runner, work, name)
            if not database_id:
                raise ServerError(f"the database {name} was created, but wrangler does not list it yet — "
                                  "run this again in a minute.")
        steps.append(f"database {name} ({database_id}) {'created' if created else 'already there, kept'}")
        (work / "wrangler.toml").write_text(config_text(name, account, allowed, database_id), encoding="utf-8")
        _wrangler(runner, work, "d1", "execute", name, "--remote", "--file", "schema.sql",
                  what="creating the feedback table")
        # A table made before blocks were rated gains `item`; one that has it answers "duplicate column".
        upgrade = runner([*WRANGLER, "d1", "execute", name, "--remote", "--file", "upgrade.sql"], cwd=work)
        if upgrade.returncode != 0 and "duplicate column" not in f"{upgrade.stdout}\n{upgrade.stderr}":
            raise ServerError(f"bringing the feedback table up to date failed:\n{_tail(upgrade)}")
        steps.append("table feedback ready" + (", item column added" if upgrade.returncode == 0 else ""))
        result = _wrangler(runner, work, "deploy", what=f"deploying the Worker {name}")
    match = WORKERS_DEV.search(f"{result.stdout}\n{result.stderr}")
    if not match:
        raise ServerError(f"the Worker {name} was deployed, but wrangler did not print its workers.dev "
                          f"address:\n{_tail(result)}\nFind it in the Cloudflare dashboard, Workers & "
                          "Pages, and check it with `classkit server check <address>`.")
    steps.append(f"Worker {name} deployed at {match.group(0)}")
    return Deployment(match.group(0), name, database_id, account, allowed, created, steps)


# -- check: any server, against the contract ---------------------------------------------------

@dataclass
class Finding:
    ok: bool | None          # None: worth knowing, neither right nor wrong
    text: str


def _feedback(value) -> bytes:
    return json.dumps({"v": 1, "course": CHECK_COURSE, "unit": "U00", "session": "U00-S00",
                       "goal": "U00-S00-G1", "kind": "vote", "value": value, "text": "",
                       "client": CHECK_COURSE,
                       "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
                      ).encode("utf-8")


def _post(endpoint: str, body: bytes, origin: str | None, opener, timeout: float):
    headers = {"Content-Type": "text/plain", "User-Agent": USER_AGENT}
    if origin:
        headers["Origin"] = origin
    request = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
    try:
        with opener(request, timeout=timeout) as response:
            return response.status, {k.lower(): v for k, v in response.headers.items()}, ""
    except urllib.error.HTTPError as exc:
        try:
            said = exc.read(300).decode("utf-8", "replace").strip()
        except OSError:
            said = ""
        return exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}, said
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return None, {}, str(getattr(exc, "reason", exc))


def check(api_url: str, *, origin: str | None = None, opener=urllib.request.urlopen,
          timeout: float = 20, attempts: int = 1, wait: float = 3) -> list[Finding]:
    """Test a server against the feedback contract. It stores one test like on success."""
    if not re.match(r"^https?://\S+$", api_url or ""):
        raise ServerError(f"{api_url!r} is not a server's address (https://…)")
    endpoint = api_url.rstrip("/") + FEEDBACK_PATH
    origin = normal_origins([origin])[0] if origin else None
    for attempt in range(max(1, attempts)):
        status, headers, error = _post(endpoint, _feedback(1), origin, opener, timeout)
        if status is not None and status < 500 and status != 404 or attempt == attempts - 1:
            break
        time.sleep(wait)          # a Worker deployed a moment ago may not answer everywhere yet
    findings: list[Finding] = []
    if status is None:
        return [Finding(False, f"no answer from {endpoint}: {error}")]
    refused = "" if 200 <= status < 300 else f" — not accepted ({error.splitlines()[0][:120]})" if error else " — not accepted"
    if "1010" in error:
        refused += "; Cloudflare's filter refused it before it reached the server, not the server itself"
    findings.append(Finding(200 <= status < 300, f"a like sent as the page sends it: HTTP {status}{refused}"))
    allow = headers.get("access-control-allow-origin")
    asked = origin or "any site"
    if allow == "*" or (origin and allow == origin):
        findings.append(Finding(True, f"browsers may read its answer from {asked} "
                                      f"(Access-Control-Allow-Origin: {allow})"))
    else:
        findings.append(Finding(False, f"its answer does not allow {asked} (Access-Control-Allow-Origin: "
                                       f"{allow or 'missing'}) — a student's browser would report every "
                                       "send as failed"))
    if not 200 <= status < 300:
        return findings
    status_bad, _, _ = _post(endpoint, _feedback(7), origin, opener, timeout)
    if status_bad is not None and 400 <= status_bad < 500:
        findings.append(Finding(True, f"a wrong value is refused (HTTP {status_bad})"))
    else:
        findings.append(Finding(None, f"a wrong value was not refused (HTTP {status_bad}) — the server "
                                      "stores whatever it is sent"))
    if origin:
        other, other_headers, _ = _post(endpoint, _feedback(1), "https://example.org", opener, timeout)
        if other is not None and 200 <= other < 300 and other_headers.get("access-control-allow-origin"):
            findings.append(Finding(None, "other sites may send too — it accepts any site"))
        else:
            findings.append(Finding(None, f"other sites are refused (HTTP {other})"))
    findings.append(Finding(None, f"test likes were sent with course {CHECK_COURSE!r}: a stored one is "
                                  "not a student's"))
    return findings


# -- reading the feedback: the teacher's view (`classkit feedback N`) -------------------------------

@dataclass
class GoalFeedback:
    """What students sent about one Guiding Question's part: ratings per block (`item`), comments,
    and — from pages before 2026-12-20 — likes and ratings of the whole part."""
    goal: str
    helpful: int = 0
    not_helpful: int = 0
    ratings: list[int] = field(default_factory=list)                  # of the whole part (old pages)
    blocks: dict[str, list[int]] = field(default_factory=dict)        # item → its ratings
    comments: list[tuple[str, str]] = field(default_factory=list)      # (when, text)

    @property
    def average(self) -> float | None:
        return sum(self.ratings) / len(self.ratings) if self.ratings else None


@dataclass
class Feedback:
    unit: str
    goals: dict[str, GoalFeedback]
    browsers: int


def _sql_text(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def course_name(course: Course) -> str:
    """The `course` a page sends with its feedback: the course's code, else its title."""
    return str(course.config.get("code") or course.config.get("title") or "Course")


def read_feedback(course: Course, unit_id: str, *, runner: Runner = run) -> Feedback:
    """The unit's feedback, read from the plugin's server with the teacher's own Cloudflare sign-in.
    Nothing is published for it: the Worker still answers no reading (D-057)."""
    server = course.companion_server
    if server.get("provider") == "other":
        raise ServerError("this course's server is the teacher's own (course.yaml companion.server): its "
                          "feedback is read where that server keeps it.")
    name = str(server.get("name") or "")
    if server.get("provider") != "cloudflare" or not name:
        raise ServerError("this course has no server set up by the plugin (course.yaml companion.server): "
                          "`classkit server deploy` sets one up.")
    require_node(runner)
    with tempfile.TemporaryDirectory(prefix="classkit-server-", ignore_cleanup_errors=True) as tmp:
        work = Path(tmp)
        account = pick_account(accounts(runner, work), str(server.get("account_id") or ""))
        (work / "wrangler.toml").write_text(config_text(name, account, []), encoding="utf-8")
        database_id = str(server.get("database_id") or "") or find_database(runner, work, name)
        if not database_id:
            raise ServerError(f"the database {name} is not on this Cloudflare account.")
        (work / "wrangler.toml").write_text(config_text(name, account, [], database_id), encoding="utf-8")
        sql = ("SELECT goal, item, kind, value, text, client, at FROM feedback "
               f"WHERE course = {_sql_text(course_name(course))} AND unit = {_sql_text(unit_id)} ORDER BY at")
        result = _wrangler(runner, work, "d1", "execute", name, "--remote", "--json", "--command", sql,
                           what="reading the feedback")
    try:
        rows = _json_in(result.stdout or "", "[", "]")[0].get("results") or []
    except (ValueError, IndexError, AttributeError) as exc:
        raise ServerError(f"could not read wrangler's answer:\n{_tail(result)}") from exc
    goals: dict[str, GoalFeedback] = {}
    for row in rows:
        goal = goals.setdefault(str(row.get("goal")), GoalFeedback(str(row.get("goal"))))
        kind, value = row.get("kind"), row.get("value")
        if kind == "vote" and value in (1, -1):
            goal.helpful += value == 1
            goal.not_helpful += value == -1
        elif kind == "rating" and isinstance(value, int) and 1 <= value <= 5:
            if row.get("item"):
                goal.blocks.setdefault(str(row["item"]), []).append(value)
            else:
                goal.ratings.append(value)
        elif kind == "comment" and row.get("text"):
            goal.comments.append((str(row.get("at") or "")[:10], str(row["text"])))
    return Feedback(unit_id, goals, len({row.get("client") for row in rows}))
