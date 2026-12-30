"""`classkit students list | push` (D-058): what the course has for students, into their public repository —
only what the teacher was shown, and never what is the teacher's."""

from __future__ import annotations

from pathlib import Path

import pytest

from classkit import students_repo
from classkit.cli import main
from classkit.companion_publish import PublishError
from classkit.model import load_course

from test_companion_publish import FRAMEWORK_ROOT, REPO, GitHub, git, identity, published, setup  # noqa: F401


@pytest.fixture
def course_dir(setup):  # noqa: F811
    root, remote = setup
    (root / "mentor").mkdir()
    (root / "mentor" / "AGENTS.md").write_text("# Big-O AI Mentor\n\nAsk one question at a time.\n", encoding="utf-8")
    out = root.parent / "exports" / "students"
    (out / "sessions").mkdir(parents=True)
    (out / "homework" / "HW01").mkdir(parents=True)
    (out / "sessions" / "U01-study-guide.pdf").write_bytes(b"%PDF-1.7 \x00 guide")
    (out / "homework" / "HW01" / "HW01 student.pdf").write_bytes(b"%PDF-1.7 \x00 homework")
    return root, remote


def course(root):
    return load_course(root, FRAMEWORK_ROOT)


def listing(root, fake, **kwargs):
    return students_repo.listing(course(root), runner=fake, **kwargs)


def push(root, fake, **kwargs):
    only = kwargs.get("only")
    return students_repo.push(course(root), listing(root, fake, only=only).number, runner=fake, **kwargs)


def show(remote: Path, path: str) -> str:
    return git("-C", str(remote), "show", f"main:{path}")


def test_the_list_pushes_nothing_and_the_push_puts_everything_in_its_place(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    plan = listing(root, fake)
    assert {(i.id, i.state) for i in plan.items} == {
        ("mentor", "new"), ("companion/U01", "new"), ("homework/HW01", "new"), ("sessions/U01-study-guide.pdf", "new")}
    assert fake.empty()
    push(root, fake)
    names = git("-C", str(remote), "ls-tree", "-r", "--name-only", "-z", "main").split("\0")
    assert set(filter(None, names)) == {
        ".gemini/settings.json", "AGENTS.md", "CLAUDE.md", "README.md", "materials.md", "companion/U01/index.html",
        "companion/U01/media/race.mp4", "homework/HW01/HW01 student.pdf", "sessions/U01-study-guide.pdf"}
    assert show(remote, "CLAUDE.md") == "@AGENTS.md\n"
    again = listing(root, fake)
    assert not again.pending and not again.generated and "Nothing new to push" in students_repo.dump(again)


def test_the_readme_has_a_row_for_each_unit_with_its_links(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake)
    text = show(remote, "README.md")
    assert "[U01 study guide](sessions/U01-study-guide.pdf)" in text
    assert f"Clone https://github.com/{REPO} into a folder" in text and "The **Big-O AI Mentor** helps" in text


def test_a_guide_the_teacher_wrote_is_the_only_one(course_dir):
    root, remote = course_dir
    paths = {"AGENTS.md", "sessions/U01-study-guide.pdf"}
    current = f"# Course\n\n## My guide\n\nClone it and read AGENTS.md.\n\n{students_repo.START}\nold\n{students_repo.END}\n"
    text = students_repo.readme(course(root), REPO, paths, current)
    assert "## My guide" in text and "Start here" not in text and "## Units" in text
    assert students_repo.readme(course(root), REPO, paths, text) == text


def test_the_readme_and_the_materials_list_link_each_file(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake)
    text = show(remote, "README.md")
    assert "[Open](https://bgu-cse.github.io/Data-structures-27-students-/companion/U01/)" in text
    assert "[HW01 student.pdf](homework/HW01/HW01%20student.pdf)" in text
    assert "`sessions/U01-study-guide.pdf`" in show(remote, "materials.md")


def test_only_what_changed_is_pushed_and_the_teachers_words_in_the_readme_stay(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake)
    clone = root.parent / "exports" / "site"
    readme = clone / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8").replace("# Data Structures", "# Welcome!") + "\nOffice hours.\n",
                      encoding="utf-8")
    git("-C", str(clone), "commit", "-qam", "by hand")
    git("-C", str(clone), "push", "-q", "origin", "HEAD:main")
    (root.parent / "exports/students/sessions/U02-study-guide.pdf").write_bytes(b"%PDF \x00 two")
    plan = listing(root, fake)
    assert [i.id for i in plan.pending] == ["sessions/U02-study-guide.pdf"]
    assert set(plan.generated) == {"README.md", "materials.md"}
    push(root, fake)
    text = show(remote, "README.md")
    assert text.startswith("# Welcome!") and "Office hours." in text and "U02 study guide" in text


def test_a_push_is_refused_when_anything_changed_since_the_list(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    number = listing(root, fake).number
    (root / "mentor" / "AGENTS.md").write_text("# Another\n", encoding="utf-8")
    with pytest.raises(PublishError, match="not the list that was approved"):
        students_repo.push(course(root), number, runner=fake)
    assert fake.empty()


@pytest.mark.parametrize("name", ["sessions/U01-Teacher-Guide.pdf", "homework/HW01/HW01 - answers (teacher).pdf",
                                  "homework/HW01/solutions.py", "sessions/U01_quiz.pdf"])
def test_what_is_the_teachers_is_refused(course_dir, name):
    root, remote = course_dir
    (root.parent / "exports" / "students" / name).write_bytes(b"secret")
    fake = GitHub(remote)
    plan = listing(root, fake)
    assert any(name in line for line in plan.refused)
    push(root, fake)
    assert "secret" not in git("-C", str(remote), "log", "-p", "--text", "main")


def test_the_rest_of_exports_is_not_looked_at(course_dir):
    root, remote = course_dir
    (root.parent / "exports" / "U02-Student-Guide.pdf").write_bytes(b"x")
    plan = listing(root, GitHub(remote))
    assert not any("U02" in i.id for i in plan.items)


def test_only_some_of_it(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake, only=["mentor"])
    assert published(remote) == [".gemini/settings.json", "AGENTS.md", "CLAUDE.md", "README.md", "materials.md"]
    with pytest.raises(PublishError, match="not in the list: nonsense"):
        listing(root, fake, only=["nonsense"])


def test_a_page_that_is_only_in_the_repository_stays_and_is_named(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake)
    clone = root.parent / "exports" / "site"
    (clone / "companion" / "U002").mkdir()
    (clone / "companion" / "U002" / "index.html").write_text("second", encoding="utf-8")
    git("-C", str(clone), "add", "-A")
    git("-C", str(clone), "commit", "-qm", "by hand")
    git("-C", str(clone), "push", "-q", "origin", "HEAD:main")
    plan = listing(root, fake)
    assert plan.only_there == ["companion/U002"] and set(plan.generated) == {"README.md", "materials.md"}
    push(root, fake)
    assert "companion/U002/index.html" in published(remote) and "companion/U002/" in show(remote, "README.md")
    # One that only forwards is not listed.
    (clone / "companion" / "U002" / "index.html").write_text(
        '<meta http-equiv="refresh" content="0; url=../U01/">', encoding="utf-8")
    git("-C", str(clone), "commit", "-qam", "by hand")
    git("-C", str(clone), "push", "-q", "origin", "HEAD:main")
    push(root, fake)
    assert "U002" not in show(remote, "README.md") and "companion/U002/index.html" in published(remote)


def test_the_list_says_what_a_companion_would_lose(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake)
    (root.parent / "exports/companion/U01/media/race.mp4").unlink()
    plan = listing(root, fake)
    assert plan.pending[0].removes == ["companion/U01/media/race.mp4"]
    assert "removes companion/U01/media/race.mp4" in students_repo.dump(plan)


def test_a_missing_repository_is_created_only_when_asked(course_dir):
    root, remote = course_dir
    fake = GitHub(remote, exists=False)
    plan = listing(root, fake)
    assert plan.missing_repo and "--create" in students_repo.dump(plan)
    with pytest.raises(PublishError, match="--create"):
        students_repo.push(course(root), plan.number, runner=fake)
    _, done = students_repo.push(course(root), plan.number, create=True, runner=fake)
    assert done.created_repo and "AGENTS.md" in published(remote)


def test_an_unfilled_template_is_refused_and_the_template_has_places_to_fill(course_dir):
    root, remote = course_dir
    template = (FRAMEWORK_ROOT / "templates" / "mentor" / "AGENTS.md").read_text(encoding="utf-8")
    assert "{{mentor_name}}" in template and len(template) < 12000
    (root / "mentor" / "AGENTS.md").write_text(template, encoding="utf-8")
    plan = listing(root, GitHub(remote))
    assert not any(i.id == "mentor" for i in plan.items) and any("placeholder" in line for line in plan.refused)


def test_the_mentor_does_not_trouble_the_validator(course_dir, capsys):
    root, _ = course_dir
    assert main(["validate", str(root)]) == 0, capsys.readouterr().out


def test_the_command_prints_the_plan_and_what_to_record(course_dir, capsys, monkeypatch):
    root, remote = course_dir
    fake = GitHub(remote)
    monkeypatch.setattr(students_repo.listing, "__kwdefaults__", {**students_repo.listing.__kwdefaults__, "runner": fake})
    monkeypatch.setattr(students_repo.push, "__kwdefaults__", {**students_repo.push.__kwdefaults__, "runner": fake})
    assert main(["students", "list", "--course", str(root)]) == 0
    out = capsys.readouterr().out
    number = out.rsplit("--plan ", 1)[1].strip()
    assert main(["students", "push", "--plan", number, "--course", str(root)]) == 0
    assert f"agent_repo_url: https://github.com/{REPO}" in capsys.readouterr().out
    assert main(["students", "push", "--plan", "0000", "--course", str(root)]) == 2
