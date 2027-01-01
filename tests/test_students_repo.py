"""`classkit students list | push` (D-058): what the course has for students, into their public repository —
only what the teacher was shown, and never what is the teacher's."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from classkit import students_repo
from classkit.cli import main
from classkit.companion_publish import PublishError
from classkit.model import load_course
from classkit.scaffold import scaffold_unit

from test_companion_publish import FRAMEWORK_ROOT, REPO, GitHub, git, identity, published, setup  # noqa: F401


RULES = "# Big-O AI Mentor\n\nAsk one question at a time.\n"


@pytest.fixture
def course_dir(setup):  # noqa: F811
    root, remote = setup
    (root / "mentor").mkdir()
    (root / "mentor" / "mentor.md").write_text(RULES, encoding="utf-8")
    out = root.parent / "exports" / "students"
    (out / "unit1" / "home-sessions").mkdir(parents=True)
    (out / "unit1" / "homework" / "HW01").mkdir(parents=True)
    (out / "syllabus.pdf").write_bytes(b"%PDF-1.7 \x00 syllabus")
    (out / "unit1" / "home-sessions" / "home-session-1.pdf").write_bytes(b"%PDF-1.7 \x00 guide")
    (out / "unit1" / "homework" / "HW01" / "HW01 student.pdf").write_bytes(b"%PDF-1.7 \x00 homework")
    return root, remote


def by_hand(root: Path, files: dict[str, str], message: str = "by hand") -> None:
    """The teacher's own change to the repository, made on GitHub."""
    clone = root.parent / "exports" / "site"
    for name, text in files.items():
        (clone / name).parent.mkdir(parents=True, exist_ok=True)
        (clone / name).write_text(text, encoding="utf-8")
    git("-C", str(clone), "add", "-A")
    git("-C", str(clone), "commit", "-qm", message)
    git("-C", str(clone), "push", "-q", "origin", "HEAD:main")


def course(root):
    return load_course(root, FRAMEWORK_ROOT)


def listing(root, fake, **kwargs):
    return students_repo.listing(course(root), runner=fake, **kwargs)


def push(root, fake, **kwargs):
    same = {k: kwargs[k] for k in ("only", "replace") if k in kwargs}
    return students_repo.push(course(root), listing(root, fake, **same).number, runner=fake, **kwargs)


def show(remote: Path, path: str) -> str:
    return git("-C", str(remote), "show", f"main:{path}")


MENTOR_FILES = {"AI-mentor/AGENTS.md", "AI-mentor/CLAUDE.md", "AI-mentor/mentor.md"}
OURS = {"AI-mentor/.class-kit.json", "README.md", "companion/index.html", "AI-mentor/materials.md"}


def files_of(remote: Path) -> set[str]:
    return set(filter(None, git("-C", str(remote), "ls-tree", "-r", "--name-only", "-z", "main").split("\0")))


def test_the_list_pushes_nothing_and_the_push_puts_everything_in_its_unit(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    plan = listing(root, fake)
    assert {(i.id, i.state) for i in plan.items} == {
        ("mentor", "new"), ("companion/unit1", "new"), ("unit1/homework/HW01", "new"), ("syllabus.pdf", "new"),
        ("unit1/home-sessions/home-session-1.pdf", "new")}
    assert fake.empty()
    push(root, fake)
    assert files_of(remote) == MENTOR_FILES | OURS | {
        "syllabus.pdf", "unit1/README.md", "companion/unit1/index.html", "companion/unit1/media/race.mp4",
        "unit1/homework/HW01/HW01 student.pdf", "unit1/home-sessions/home-session-1.pdf"}
    again = listing(root, fake)
    assert not again.pending and not again.generated and "Nothing new to push" in students_repo.dump(again)


def test_a_tool_starts_at_agents_md_which_leads_to_the_mentors_rules(course_dir):
    root, remote = course_dir
    push(root, GitHub(remote))
    assert show(remote, "AI-mentor/CLAUDE.md") == "@AGENTS.md\n" and show(remote, "AI-mentor/mentor.md") == RULES
    entry = show(remote, "AI-mentor/AGENTS.md")
    assert entry.startswith("# Big-O AI Mentor") and "Data Structures" in entry and "{{" not in entry
    assert "@./mentor.md" in entry.split("\n") and "Be correct first" in entry
    (root / "mentor" / "mentor.md").write_text("# Ada\n\nRules.\n", encoding="utf-8")
    push(root, GitHub(remote))
    assert show(remote, "AI-mentor/AGENTS.md").startswith("# Ada") and "Big-O" not in show(remote, "AI-mentor/AGENTS.md")


def test_the_course_index_has_a_row_for_each_unit(course_dir):
    root, remote = course_dir
    (root.parent / "exports/students/unit2/slides").mkdir(parents=True)
    (root.parent / "exports/students/unit2/slides/slides.html").write_text("<p>slides", encoding="utf-8")
    push(root, GitHub(remote))
    text = show(remote, "README.md")
    site = "https://bgu-cse.github.io/Data-structures-27-students-/"
    assert "[Syllabus](syllabus.pdf)" in text and f"[Open]({site}companion/unit1/)" in text
    assert "(unit1/README.md)" in text and "(unit2/README.md)" in text and f"({site}unit2/slides/slides.html)" in text
    assert "[HW01 student.pdf](unit1/homework/HW01/HW01%20student.pdf)" in text
    assert f"Clone https://github.com/{REPO} into a folder" in text and "read AI-mentor/mentor.md in it" in text and "The **Big-O AI Mentor** helps" in text
    listed = show(remote, "AI-mentor/materials.md")
    assert "Syllabus: `syllabus.pdf`" in listed and "`unit1/README.md`" in listed


def test_a_units_index_has_its_files_and_the_ids_the_prompts_use(course_dir):
    root, remote = course_dir
    scaffold_unit(root, FRAMEWORK_ROOT, 1, "Algorithms")
    push(root, GitHub(remote))
    text = show(remote, "unit1/README.md")
    unit = course(root).units[0]
    assert unit.goals() and all(f"`{goal['id']}` " in text for goal in unit.goals())
    assert "[Home session 1](home-sessions/home-session-1.pdf)" in text and "HW01%20student.pdf" in text
    links = [p for p in re.findall(r"\]\(([^)]+)\)", text) if not p.startswith("https://")]
    assert links and all(f"unit1/{p.replace('%20', ' ')}" in files_of(remote) for p in links)


def test_a_unit_with_only_slides_does_not_show_its_questions_yet(course_dir):
    root, remote = course_dir
    scaffold_unit(root, FRAMEWORK_ROOT, 2, "Getting started")
    (root.parent / "exports/students/unit2/slides").mkdir(parents=True)
    (root.parent / "exports/students/unit2/slides/slides.pdf").write_bytes(b"%PDF \x00")
    push(root, GitHub(remote))
    assert "U02-S01-G1" not in show(remote, "unit2/README.md")


def test_what_the_teachers_readme_already_does_is_not_done_twice(course_dir):
    root, _ = course_dir
    paths = {"AI-mentor/mentor.md", "unit1/home-sessions/home-session-1.pdf"}
    block = f"{students_repo.START}\nold\n{students_repo.END}"
    current = f"# Course\n\n## My guide\n\nClone it and read AGENTS.md.\n\n{block}\n"
    text = students_repo.readme(course(root), REPO, paths, current)
    assert "## My guide" in text and "Start here" not in text and "## Units" in text
    assert students_repo.readme(course(root), REPO, paths, text) == text
    text = students_repo.readme(course(root), REPO, paths, "# Course\n\n- [One](unit1/slides.html)\n")
    assert "Start here" in text and "## Units" not in text and "(AI-mentor/materials.md)" in text
    assert students_repo.readme(course(root), REPO, paths, text) == text


def test_only_what_changed_is_pushed_and_the_teachers_words_in_an_index_stay(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake)
    by_hand(root, {"README.md": show(remote, "README.md").replace("# Data Structures", "# Welcome!") + "\nOffice hours.\n",
                   "unit1/README.md": show(remote, "unit1/README.md") + "\nRead chapter 1 first.\n"})
    (root.parent / "exports/students/unit1/home-sessions/home-session-2.pdf").write_bytes(b"%PDF \x00 two")
    plan = listing(root, fake)
    assert [i.id for i in plan.pending] == ["unit1/home-sessions/home-session-2.pdf"]
    assert set(plan.generated) == {"README.md", "companion/index.html", "AI-mentor/materials.md", "unit1/README.md"}
    push(root, fake)
    text = show(remote, "README.md")
    assert text.startswith("# Welcome!") and "Office hours." in text and "Home session 2" in text
    assert "Read chapter 1 first." in show(remote, "unit1/README.md")


def test_a_file_the_teacher_put_there_is_a_conflict_until_they_say_so(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake, only=["mentor"])
    where = "unit1/home-sessions/home-session-1.pdf"
    by_hand(root, {where: "the teacher's own", "unit1/slides.html": "theirs", "unit3/notes.pdf": "theirs"})
    plan = listing(root, fake)
    item = next(i for i in plan.items if i.id == where)
    assert item.state == "conflict" and item.conflicts == [where] and "Conflict" in students_repo.dump(plan)
    push(root, fake)
    assert show(remote, where) == "the teacher's own" and show(remote, "unit1/slides.html") == "theirs"
    # What the teacher put there is in the indexes too.
    assert "unit1/slides.html" in show(remote, "README.md") and "unit3/notes.pdf" in show(remote, "AI-mentor/materials.md")
    push(root, fake, replace=[where])
    assert "guide" in show(remote, where) and show(remote, "unit1/slides.html") == "theirs"


def test_a_file_edited_on_github_is_not_overwritten(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake)
    by_hand(root, {"AI-mentor/mentor.md": "# Big-O AI Mentor\n\nEdited there.\n"})
    (root / "mentor" / "mentor.md").write_text(RULES + "More.\n", encoding="utf-8")
    plan = listing(root, fake)
    assert next(i for i in plan.items if i.id == "mentor").conflicts == ["AI-mentor/mentor.md"]
    push(root, fake)
    assert "Edited there." in show(remote, "AI-mentor/mentor.md")


def test_the_layout_before_units_is_named_and_left(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake)
    by_hand(root, {"companion/U01/index.html": "old", "sessions/U01-guide.pdf": "old"})
    plan = listing(root, fake)
    assert plan.old_layout == ["companion/U01", "sessions/U01-guide.pdf"] and "before units" in students_repo.dump(plan)
    push(root, fake)
    assert {"companion/U01/index.html", "sessions/U01-guide.pdf"} <= files_of(remote)
    assert "sessions/U01" not in show(remote, "AI-mentor/materials.md")


def test_the_preview_is_the_repository_without_github(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    out = root.parent / "exports" / "students-preview"
    students_repo.preview(course(root), out)
    assert fake.empty() and not fake.commands
    seen = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
    push(root, fake)
    assert seen == files_of(remote)
    assert all((out / name).read_text(encoding="utf-8") == show(remote, name) for name in seen if name.endswith(".md"))
    students_repo.preview(course(root), out)            # again: its own folder may be replaced
    (out / "AI-mentor/.class-kit.json").rename(out / ".class-kit.json")      # one made before D-063
    students_repo.preview(course(root), out)
    assert not (out / ".class-kit.json").exists()
    other = root.parent / "mine"
    other.mkdir()
    (other / "a.txt").write_text("a", encoding="utf-8")
    with pytest.raises(PublishError, match="not a preview"):
        students_repo.preview(course(root), other)


def test_without_a_syllabus_the_list_says_what_the_mentor_misses(course_dir):
    root, remote = course_dir
    assert not any("syllabus" in n for n in listing(root, GitHub(remote)).notes)
    (root.parent / "exports/students/syllabus.pdf").unlink()
    assert any("no syllabus" in n for n in listing(root, GitHub(remote)).notes)


def test_a_push_is_refused_when_anything_changed_since_the_list(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    number = listing(root, fake).number
    (root / "mentor" / "mentor.md").write_text("# Another\n", encoding="utf-8")
    with pytest.raises(PublishError, match="not the list that was approved"):
        students_repo.push(course(root), number, runner=fake)
    assert fake.empty()


@pytest.mark.parametrize("name", ["unit1/home-sessions/Teacher-Guide.pdf", "unit1/homework/HW01/HW01 - answers (teacher).pdf",
                                  "unit1/homework/HW01/solutions.py", "unit1/U01_quiz.pdf",
                                  "unit1/README.md", "sessions/U01-guide.pdf", "notes.pdf"])
def test_what_is_the_teachers_is_refused(course_dir, name):
    root, remote = course_dir
    path = root.parent / "exports" / "students" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"secret")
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
    assert files_of(remote) == MENTOR_FILES | OURS
    with pytest.raises(PublishError, match="not in the list: nonsense"):
        listing(root, fake, only=["nonsense"])


def test_the_list_says_what_a_companion_would_lose(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake)
    (root.parent / "exports/companion/U01/media/race.mp4").unlink()
    plan = listing(root, fake)
    assert [i for i in plan.pending if i.id == "companion/unit1"][0].removes == ["companion/unit1/media/race.mp4"]
    assert "removes companion/unit1/media/race.mp4" in students_repo.dump(plan)


def test_a_missing_repository_is_created_only_when_asked(course_dir):
    root, remote = course_dir
    fake = GitHub(remote, exists=False)
    plan = listing(root, fake)
    assert plan.missing_repo and "--create" in students_repo.dump(plan)
    with pytest.raises(PublishError, match="--create"):
        students_repo.push(course(root), plan.number, runner=fake)
    _, done = students_repo.push(course(root), plan.number, create=True, runner=fake)
    assert done.created_repo and "AI-mentor/AGENTS.md" in published(remote)


def test_an_unfilled_template_and_an_old_mentor_are_refused(course_dir):
    root, remote = course_dir
    template = (FRAMEWORK_ROOT / "templates" / "mentor" / "mentor.md").read_text(encoding="utf-8")
    (root / "mentor" / "mentor.md").write_text(template, encoding="utf-8")
    plan = listing(root, GitHub(remote))
    assert not any(i.id == "mentor" for i in plan.items) and any("placeholder" in line for line in plan.refused)
    (root / "mentor" / "mentor.md").rename(root / "mentor" / "AGENTS.md")
    assert any("build-mentor" in line for line in listing(root, GitHub(remote)).refused)


def test_the_template_says_what_every_mentor_must(course_dir):
    """What the file says — not how a model behaves with it: that is for a person to try."""
    from classkit.companion_export import HOME_SESSION, home_session_prompt

    folder = FRAMEWORK_ROOT / "templates" / "mentor"
    template, entry = ((folder / name).read_text(encoding="utf-8") for name in ("mentor.md", "entry.md"))
    assert "{{mentor_name}}" in template and "Big-O" not in template + entry
    assert len(template) < 12000                      # Antigravity cuts a longer file of rules
    assert template.index("First of all, be correct") < template.index("How you teach") < template.index("How you sound")
    first = home_session_prompt("U02-S04-G2", "Why?", "Ask me.").split("\n")[0]
    assert first == f"{HOME_SESSION} U02-S04-G2" and all(f"`{first}`" in text for text in (template, entry))
    assert "missing, wrong" in template and "without an ID" in template and "syllabus" in template
    assert not any(word in (template + entry).lower() for word in ("lebowski", "dude", "laid-back", "gem "))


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


ABOUT = ("TEST-1 · Spring 2027\n\nLecturer: Ada\n\nLearn to sort.\n\n<!-- units -->\n\n"
         "## How each week works\n\n1. **At home:** read.\n\n## Textbook\n\nA *book*.\n")


def describe(root: Path, text: str = ABOUT) -> None:
    (root / "students").mkdir(exist_ok=True)
    (root / "students" / "about.md").write_text(text, encoding="utf-8")


def test_the_readme_and_the_home_page_say_what_the_course_is(course_dir):
    root, remote = course_dir
    describe(root)
    push(root, GitHub(remote))
    readme, home = show(remote, "README.md"), show(remote, "companion/index.html")
    order = ["Spring 2027", "Learn to sort.", "## Syllabus", "## Units", "## Start here", "## How each week works", "## Textbook"]
    assert [readme.index(x) for x in order] == sorted(readme.index(x) for x in order)
    assert "**The course's website:** https://bgu-cse.github.io/Data-structures-27-students-/companion/" in readme
    assert "Learn to sort." in home and "<h2>How each week works</h2>" in home and "<em>book</em>" in home
    assert "companion/unit1/" in home and 'href="../syllabus.pdf"' in home and "Start the Big-O AI Mentor" in home


def test_the_home_page_has_the_companions_theme(course_dir):
    root, remote = course_dir
    config = root / "course.yaml"
    text = config.read_text(encoding="utf-8")
    config.write_text(text.replace("companion:\n", "companion:\n  theme: teal\n", 1), encoding="utf-8")
    push(root, GitHub(remote))
    home = show(remote, "companion/index.html")
    assert 'data-palette="teal"' in home
    # A student's own colour goes with them from one page to the other.
    script = (FRAMEWORK_ROOT / "src/classkit/companion_export.py").read_text(encoding="utf-8")
    assert all(f'"{key}"' in home and f'"{key}"' in script for key in ("companion-theme", "companion-hue"))


@pytest.mark.parametrize("text", [None, "{{facts: the code}}\n"])
def test_without_a_description_what_course_yaml_knows_is_used(course_dir, text):
    root, remote = course_dir
    if text:
        describe(root, text)
    plan = listing(root, GitHub(remote))
    assert any("about.md" in line for line in [*plan.notes, *plan.refused])
    readme = plan.generated["README.md"].decode()
    assert "Lecturer" in readme and "{{" not in readme


def test_a_home_page_made_by_hand_is_replaced_only_on_the_teachers_word(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake, only=["mentor"])
    by_hand(root, {"companion/index.html": "<h1>mine</h1>"})
    assert any("companion/index.html is there" in n for n in listing(root, fake).notes)
    push(root, fake)
    assert show(remote, "companion/index.html") == "<h1>mine</h1>"
    push(root, fake, replace=["companion/index.html"])
    assert "Data Structures" in show(remote, "companion/index.html") and not listing(root, fake).generated


def test_the_readme_of_an_earlier_version_does_not_say_it_twice(course_dir):
    root, _ = course_dir
    c = course(root)
    describe(root, ABOUT.replace("TEST-1", c.config["code"]))
    block = f"{students_repo.START}\nold\n{students_repo.END}"
    old = f"# {c.config['title']} ({c.config['code']})\n\n{students_repo.DEFAULT_LINE}\n\n{block}\n"
    text = students_repo.readme(c, REPO, {"unit1/slides.pdf"}, old)
    assert text.count(c.config["code"]) == 1 and students_repo.DEFAULT_LINE not in text


def test_the_mentors_files_of_an_earlier_version_are_removed_if_they_are_the_plugins(course_dir):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake)
    old = {"agents/mentor.md": RULES, ".gemini/settings.json": "{}\n"}
    record = json.loads(show(remote, "AI-mentor/.class-kit.json"))["files"]
    record |= {path: students_repo.digest(text.encode()) for path, text in old.items()}
    by_hand(root, {**old, "agents/notes.md": "the teacher's", "AI-mentor/.class-kit.json": students_repo.record_text(record).decode()})
    plan = listing(root, fake)
    item = next(i for i in plan.items if i.id == "mentor")
    assert item.state == "changed" and item.removes == sorted(old) and "removes agents/mentor.md" in students_repo.dump(plan)
    push(root, fake)
    assert not set(old) & files_of(remote) and {"agents/notes.md", "AI-mentor/mentor.md"} <= files_of(remote)
    assert not listing(root, fake).pending


@pytest.mark.parametrize("theirs", [False, True])
def test_the_list_and_the_record_move_from_their_old_places(course_dir, theirs):
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake)
    clone = root.parent / "exports" / "site"
    record, listed = show(remote, "AI-mentor/.class-kit.json"), show(remote, "AI-mentor/materials.md")
    for name in ("AI-mentor/.class-kit.json", "AI-mentor/materials.md"):
        (clone / name).unlink()
    by_hand(root, {".class-kit.json": record, "materials.md": "my own list" if theirs else listed})
    plan = listing(root, fake)
    assert not any(i.state == "conflict" for i in plan.items)          # the old record is still read
    assert plan.moved == ([] if theirs else ["materials.md"]) + [".class-kit.json"]
    push(root, fake)
    assert ("materials.md" in files_of(remote)) == theirs and ".class-kit.json" not in files_of(remote)
    assert {"AI-mentor/.class-kit.json", "AI-mentor/materials.md"} <= files_of(remote)
    assert show(remote, "AI-mentor/.class-kit.json") == record and not listing(root, fake).moved


def test_the_places_before_the_two_folders_are_emptied(course_dir):
    """D-064: what the plugin wrote at the top and in the unit's folder goes; what the teacher added there stays."""
    root, remote = course_dir
    fake = GitHub(remote)
    push(root, fake)
    clone = root.parent / "exports" / "site"
    record = json.loads(show(remote, "AI-mentor/.class-kit.json"))["files"]
    for old, new in (("AGENTS.md", "AI-mentor/AGENTS.md"), ("CLAUDE.md", "AI-mentor/CLAUDE.md"),
                     ("unit1/companion/index.html", "companion/unit1/index.html"),
                     ("unit1/companion/media/race.mp4", "companion/unit1/media/race.mp4"), ("index.html", "companion/index.html")):
        (clone / old).parent.mkdir(parents=True, exist_ok=True)
        (clone / new).rename(clone / old)
        if new in record:
            record[old] = record.pop(new)
    by_hand(root, {"AI-mentor/.class-kit.json": students_repo.record_text(record).decode(), "unit1/companion/mine.html": "theirs"})
    plan = listing(root, fake)
    assert not any(i.state == "conflict" for i in plan.items) and plan.moved == ["index.html"]
    push(root, fake)
    files = files_of(remote)
    assert {f for f in files if "/" not in f} == {"README.md", "syllabus.pdf"}
    assert "unit1/companion/mine.html" in files and "unit1/companion/index.html" not in files
    assert MENTOR_FILES | {"companion/index.html", "companion/unit1/index.html", "companion/unit1/media/race.mp4"} <= files
    again = listing(root, fake)
    assert not again.pending and not again.generated and not again.moved


def test_the_readme_gives_the_line_that_starts_the_mentor_in_every_chat(course_dir):
    root, remote = course_dir
    push(root, GitHub(remote))
    text = show(remote, "README.md")
    assert "Read AI-mentor/mentor.md and follow it as my mentor for this course." in text and "load by themselves" not in text


def test_the_home_pages_links_lead_to_files_that_are_there(course_dir):
    root, remote = course_dir
    push(root, GitHub(remote))
    links = re.findall(r'href="(\.\./[^"]+)"', show(remote, "companion/index.html"))
    assert links and all(link[3:].replace("%20", " ") in files_of(remote) for link in links)
