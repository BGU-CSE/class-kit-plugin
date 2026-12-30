"""The students' repository (D-058, spec §8.12): `classkit students list | push`.

One public GitHub repository per course (`course.yaml` `companion.repo`) holds what students use:

    AGENTS.md              the AI Mentor's rules, from course/mentor/AGENTS.md
    CLAUDE.md              one line, @AGENTS.md; .gemini/settings.json does the same for Gemini CLI
    materials.md           everything published, for the mentor to read; generated
    README.md              for students; the part between the class-kit marks is generated
    companion/UNN/         the Home Session Companions, from exports/companion/
    sessions/              the study guides, from exports/students/sessions/
    homework/HWNN/         the homeworks' student documents, from exports/students/homework/

* **`exports/students/` is the door.** A document goes out only because the teacher's go-ahead put it
  there; nothing is picked up from the rest of `exports/`, where answers and teacher guides are too.
  A file whose name says it is for the teacher is refused even there.
* **`list` changes nothing** outside `exports/site/`: it compares with the repository, says what is new
  or changed, and gives the plan a number. **`push` takes that number** and refuses when anything has
  changed since: what is pushed is what the teacher was shown.
* **Nothing is removed**, but in a companion's own folder, which mirrors its export — and the list says so.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

from .companion_publish import (LARGE_FILE, MAX_FILE, NoRepository, Publication, PublishError, _git, derived_site,
                                export_files, open_clone, students_repo, turn_on_pages)
from .companion_server import Runner, run
from .model import Course

MENTOR = Path("mentor") / "AGENTS.md"          # in course/
OUTBOX = Path("exports") / "students"          # beside course/
START, END = "<!-- class-kit:start -->", "<!-- class-kit:end -->"
UNIT_DIR = re.compile(r"^U(\d+)$")
HOMEWORK_DIR = re.compile(r"^HW\d+$")
#: A word in a file's name that says it is not for students.
TEACHERS = {"answer", "answers", "solution", "solutions", "rubric", "rubrics", "teacher", "teachers",
            "instructor", "instructors", "key", "quiz", "quizzes", "exam", "exams", "plan"}
GEMINI = '{\n  "context": {\n    "fileName": ["AGENTS.md"]\n  }\n}\n'


@dataclass
class Item:
    """What is approved and pushed as one: the mentor, a unit's companion, a guide, a homework."""

    id: str
    title: str
    files: dict[str, bytes]
    mirrors: str = ""                       # the folder of the repository it owns, if any
    state: str = ""                         # new | changed | same
    removes: list[str] = field(default_factory=list)


@dataclass
class Plan:
    repo: str
    number: str = ""
    items: list[Item] = field(default_factory=list)
    generated: dict[str, bytes] = field(default_factory=dict)   # README.md, materials.md: what will change
    only_there: list[str] = field(default_factory=list)
    refused: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    missing_repo: bool = False

    @property
    def pending(self) -> list[Item]:
        return [item for item in self.items if item.state != "same"]


def _same(a: bytes, b: bytes) -> bool:
    """Equal, line endings apart in a text: git on Windows rewrites them in the clone."""
    if a == b:
        return True
    return b"\0" not in a[:8000] and a.replace(b"\r\n", b"\n") == b.replace(b"\r\n", b"\n")


def _forwards(page: Path) -> bool:
    """A page kept at an old address only to send students to the new one: not a material."""
    return page.name == "index.html" and page.stat().st_size < 4096 and b'http-equiv="refresh"' in page.read_bytes()


def for_the_teacher(path: Path) -> bool:
    return any(word in TEACHERS for part in path.parts for word in re.split(r"[^a-z]+", part.lower()))


def collect(course: Course) -> tuple[list[Item], list[str]]:
    """What the course has for students, and what is refused, each with why."""
    items: list[Item] = []
    refused: list[str] = []
    repo_root = course.root.parent

    mentor = course.root / MENTOR
    if mentor.is_file():
        text = mentor.read_bytes()
        if b"{{" in text:
            refused.append(f"course/{MENTOR.as_posix()}: a {{{{placeholder}}}} is still in it")
        else:
            items.append(Item("mentor", "the AI Mentor's rules", {
                "AGENTS.md": text, "CLAUDE.md": b"@AGENTS.md\n", ".gemini/settings.json": GEMINI.encode()}))

    companions = repo_root / "exports" / "companion"
    for folder in sorted(companions.iterdir()) if companions.is_dir() else []:
        if folder.is_dir() and UNIT_DIR.match(folder.name) and (folder / "index.html").is_file():
            where = f"companion/{folder.name}"
            items.append(Item(where, f"the Home Session Companion {folder.name}", {
                f"{where}/{f.relative_to(folder).as_posix()}": f.read_bytes() for f in export_files(folder)},
                mirrors=where))

    outbox = repo_root / OUTBOX
    homework: dict[str, dict[str, bytes]] = {}
    for file in sorted(p for p in outbox.rglob("*") if p.is_file()) if outbox.is_dir() else []:
        path = file.relative_to(outbox)
        if any(part.startswith(".") for part in path.parts):
            continue
        name = path.as_posix()
        if for_the_teacher(path):
            refused.append(f"{(OUTBOX / path).as_posix()}: its name says it is not for students")
        elif path.parts[0] == "sessions" and len(path.parts) == 2:
            items.append(Item(name, f"the study guide {file.name}", {name: file.read_bytes()}))
        elif path.parts[0] == "homework" and len(path.parts) >= 3 and HOMEWORK_DIR.match(path.parts[1]):
            homework.setdefault(path.parts[1], {})[name] = file.read_bytes()
        else:
            refused.append(f"{(OUTBOX / path).as_posix()}: put it in sessions/, or in homework/HW01/")
    for number, files in homework.items():
        items.append(Item(f"homework/{number}", f"homework {number}", files))
    return items, refused


# --- what is generated ------------------------------------------------------------------------------

def _unit_of(name: str) -> int | None:
    match = re.match(r"^U(\d+)", name)
    return int(match.group(1)) if match else None


def published(paths: set[str]) -> tuple[dict[int, dict[str, list[str]]], dict[str, list[str]], list[str]]:
    """From the repository's files: per unit its guides and companion pages, per homework its files, and
    the guides of no unit."""
    units: dict[int, dict[str, list[str]]] = {}
    homework: dict[str, list[str]] = {}
    other: list[str] = []
    for path in sorted(paths):
        parts = path.split("/")
        if parts[0] == "companion" and len(parts) == 3 and parts[2] == "index.html":
            kind, unit = "companion", _unit_of(parts[1])
        elif parts[0] == "sessions" and len(parts) == 2:
            kind, unit = "sessions", _unit_of(parts[1])
        elif parts[0] == "homework" and len(parts) >= 3:
            homework.setdefault(parts[1], []).append(path)
            continue
        else:
            continue
        if unit is None:
            other.append(path)
        else:
            units.setdefault(unit, {"companion": [], "sessions": []})[kind].append(path)
    return units, homework, other


def _titles(course: Course) -> dict[int, str]:
    titles = {}
    for entry in (course.syllabus.data.get("unit_map") or []) if course.syllabus else []:
        if isinstance(entry, dict):
            number = entry.get("number") or _unit_of(str(entry.get("id") or "")) or 0
            titles[int(number)] = str(entry.get("title") or "")
    return titles


def _label(path: str) -> str:
    return re.sub(r"[-_]+", " ", Path(path).stem)


def _cell(links: list[tuple[str, str]]) -> str:
    return "<br>".join(f"[{text.replace('|', '/')}]({url.replace(' ', '%20')})" for text, url in links) or "—"


def mentor_guide(course: Course, repo: str) -> list[str]:
    """How a student starts the mentor, and keeps it for the semester."""
    mentor = course.root / MENTOR
    heading = re.search(r"^# (.+)$", mentor.read_text(encoding="utf-8"), re.M) if mentor.is_file() else None
    name = heading.group(1).strip() if heading else "AI Mentor"
    return f"""## Start here: your AI Mentor for the whole semester

The **{name}** helps you find the answer yourself: it gives hints first, and it does not solve written homework. \
It can be wrong, so check what it tells you.

### The first time

You need [Git](https://git-scm.com/downloads) on your computer, and one of these tools: Claude Code, Codex or Antigravity.

1. Open the tool and paste this:

   ```text
   Clone https://github.com/{repo} into a folder on my computer, read AGENTS.md, and follow it as my mentor for this course.
   ```

2. The tool may ask for permission to download the files. Check that the address is the one above, and allow it.
3. Open the new folder, `{repo.split("/")[1]}`, as your project in the tool, and start a new chat there. From now on, \
the mentor's rules load by themselves.

### Every week

- **Keep one folder for the whole semester**, and open every chat from it. Then all your chats for the course stay together.
- **Get the newest files first.** Write: *"Pull the latest version of the course repository."*
- **Start a new chat for each unit**, or for each study session. Very long chats get slower, and the mentor can lose \
earlier details.
- **Say where you are.** A new chat may not know what you said in an old one: name the unit, the session, and what you \
did not understand.
- **Keep your own notes in another folder**, so that they do not get in the way when you update this one.

You can say at any time: **easier**, **harder**, **quiz me**, **interview me**, **just tell me**.

**In a chat in the browser** (ChatGPT, Gemini, Claude), make a project for the course there, add [AGENTS.md](AGENTS.md) and \
the unit's files to it, and ask it to follow the rules in AGENTS.md.
""".split("\n")


def readme_block(course: Course, repo: str, paths: set[str], guide: bool = True) -> str:
    units, homework, other = published(paths)
    site, titles = derived_site(repo), _titles(course)
    lines = [START, "<!-- Written by Class Kit at each update: edit outside these two marks. -->", ""]
    if guide and "AGENTS.md" in paths:
        lines += mentor_guide(course, repo)
    if units:
        lines += ["## Units", "", "| Unit | Study guide | Home study page |", "|---|---|---|"]
        for number, have in sorted(units.items()):
            name = f"{number}. {titles[number]}" if titles.get(number) else str(number)
            guides = [(_label(p), p) for p in have["sessions"]]
            pages = [("Open" if len(have["companion"]) == 1 else p.split("/")[1],
                      f"{site}{p.removesuffix('index.html')}") for p in have["companion"]]
            lines.append(f"| {name.replace('|', '/')} | {_cell(guides)} | {_cell(pages)} |")
        lines.append("")
    if homework:
        lines += ["## Homework", "", "| Homework | Files |", "|---|---|"]
        for number, files in sorted(homework.items()):
            lines.append(f"| {number} | {_cell([(Path(p).name, p) for p in files])} |")
        lines.append("")
    if other:
        lines += ["## Other", "", *[f"- [{_label(p)}]({p.replace(' ', '%20')})" for p in other], ""]
    return "\n".join([*lines, END])


def readme(course: Course, repo: str, paths: set[str], current: str | None) -> str:
    """The README with its generated part brought up to date; everything else in it stays."""
    # The teacher's own words about the mentor, outside the marks, are the guide: no second one.
    own = "" if current is None else current
    if START in own and END in own[own.index(START):]:
        head, rest = own.split(START, 1)
        own = head + rest.split(END, 1)[1]
    block = readme_block(course, repo, paths, guide="AGENTS.md" not in own)
    if current is None:
        code = str(course.config.get("code") or "").strip()
        title = str(course.config.get("title") or "The course").strip()
        return (f"# {title}{f' ({code})' if code else ''}\n\nThe course's materials for students.\n\n{block}\n")
    current = current.replace("\r\n", "\n")
    if START in current and END in current[current.index(START):]:
        head, rest = current.split(START, 1)
        return head + block + rest.split(END, 1)[1]
    return f"{current.rstrip()}\n\n{block}\n"


def materials(course: Course, repo: str, paths: set[str]) -> str:
    """`materials.md`: what is published, for the mentor to read."""
    units, homework, other = published(paths)
    site, titles = derived_site(repo), _titles(course)
    lines = ["# Course materials", "",
             "Everything published for students. The AI Mentor reads this list to find the files: what is not "
             "here is not published. Class Kit writes this file at each update.", "",
             f"Repository: https://github.com/{repo}", "", "## Units", ""]
    if not units:
        lines += ["None published yet.", ""]
    for number, have in sorted(units.items()):
        lines += [f"### Unit {number}{f': {titles[number]}' if titles.get(number) else ''}", ""]
        lines += [f"- Study guide: `{p}` — {site}{p.replace(' ', '%20')}" for p in have["sessions"]]
        lines += [f"- Home study page: `{p}` — {site}{p.removesuffix('index.html')}" for p in have["companion"]]
        lines.append("")
    lines += ["## Homework", ""]
    if not homework:
        lines += ["None published yet.", ""]
    for number, files in sorted(homework.items()):
        lines += [f"### {number}", "", *[f"- `{p}` — {site}{p.replace(' ', '%20')}" for p in files], ""]
    if other:
        lines += ["## Other", "", *[f"- `{p}` — {site}{p.replace(' ', '%20')}" for p in other], ""]
    return "\n".join(lines).rstrip() + "\n"


# --- the plan and the push --------------------------------------------------------------------------

def _tracked(runner: Runner, clone: Path) -> set[str]:
    out = _git(runner, clone, "-c", "core.quotepath=off", "ls-files", "-z", what="reading the repository's files").stdout
    return {name for name in out.split("\0") if name}


def _plan(course: Course, repo: str, clone: Path | None, there: set[str], only: list[str] | None) -> Plan:
    items, refused = collect(course)
    if only:
        unknown = sorted(set(only) - {item.id for item in items})
        if unknown:
            raise PublishError(f"not in the list: {', '.join(unknown)}. The list has: "
                               f"{', '.join(item.id for item in items) or 'nothing'}.")
        items = [item for item in items if item.id in only]
    plan = Plan(repo, items=items, refused=refused, missing_repo=clone is None)
    after = set(there)
    for item in items:
        for path, data in item.files.items():
            if len(data) > MAX_FILE:
                raise PublishError(f"{path} is {len(data) / 2**20:.0f} MB: GitHub refuses files over 100 MB.")
            if len(data) > LARGE_FILE:
                plan.notes.append(f"{path} is {len(data) / 2**20:.0f} MB — GitHub warns above 50 MB")
        old = {path for path in item.files if path in there}
        if item.mirrors:
            item.removes = sorted(p for p in there if p.startswith(item.mirrors + "/") and p not in item.files)
        changed = item.removes or old != set(item.files) or not all(
            _same(data, (clone / path).read_bytes()) for path, data in item.files.items())
        item.state = "same" if not changed else ("changed" if old else "new")
        after = (after | set(item.files)) - set(item.removes)
    after = {path for path in after if not (path in there and _forwards(clone / path))}
    current = (clone / "README.md").read_text(encoding="utf-8") if clone and "README.md" in there else None
    for name, text in (("README.md", readme(course, repo, after, current)),
                       ("materials.md", materials(course, repo, after))):
        if name not in there or not _same(text.encode(), (clone / name).read_bytes()):
            plan.generated[name] = text.encode()
    ours = {path for item in items for path in item.files} | {p for item in items for p in item.removes}
    plan.only_there = sorted({"/".join(p.split("/")[:2]) for p in there - ours
                              if p.split("/")[0] in ("companion", "sessions", "homework")}) if not only else []
    digest = hashlib.sha256(repo.encode())
    for path, data in sorted([(p, d) for i in plan.pending for p, d in i.files.items()] + list(plan.generated.items())):
        digest.update(path.encode() + b"\0" + hashlib.sha256(data).digest())
    for path in sorted(p for i in plan.pending for p in i.removes):
        digest.update(b"-" + path.encode() + b"\0")
    plan.number = digest.hexdigest()[:10]
    return plan


def listing(course: Course, *, repo: str | None = None, only: list[str] | None = None, runner: Runner = run,
            clone_dir: Path | None = None) -> Plan:
    """What would be pushed, against what the repository holds now. Pushes nothing."""
    name = students_repo(course, repo)
    try:
        clone, _ = open_clone(course, Publication(name, "", ""), create=False, runner=runner, clone_dir=clone_dir)
    except NoRepository:
        return _plan(course, name, None, set(), only)
    return _plan(course, name, clone, _tracked(runner, clone), only)


def push(course: Course, number: str, *, repo: str | None = None, only: list[str] | None = None,
         create: bool = False, runner: Runner = run, clone_dir: Path | None = None) -> tuple[Plan, Publication]:
    """Push the plan the teacher approved, and only that one."""
    name = students_repo(course, repo)
    before = listing(course, repo=name, only=only, runner=runner, clone_dir=clone_dir)
    if before.number != number:
        raise PublishError(f"this is not the list that was approved ({number}): something has changed since, and it is "
                           f"now {before.number}. Show it again with `classkit students list`, and ask again.")
    publication = Publication(name, "", "")
    clone, branch = open_clone(course, publication, create=create, runner=runner, clone_dir=clone_dir)
    plan = _plan(course, name, clone, _tracked(runner, clone), only)
    writes = {path: data for item in plan.pending for path, data in item.files.items()} | plan.generated
    removes = [path for item in plan.pending for path in item.removes]
    if not writes and not removes:
        publication.steps.append(f"{name} already holds all of it: nothing to push")
    else:
        for path in removes:
            (clone / path).unlink(missing_ok=True)
        for path, data in writes.items():
            target = clone / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        paths = sorted([*writes, *removes])
        _git(runner, clone, "add", "-A", "--", *paths, what="staging the files")
        what = ", ".join(item.id for item in plan.pending) or "the list of materials"
        _git(runner, clone, "commit", "-q", "-m", f"Update the students' materials: {what}", what="committing")
        _git(runner, clone, "push", "origin", f"HEAD:{branch}", what=f"pushing to {name}")
        publication.committed, publication.files = True, paths
        publication.steps.append(f"pushed {len(writes)} file(s) to {name}, branch {branch}")
    turn_on_pages(publication, branch, runner)
    return plan, publication


def dump(plan: Plan) -> str:
    """The plan as text, for the command to show the teacher."""
    out = [f"Students' repository: https://github.com/{plan.repo}"]
    if plan.missing_repo:
        out.append("  It is not there, or this GitHub sign-in cannot see it: `push --create` creates it, public.")
    for state, head in (("new", "New"), ("changed", "Changed")):
        rows = [item for item in plan.items if item.state == state]
        if rows:
            out += ["", f"{head}:"]
        for item in rows:
            size = sum(map(len, item.files.values())) / 2**20
            out.append(f"  {item.id} — {item.title}, {len(item.files)} file(s), {size:.1f} MB")
            out += [f"      removes {path}" for path in item.removes]
    if plan.generated:
        out += ["", f"Brought up to date by itself: {', '.join(plan.generated)}"]
    same = [item.id for item in plan.items if item.state == "same"]
    if same:
        out += ["", f"Already there, unchanged: {', '.join(same)}"]
    if plan.only_there:
        out += ["", f"Only in the repository, left as it is: {', '.join(plan.only_there)}"]
    if plan.refused:
        out += ["", "Refused:", *[f"  {line}" for line in plan.refused]]
    if plan.notes:
        out += ["", "Notes:", *[f"  {line}" for line in plan.notes]]
    if plan.pending or plan.generated:
        out += ["", f"Plan {plan.number}. After the teacher's yes: classkit students push --plan {plan.number}"]
    else:
        out += ["", "Nothing new to push."]
    return "\n".join(out)


