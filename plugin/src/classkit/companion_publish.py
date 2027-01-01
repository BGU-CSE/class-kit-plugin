"""Publishing a Home Session Companion (D-057, spec §8.11): `classkit publish-companion N`.

The page `classkit export-companion N` wrote — `exports/companion/UNN/` — goes into the students' public
GitHub repository (`course.yaml` `companion.repo`, owner/name), in its `companion/` folder (D-064), and GitHub
Pages serves it: `https://<owner>.github.io/<name>/companion/unit3/`. With GitHub's own tool, `gh`, signed in
as the teacher (`gh auth login`); this module never signs in or handles a token.

* **The repository.** It must exist and be public (GitHub Pages serves a free account's public
  repositories only). `create=True` makes it — the command passes it only on the teacher's word.
* **The clone** the plugin publishes from is `exports/site/`, beside the course — kept out of the
  course's git, as the exports are: publishing refuses when it is not.
* **What goes.** The export's page and video files, mirrored: a file the export no longer has is
  removed from `companion/unitN/` too — if the plugin put it there. Never the NotebookLM sources (`notebooklm/`): they are the
  teacher's working files. Nothing the export refused (D-040) is there to go. A file over GitHub's
  100 MB limit stops it.
* **The teacher's files are not touched** (D-060): the repository's `AI-mentor/.class-kit.json` records what the plugin
  wrote. A file it did not write, or one edited on GitHub since, stops the publication.
* **GitHub Pages** is turned on from the default branch's root when it is not on yet (the repository's
  admin may; otherwise the teacher is told where to do it).

Publishing is public and git keeps its history: the command asks before every run.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .companion_server import Runner, run
from .model import Course

#: GitHub refuses a file larger than this; above LARGE_FILE it warns, and a clone gets slow.
MAX_FILE = 100 * 1024 * 1024
LARGE_FILE = 50 * 1024 * 1024
REPO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+$")
#: The clone the pages are published from, beside course/ (like exports/companion/).
SITE_DIR = Path("exports") / "site"
#: What the plugin wrote into the students' repository, by path, each with its content's digest (D-060).
RECORD = "AI-mentor/.class-kit.json"
OLD_RECORD = ".class-kit.json"                 # its place before D-063: still read, and moved at the next push
DESCRIPTION = "Home Session Companion pages for the course's students"


class PublishError(Exception):
    """The companion cannot be published as asked; the message says why and what to do."""


@dataclass
class Publication:
    repo: str
    site_url: str
    page_url: str
    created_repo: bool = False
    pages_turned_on: bool = False
    committed: bool = False
    files: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)


def _tail(result, lines: int = 12) -> str:
    text = "\n".join(part for part in (result.stdout, result.stderr) if part).strip()
    return "\n".join(text.splitlines()[-lines:])


def derived_site(repo: str) -> str:
    owner, name = repo.split("/", 1)
    if name.lower() == f"{owner.lower()}.github.io":
        return f"https://{owner.lower()}.github.io/"
    return f"https://{owner.lower()}.github.io/{name}/"


def companion_folder(unit_number: int) -> str:
    """Where a unit's companion is in the students' repository: with the others, in `companion/` (D-064)."""
    return f"companion/unit{unit_number}"


def companion_folder_before(unit_number: int) -> str:
    """Its place before D-064: what the plugin wrote there is removed when the page is published."""
    return f"unit{unit_number}/companion"


def digest(data: bytes) -> str:
    """A file's digest, line endings apart in a text: git on Windows rewrites them in the clone."""
    if b"\0" not in data[:8000]:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def read_record(clone: Path | None) -> dict[str, str]:
    try:
        at = RECORD if clone and (clone / RECORD).is_file() else OLD_RECORD
        files = json.loads((clone / at).read_text(encoding="utf-8"))["files"] if clone else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    return {str(k): str(v) for k, v in files.items()} if isinstance(files, dict) else {}


def record_text(files: dict[str, str]) -> bytes:
    note = "Written by Class Kit: the files it put here. It changes no other file. Do not edit."
    return (json.dumps({"note": note, "files": dict(sorted(files.items()))}, indent=1, ensure_ascii=False) + "\n").encode()


def write_record(clone: Path, files: dict[str, str]) -> None:
    (clone / RECORD).parent.mkdir(exist_ok=True)
    (clone / RECORD).write_bytes(record_text(files))
    (clone / OLD_RECORD).unlink(missing_ok=True)


def foreign(clone: Path, record: dict[str, str], path: str, data: bytes | None) -> bool:
    """Whether the repository's `path` is not the plugin's to replace (with `data`) or remove (None): somebody
    else put it there, or changed it since."""
    there = clone / path
    if not there.is_file():
        return False
    now = digest(there.read_bytes())
    return record.get(path) != now and (data is None or digest(data) != now)


def export_files(export_dir: Path) -> list[Path]:
    """The export's files that are published: all but the NotebookLM sources."""
    return sorted(p for p in export_dir.rglob("*")
                  if p.is_file() and p.relative_to(export_dir).parts[0] != "notebooklm")


def _git(runner: Runner, clone: Path, *args: str, what: str):
    result = runner(["git", "-C", str(clone), *args])
    if result.returncode != 0:
        hint = ""
        if "user.email" in (result.stderr or "") or "identity" in (result.stderr or ""):
            hint = ("\ngit does not know who is publishing on this computer: set it once with "
                    "`git config --global user.name \"…\"` and `git config --global user.email \"…\"`.")
        raise PublishError(f"{what} failed (git {' '.join(args)}):\n{_tail(result)}{hint}")
    return result


def _kept_out_of_git(runner: Runner, repo_root: Path, clone: Path) -> None:
    """The clone must not end up in the course's own repository."""
    try:
        relative = clone.resolve().relative_to(repo_root.resolve())
    except ValueError:
        return
    inside = runner(["git", "-C", str(repo_root), "rev-parse", "--is-inside-work-tree"])
    if inside.returncode != 0 or inside.stdout.strip() != "true":
        return
    ignored = runner(["git", "-C", str(repo_root), "check-ignore", "-q", (relative / "x").as_posix()])
    if ignored.returncode != 0:
        raise PublishError(f"{relative.as_posix()}/ would be committed into the course's repository. Keep "
                           "the exports out of git first: add the line /exports/ to .git/info/exclude "
                           "(this clone only), then publish again.")


class NoRepository(PublishError):
    """The students' repository is not there, or this sign-in cannot see it."""


def students_repo(course: Course, repo: str | None = None) -> str:
    repo = (repo or course.companion_settings.get("repo") or "").strip().removeprefix("https://github.com/").rstrip("/")
    if not REPO.match(repo):
        raise PublishError("no students' repository — set course.yaml `companion.repo` (owner/name), or "
                           "pass --repo owner/name.")
    return repo


def open_clone(course: Course, publication: Publication, *, create: bool, runner: Runner,
               clone_dir: Path | None = None) -> tuple[Path, str]:
    """The students' repository, checked (there, public, writable) and cloned or brought up to date in
    `exports/site/`. Returns the clone and its branch."""
    repo_root = course.root.parent
    clone = Path(clone_dir) if clone_dir else repo_root / SITE_DIR
    _kept_out_of_git(runner, repo_root, clone)
    for tool, url in (("git", "https://git-scm.com"), ("gh", "https://cli.github.com")):
        if runner([tool, "--version"]).returncode != 0:
            raise PublishError(f"{tool} is not installed here: install it from {url}, then run this again.")
    if runner(["gh", "auth", "status"]).returncode != 0:
        raise PublishError("GitHub's tool is not signed in on this computer: the teacher runs "
                           "`gh auth login` (GitHub.com, HTTPS, sign in with a browser) and publishes again.")
    repo = publication.repo

    fields = "visibility,isEmpty,defaultBranchRef,viewerPermission,url"
    view = runner(["gh", "repo", "view", repo, "--json", fields])
    if view.returncode != 0:
        if not create:
            raise NoRepository(f"{repo} is not there, or this GitHub sign-in cannot see it. Create it "
                               "(public), or publish with --create to have it created — only if the "
                               "teacher agrees.")
        made = runner(["gh", "repo", "create", repo, "--public", "--description", DESCRIPTION])
        if made.returncode != 0:
            raise PublishError(f"creating {repo} failed:\n{_tail(made)}")
        publication.created_repo = True
        publication.steps.append(f"repository {repo} created (public)")
        view = runner(["gh", "repo", "view", repo, "--json", fields])
        if view.returncode != 0:
            raise PublishError(f"{repo} was created, but GitHub does not show it yet — publish again in a minute.")
    info = json.loads(view.stdout or "{}")
    if str(info.get("visibility", "")).upper() != "PUBLIC":
        raise PublishError(f"{repo} is private: GitHub Pages serves a free account's public repositories "
                           "only, and the pages are for students. Make it public, or name another.")
    if info.get("viewerPermission") not in ("ADMIN", "MAINTAIN", "WRITE"):
        raise PublishError(f"this GitHub sign-in cannot push to {repo} (its permission: "
                           f"{info.get('viewerPermission') or 'none'}). Its owner can add the teacher, "
                           "or name another repository.")
    branch = ((info.get("defaultBranchRef") or {}).get("name")) or "main"
    empty = bool(info.get("isEmpty"))

    if (clone / ".git").exists():
        remote = _git(runner, clone, "config", "--get", "remote.origin.url", what="reading the clone's address").stdout
        if repo.lower() not in remote.strip().lower().removesuffix(".git"):
            raise PublishError(f"{clone} is a clone of another repository ({remote.strip()}). Move it away, "
                               "then publish again.")
        if not empty:
            _git(runner, clone, "fetch", "origin", what="fetching the repository")
            _git(runner, clone, "checkout", "-f", "-B", branch, f"origin/{branch}", what="updating the clone")
    else:
        if clone.exists() and any(clone.iterdir()):
            raise PublishError(f"{clone} is there and is not a clone of {repo}. Move it away, then publish again.")
        cloned = runner(["gh", "repo", "clone", repo, str(clone)])
        if cloned.returncode != 0:
            raise PublishError(f"cloning {repo} failed:\n{_tail(cloned)}")
        publication.steps.append(f"cloned into {clone}")
        if empty:
            _git(runner, clone, "checkout", "-B", branch, what="starting the first branch")
    return clone, branch


def turn_on_pages(publication: Publication, branch: str, runner: Runner) -> None:
    """GitHub Pages on, from the branch's root; `publication.site_url` set."""
    repo, notes = publication.repo, publication.notes
    pages = runner(["gh", "api", f"repos/{repo}/pages"])
    if pages.returncode != 0:
        turned = runner(["gh", "api", "-X", "POST", f"repos/{repo}/pages",
                         "-f", f"source[branch]={branch}", "-f", "source[path]=/"])
        if turned.returncode == 0:
            pages = turned
            publication.pages_turned_on = True
            publication.steps.append(f"GitHub Pages turned on, from {branch} /")
        else:
            notes.append(f"GitHub Pages could not be turned on from here ({_tail(turned, 2)}). The "
                         f"repository's admin does it once: Settings → Pages → Deploy from a branch → "
                         f"{branch}, / (root) → Save.")
    try:
        site = json.loads(pages.stdout or "{}").get("html_url") or ""
    except json.JSONDecodeError:
        site = ""
    publication.site_url = (site or derived_site(repo)).rstrip("/") + "/"


def publish(course: Course, unit_number: int, *, repo: str | None = None, create: bool = False,
            runner: Runner = run, clone_dir: Path | None = None) -> Publication:
    """Publish the unit's exported companion page; see the module's docstring."""
    settings = course.companion_settings
    repo = students_repo(course, repo)
    repo_root = course.root.parent
    unit = f"U{unit_number:02d}"
    export_dir = repo_root / "exports" / "companion" / unit
    page = export_dir / "index.html"
    if not page.is_file():
        raise PublishError(f"no page to publish: run `classkit export-companion {unit_number}` first.")
    from .companion_export import source_state  # noqa: PLC0415
    old_page = source_state(course, unit_number, page)
    notes: list[str] = [old_page] if old_page else []
    sent_to = re.search(r'"api_url": "([^"]*)"', page.read_text(encoding="utf-8"))
    sent_to = sent_to.group(1) if sent_to else ""
    if sent_to != settings.get("api_url", ""):
        notes.append(f"the page was exported with api_url {sent_to or '(none)'}, but course.yaml now names "
                     f"{settings.get('api_url') or '(none)'} — export it again, then publish")
    elif not sent_to:
        notes.append("the page has no server (companion.api_url): students see no likes, ratings or comments")
    files = export_files(export_dir)
    for file in files:
        size = file.stat().st_size
        if size > MAX_FILE:
            raise PublishError(f"{file.relative_to(export_dir).as_posix()} is {size / 2**20:.0f} MB: GitHub "
                               "refuses files over 100 MB. Make it smaller, or link it from YouTube instead.")
        if size > LARGE_FILE:
            notes.append(f"{file.relative_to(export_dir).as_posix()} is {size / 2**20:.0f} MB — GitHub "
                         "warns above 50 MB, and the repository grows with every version of it")

    publication = Publication(repo, "", "", notes=notes)
    clone, branch = open_clone(course, publication, create=create, runner=runner, clone_dir=clone_dir)

    where = companion_folder(unit_number)
    wanted = {f"{where}/{file.relative_to(export_dir).as_posix()}": file.read_bytes() for file in files}
    record = read_record(clone)
    theirs = [path for path, data in wanted.items() if foreign(clone, record, path, data)]
    if theirs:
        raise PublishError(f"{repo} already has {', '.join(theirs)}, which the plugin did not write, or which was "
                           "edited there since. Nothing was pushed. Ask the teacher: to replace it, use "
                           f"`classkit students list --replace {where}`.")
    before = companion_folder_before(unit_number)
    left = [before] if any(path.startswith(f"{before}/") for path in record) else []
    old = [path for path in record if path.startswith((f"{where}/", f"{before}/")) and path not in wanted]
    for path in old:
        if not foreign(clone, record, path, None):
            (clone / path).unlink(missing_ok=True)
        record.pop(path)
    for path, data in wanted.items():
        destination = clone / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.is_file() or digest(destination.read_bytes()) != digest(data):
            destination.write_bytes(data)
        record[path] = digest(data)
        publication.files.append(path)
    moved = [OLD_RECORD] if (clone / OLD_RECORD).is_file() else []
    if moved or record != read_record(clone):
        write_record(clone, record)

    ours = [where, *left, *[name for name in (RECORD, OLD_RECORD) if name in moved or (clone / name).is_file()]]
    _git(runner, clone, "add", "-A", "--", *ours, what="staging the page")
    changes = _git(runner, clone, "status", "--porcelain", "--", *ours, what="reading the changes").stdout
    if changes.strip():
        _git(runner, clone, "commit", "-q", "-m", f"Publish the Home Session Companion of unit {unit_number}",
             "--", *ours, what="committing the page")
        _git(runner, clone, "push", "origin", f"HEAD:{branch}", what=f"pushing to {repo}")
        publication.committed = True
        publication.steps.append(f"pushed {len(files)} file(s) to {repo}, branch {branch}")
    else:
        publication.steps.append(f"{repo} already holds this page: nothing to push")

    turn_on_pages(publication, branch, runner)
    publication.page_url = f"{publication.site_url}{companion_folder(unit_number)}/"
    if publication.committed or publication.pages_turned_on:
        notes.append("GitHub Pages takes a minute or two to show a new version")
    return publication
