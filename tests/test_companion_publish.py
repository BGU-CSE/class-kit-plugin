"""`classkit publish-companion N` (D-057, stage 3): a unit's companion page into the students' public
repository, served by GitHub Pages.

git is real — the "GitHub" repository is a bare repository in tmp_path — and GitHub's tool, `gh`, is a
fake that answers as GitHub would: whether the repository exists, is public, is empty, and whether
Pages is on. So what reaches the repository is checked file by file.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml

from classkit import companion_publish
from classkit.cli import main
from classkit.companion_server import run
from classkit.model import load_course
from classkit.scaffold import scaffold_course

FRAMEWORK_ROOT = Path(__file__).resolve().parents[1] / "plugin"
REPO = "BGU-CSE/Data-structures-27-students-"
SITE = "https://bgu-cse.github.io/Data-structures-27-students-/"


def git(*args, cwd=None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


class GitHub:
    """Stands in for `gh`; passes git through. The repository is the bare one at `remote`."""

    def __init__(self, remote: Path, *, exists=True, public=True, permission="ADMIN", signed_in=True,
                 pages_on=False, pages_allowed=True):
        self.remote, self.exists, self.public, self.permission = remote, exists, public, permission
        self.signed_in, self.pages_on, self.pages_allowed = signed_in, pages_on, pages_allowed
        self.commands: list[list[str]] = []

    def empty(self) -> bool:
        return subprocess.run(["git", "-C", str(self.remote), "rev-parse", "--verify", "-q", "HEAD"],
                              capture_output=True).returncode != 0

    def __call__(self, command, *, cwd=None, timeout=None):
        command = list(command)
        self.commands.append(command)
        if command[0] == "git":
            return run(command, cwd=cwd)
        done = lambda out="", code=0: subprocess.CompletedProcess(command, code, out, "" if code == 0 else "gh: failed")  # noqa: E731
        args = command[1:]
        if args == ["--version"]:
            return done("gh version 2.80.0")
        if args[:2] == ["auth", "status"]:
            return done(code=0 if self.signed_in else 1)
        if args[:2] == ["repo", "view"]:
            if not self.exists:
                return done(code=1)
            return done(json.dumps({"visibility": "PUBLIC" if self.public else "PRIVATE", "isEmpty": self.empty(),
                                    "defaultBranchRef": None if self.empty() else {"name": "main"},
                                    "viewerPermission": self.permission, "url": f"https://github.com/{REPO}"}))
        if args[:2] == ["repo", "create"]:
            assert "--public" in args
            self.exists = True
            return done()
        if args[:2] == ["repo", "clone"]:
            cloned = run(["git", "clone", "-q", str(self.remote), args[3]])
            # As gh leaves it: origin is GitHub's address (here mapped back to the bare repository).
            git("-C", args[3], "remote", "set-url", "origin", f"https://github.com/{REPO}.git")
            git("-C", args[3], "config", f"url.{self.remote}.insteadOf", f"https://github.com/{REPO}.git")
            return cloned
        if args[:2] == ["api", f"repos/{REPO}/pages"]:
            return done(json.dumps({"html_url": SITE})) if self.pages_on else done(code=1)
        if args[:3] == ["api", "-X", "POST"]:
            assert f"source[branch]=main" in args and "source[path]=/" in args
            if not self.pages_allowed:
                return done(code=1)
            self.pages_on = True
            return done(json.dumps({"html_url": SITE}))
        raise AssertionError(f"unexpected command: {command}")


@pytest.fixture(autouse=True)
def identity(monkeypatch):
    for key in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{key}_NAME", "Test Teacher")
        monkeypatch.setenv(f"GIT_{key}_EMAIL", "teacher@example.org")


@pytest.fixture
def setup(tmp_path: Path):
    """A course repository (git, exports kept out), its exported page, and an empty "GitHub" repository."""
    repo_root = tmp_path / "ds-course"
    root = repo_root / "course"
    scaffold_course(root, FRAMEWORK_ROOT, code="DS 27", title="Data Structures", institution="Test University",
                    instructor="Test Instructor", units=13, methodology="question-driven-25")
    path = root / "course.yaml"
    path.write_text(path.read_text(encoding="utf-8") + yaml.safe_dump(
        {"companion": {"repo": REPO, "api_url": "https://companion-ds-27.shira.workers.dev"}}), encoding="utf-8")
    git("init", "-q", cwd=repo_root)
    (repo_root / ".git" / "info" / "exclude").write_text("/exports/\n", encoding="utf-8")
    export = repo_root / "exports" / "companion" / "U01"
    (export / "media").mkdir(parents=True)
    (export / "notebooklm").mkdir()
    (export / "index.html").write_text('<script>const C = {"api_url": "https://companion-ds-27.shira.workers.dev", '
                                       '"course": "DS 27"};</script>', encoding="utf-8")
    (export / "media" / "race.mp4").write_bytes(b"\x00" * 1024)
    (export / "notebooklm" / "brief.md").write_text("the teacher's working file", encoding="utf-8")
    remote = tmp_path / "remote.git"
    git("init", "-q", "--bare", "-b", "main", str(remote))
    return root, remote


def publish(root: Path, fake: GitHub, **kwargs):
    return companion_publish.publish(load_course(root, FRAMEWORK_ROOT), 1, runner=fake, **kwargs)


def published(remote: Path) -> list[str]:
    return sorted(git("-C", str(remote), "ls-tree", "-r", "--name-only", "main").split())


def test_a_first_publication_pushes_the_page_and_turns_on_pages(setup):
    root, remote = setup
    fake = GitHub(remote)
    done = publish(root, fake)
    assert published(remote) == ["AI-mentor/.class-kit.json", "companion/unit1/index.html", "companion/unit1/media/race.mp4"]
    assert done.committed and done.pages_turned_on and not done.created_repo
    assert done.site_url == SITE and done.page_url == SITE + "companion/unit1/"
    assert (root.parent / "exports" / "site" / ".git").is_dir()
    log = git("-C", str(remote), "log", "--format=%s", "main")
    assert log.strip() == "Publish the Home Session Companion of unit 1"


def test_publishing_again_mirrors_the_export(setup):
    root, remote = setup
    fake = GitHub(remote)
    publish(root, fake)
    again = publish(root, fake)
    assert not again.committed and not again.pages_turned_on
    assert any("nothing to push" in step for step in again.steps)
    (root.parent / "exports" / "companion" / "U01" / "media" / "race.mp4").unlink()
    third = publish(root, fake)
    assert third.committed and published(remote) == ["AI-mentor/.class-kit.json", "companion/unit1/index.html"]


def test_a_missing_repository_is_created_only_when_asked(setup):
    root, remote = setup
    with pytest.raises(companion_publish.PublishError, match="--create"):
        publish(root, GitHub(remote, exists=False))
    done = publish(root, GitHub(remote, exists=False), create=True)
    assert done.created_repo and published(remote)


@pytest.mark.parametrize("fake_args, words", [
    ({"public": False}, "is private"),
    ({"permission": "READ"}, "cannot push"),
    ({"signed_in": False}, "gh auth login"),
])
def test_publishing_stops_with_what_to_do(setup, fake_args, words):
    root, remote = setup
    with pytest.raises(companion_publish.PublishError, match=words):
        publish(root, GitHub(remote, **fake_args))
    assert published_or_empty(remote) == []


def published_or_empty(remote: Path) -> list[str]:
    try:
        return published(remote)
    except subprocess.CalledProcessError:
        return []


def test_without_an_export_or_a_repository_nothing_runs(setup, tmp_path):
    root, remote = setup
    fake = GitHub(remote)
    with pytest.raises(companion_publish.PublishError, match="export-companion 2"):
        companion_publish.publish(load_course(root, FRAMEWORK_ROOT), 2, runner=fake)
    with pytest.raises(companion_publish.PublishError, match="owner/name"):
        publish(root, fake, repo="not a repository")
    assert fake.commands == []


def test_the_clone_must_be_kept_out_of_the_course_repository(setup):
    root, remote = setup
    (root.parent / ".git" / "info" / "exclude").write_text("", encoding="utf-8")
    with pytest.raises(companion_publish.PublishError, match=r"\.git/info/exclude"):
        publish(root, GitHub(remote))


def test_a_file_over_githubs_limit_stops_it(setup, monkeypatch):
    root, remote = setup
    monkeypatch.setattr(companion_publish, "MAX_FILE", 512)
    with pytest.raises(companion_publish.PublishError, match="over 100 MB"):
        publish(root, GitHub(remote))


def test_pages_that_cannot_be_turned_on_here_are_explained(setup):
    root, remote = setup
    done = publish(root, GitHub(remote, pages_allowed=False))
    assert done.committed and not done.pages_turned_on and done.site_url == SITE
    assert any("Settings → Pages" in note for note in done.notes)


def test_a_page_exported_for_another_server_is_flagged(setup):
    root, remote = setup
    index = root.parent / "exports" / "companion" / "U01" / "index.html"
    index.write_text(index.read_text(encoding="utf-8").replace("companion-ds-27", "old-server"), encoding="utf-8")
    done = publish(root, GitHub(remote))
    assert any("export it again" in note for note in done.notes)


def test_the_command_prints_the_page_and_what_to_record(setup, monkeypatch, capsys):
    root, remote = setup
    fake = GitHub(remote)
    monkeypatch.setattr(companion_publish, "run", fake)
    real = companion_publish.publish
    monkeypatch.setattr(companion_publish, "publish", lambda *a, **k: real(*a, **{**k, "runner": fake}))
    assert main(["publish-companion", "1", "--course", str(root)]) == 0
    out = capsys.readouterr().out
    assert f"The page: {SITE}companion/unit1/" in out and f"site_url: {SITE}" in out


def test_a_page_the_plugin_did_not_write_is_not_replaced(setup):
    root, remote = setup
    fake = GitHub(remote)
    publish(root, fake)
    clone = root.parent / "exports" / "site"
    (clone / "companion/unit1/index.html").write_text("edited on GitHub", encoding="utf-8")
    (clone / "unit1").mkdir()
    (clone / "unit1/slides.html").write_text("the teacher's", encoding="utf-8")
    git("-C", str(clone), "add", "-A")
    git("-C", str(clone), "commit", "-qm", "by hand")
    git("-C", str(clone), "push", "-q", "origin", "HEAD:main")
    with pytest.raises(companion_publish.PublishError, match="did not write"):
        publish(root, fake)
    assert git("-C", str(remote), "show", "main:companion/unit1/index.html") == "edited on GitHub"
    assert "unit1/slides.html" in published(remote)


def test_the_record_at_its_old_place_is_read_and_moved(setup):
    root, remote = setup
    fake = GitHub(remote)
    publish(root, fake)
    clone = root.parent / "exports" / "site"
    (clone / "AI-mentor/.class-kit.json").rename(clone / ".class-kit.json")
    git("-C", str(clone), "add", "-A")
    git("-C", str(clone), "commit", "-qm", "the old place")
    git("-C", str(clone), "push", "-q", "origin", "HEAD:main")
    publish(root, fake)
    assert "AI-mentor/.class-kit.json" in published(remote) and ".class-kit.json" not in published(remote)


def test_the_page_leaves_its_old_place_in_the_units_folder(setup):
    root, remote = setup
    fake = GitHub(remote)
    publish(root, fake)
    clone = root.parent / "exports" / "site"
    (clone / "unit1").mkdir(exist_ok=True)
    (clone / "companion/unit1").rename(clone / "unit1/companion")
    record = clone / "AI-mentor/.class-kit.json"
    record.write_text(record.read_text(encoding="utf-8").replace("companion/unit1/", "unit1/companion/"), encoding="utf-8")
    git("-C", str(clone), "add", "-A")
    git("-C", str(clone), "commit", "-qm", "the old place")
    git("-C", str(clone), "push", "-q", "origin", "HEAD:main")
    publish(root, fake)
    assert published(remote) == ["AI-mentor/.class-kit.json", "companion/unit1/index.html", "companion/unit1/media/race.mp4"]
