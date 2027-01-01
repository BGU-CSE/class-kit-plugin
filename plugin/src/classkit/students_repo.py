"""The students' repository (D-058, D-060, spec §8.12): `classkit students list | push | preview`.

One public GitHub repository per course (`course.yaml` `companion.repo`) holds what students use, by unit:

    README.md              for students: what the course is, and its index; the part between the marks is generated
    companion/index.html   the same as a web page, in the companion's theme: the site's home page; generated
    companion/unit2/       unit 2's Home Session Companion, from exports/companion/U02/
    AGENTS.md              where an AI tool starts: the rules it must not miss, and where the rest are; generated
    CLAUDE.md              one line, @AGENTS.md
    AI-mentor/mentor.md    the AI Mentor's rules, from course/mentor/mentor.md
    AI-mentor/materials.md everything published, for the mentor to read; generated
    syllabus.pdf           from exports/students/
    unit2/README.md        the unit's index: its files, and its guiding questions with their IDs; generated
    unit2/home-sessions/, unit2/slides/, unit2/homework/HW01/, …      from exports/students/unit2/

* **`exports/students/` is the door.** A document goes out only because the teacher's go-ahead put it
  there, in the place it has in the repository; nothing is picked up from the rest of `exports/`, where
  answers and teacher guides are too. A file whose name says it is for the teacher is refused even there.
* **`list` changes nothing** outside `exports/site/`: it compares with the repository, says what is new
  or changed, and gives the plan a number. **`push` takes that number** and refuses when anything has
  changed since: what is pushed is what the teacher was shown.
* **The teacher's own files are not touched.** `AI-mentor/.class-kit.json` records what the plugin wrote. A file it did
  not write, or one edited on GitHub since, is a conflict: left as it is, and named, until the teacher says
  `--replace`. In an index, only the part between the two marks is written.
* **`preview`** writes the same files into a folder on this computer, with no GitHub.
"""

from __future__ import annotations

import hashlib
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from .companion_export import source_state
from .companion_publish import (LARGE_FILE, MAX_FILE, OLD_RECORD, RECORD, NoRepository, Publication, PublishError, _git,
                                companion_folder, companion_folder_before, derived_site, digest, export_files, foreign, open_clone,
                                read_record, record_text, students_repo, turn_on_pages, write_record)
from .companion_server import Runner, run
from .model import Course
from .students_home import MARK, UnitLinks, home_page

MENTOR = Path("mentor") / "mentor.md"          # in course/
OLD_MENTOR = Path("mentor") / "AGENTS.md"      # its name before D-060
ENTRY = Path(__file__).resolve().parents[2] / "templates" / "mentor" / "entry.md"
ABOUT = Path("students") / "about.md"          # in course/: the course in the teacher's words, for students
UNITS_HERE = "<!-- units -->"                  # in it: where the units' table goes
DEFAULT_LINE = "The course's materials for students."
OUTBOX = Path("exports") / "students"          # beside course/
PREVIEW = Path("exports") / "students-preview"
START, END = "<!-- class-kit:start -->", "<!-- class-kit:end -->"
BY_CLASS_KIT = "Class Kit writes this file at each update."
COMPANION_DIR = re.compile(r"^U(\d+)$")
#: A unit's page; the second form is its place before D-064.
COMPANION_PAGE = re.compile(r"^(?:companion/unit([1-9]\d*)|unit([1-9]\d*)/companion)/index\.html$")
UNIT_DIR = re.compile(r"^unit([1-9]\d*)$")
HOMEWORK_DIR = re.compile(r"^HW\d+$")
#: A word in a file's name that says it is not for students.
TEACHERS = {"answer", "answers", "solution", "solutions", "rubric", "rubrics", "teacher", "teachers",
            "instructor", "instructors", "key", "quiz", "quizzes", "exam", "exams", "plan"}
RULES = "AI-mentor/mentor.md"                  # the mentor's rules, in the students' repository
MATERIALS = "AI-mentor/materials.md"           # everything published, for the mentor
#: What an earlier version put there for the mentor: removed, where it is still the plugin's own (D-062, D-064).
MENTOR_BEFORE = ["agents/mentor.md", ".gemini/settings.json", "AGENTS.md", "CLAUDE.md"]
HOME = "companion/index.html"                  # the site's home page
OLD_HOME = "index.html"                        # its place before D-064
#: What a unit's folder can hold, in the order a student reads it: kind → its heading, its column.
KINDS = {"companion": "Home Session Companion", "sessions": "Home sessions", "slides": "Slides",
         "class": "Bring to class", "homework": "Homework", "other": "Other files"}
#: A page's own parts — pictures, styles — are not listed: only what a student opens.
DOCUMENTS = {".pdf", ".html", ".htm", ".md", ".pptx", ".docx", ".xlsx", ".csv", ".txt", ".ipynb", ".py", ".java",
             ".c", ".cpp", ".zip"}


@dataclass
class Item:
    """What is approved and pushed as one: the mentor, a unit's companion, a document, a homework."""

    id: str
    title: str
    files: dict[str, bytes]
    mirrors: str = ""                       # the folder of the repository it fills, if any
    before: list[str] = field(default_factory=list)         # its files (folders end in /) of an earlier version, to remove
    state: str = ""                         # new | changed | same | conflict
    removes: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)      # the repository's files it would replace, not the plugin's


@dataclass
class Plan:
    repo: str
    number: str = ""
    items: list[Item] = field(default_factory=list)
    generated: dict[str, bytes] = field(default_factory=dict)   # the indexes: what will change
    old_layout: list[str] = field(default_factory=list)
    refused: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    moved: list[str] = field(default_factory=list)      # the plugin's own, at their place of an earlier version: removed
    missing_repo: bool = False

    @property
    def pending(self) -> list[Item]:
        return [item for item in self.items if item.state in ("new", "changed")]


def _same(a: bytes, b: bytes) -> bool:
    return digest(a) == digest(b)


def _forwards(page: Path) -> bool:
    """A page kept at an old address only to send students to the new one: not a material."""
    return page.name == "index.html" and page.stat().st_size < 4096 and b'http-equiv="refresh"' in page.read_bytes()


def for_the_teacher(path: Path) -> bool:
    return any(word in TEACHERS for part in path.parts for word in re.split(r"[^a-z]+", part.lower()))


def mentor_name(rules: str) -> str:
    heading = re.search(r"^# (.+)$", rules, re.M)
    return heading.group(1).strip() if heading else "AI Mentor"


def entry(course: Course, rules: str) -> bytes:
    """The repository's AGENTS.md: made from the plugin's template, so that it always fits the mentor's rules."""
    text = ENTRY.read_text(encoding="utf-8")
    for key, value in (("mentor_name", mentor_name(rules)),
                       ("course_title", str(course.config.get("title") or "the course").strip())):
        text = text.replace("{{" + key + "}}", value)
    return text.encode()


def collect(course: Course) -> tuple[list[Item], list[str], list[str]]:
    """What the course has for students; what is refused, each with why; and what to know before pushing."""
    items: list[Item] = []
    refused: list[str] = []
    notes: list[str] = []
    repo_root = course.root.parent

    mentor = course.root / MENTOR
    if mentor.is_file():
        data = mentor.read_bytes()
        if b"{{" in data:
            refused.append(f"course/{MENTOR.as_posix()}: a {{{{placeholder}}}} is still in it")
        else:
            items.append(Item("mentor", "the AI Mentor", {
                RULES: data, "AI-mentor/AGENTS.md": entry(course, data.decode("utf-8")),
                "AI-mentor/CLAUDE.md": b"@AGENTS.md\n"}, before=MENTOR_BEFORE))
    elif (course.root / OLD_MENTOR).is_file():
        refused.append(f"course/{OLD_MENTOR.as_posix()}: the mentor of an earlier version — /class-kit:build-mentor "
                       f"builds the new one, course/{MENTOR.as_posix()}")

    described = course.root / ABOUT
    if not described.is_file():
        notes.append(f"course/{ABOUT.as_posix()} is not there: the README and the home page say only what course.yaml "
                     "knows of the course")
    elif "{{" in described.read_text(encoding="utf-8"):
        refused.append(f"course/{ABOUT.as_posix()}: a {{{{placeholder}}}} is still in it; what course.yaml knows is used")

    companions = repo_root / "exports" / "companion"
    for folder in sorted(companions.iterdir()) if companions.is_dir() else []:
        match = COMPANION_DIR.match(folder.name)
        if folder.is_dir() and match and (folder / "index.html").is_file():
            number = int(match.group(1))
            where = companion_folder(number)
            items.append(Item(where, f"unit {number}'s Home Session Companion", {
                f"{where}/{f.relative_to(folder).as_posix()}": f.read_bytes() for f in export_files(folder)},
                mirrors=where, before=[companion_folder_before(number) + "/"]))
            state = source_state(course, number, folder / "index.html")
            if state:
                notes.append(f"{where}: {state}")

    outbox = repo_root / OUTBOX
    homework: dict[str, dict[str, bytes]] = {}
    for file in sorted(p for p in outbox.rglob("*") if p.is_file()) if outbox.is_dir() else []:
        path = file.relative_to(outbox)
        parts, name = path.parts, path.as_posix()
        if any(part.startswith(".") for part in parts):
            continue
        in_unit = len(parts) >= 2 and UNIT_DIR.match(parts[0])
        if for_the_teacher(path):
            refused.append(f"{(OUTBOX / path).as_posix()}: its name says it is not for students")
        elif in_unit and (parts[1] == "companion" or name == f"{parts[0]}/README.md"):
            refused.append(f"{(OUTBOX / path).as_posix()}: the plugin writes that one itself")
        elif in_unit and len(parts) >= 4 and parts[1] == "homework" and HOMEWORK_DIR.match(parts[2]):
            homework.setdefault("/".join(parts[:3]), {})[name] = file.read_bytes()
        elif in_unit or (len(parts) == 1 and file.stem.lower() == "syllabus"):
            title = "the syllabus" if len(parts) == 1 else f"unit {parts[0][4:]}: {_label(name)}"
            items.append(Item(name, title, {name: file.read_bytes()}))
        else:
            refused.append(f"{(OUTBOX / path).as_posix()}: put it in its unit's folder — unit2/home-sessions/, "
                           "unit2/slides/, unit2/homework/HW01/ — or, the syllabus, at the top")
    for where, files in homework.items():
        items.append(Item(where, f"homework {where.rsplit('/', 1)[1]}", files))
    return items, refused, notes


# --- what is generated ------------------------------------------------------------------------------

def _kind(rest: str) -> str:
    """What a file of a unit's folder is, by its folder or its name — a teacher's own file too."""
    first = rest.lower().split("/")[0]
    if first == "companion":
        return "companion"
    if first in ("home-sessions", "sessions") or first.startswith("home-session") or "study-guide" in first:
        return "sessions"
    if first.startswith("slides"):
        return "slides"
    if first == "bring-to-class":
        return "class"
    if first == "homework" or re.match(r"hw\d+", first):
        return "homework"
    return "other"


def _natural(path: str) -> list:
    return [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"(\d+)", path)]


def published(paths: set[str]) -> tuple[dict[int, dict[str, list[str]]], str]:
    """From the repository's files: per unit, its documents by kind; and the syllabus, or ""."""
    units: dict[int, dict[str, list[str]]] = {}
    syllabus = ""
    for path in sorted(paths, key=_natural):
        folder, _, rest = path.partition("/")
        paged = COMPANION_PAGE.match(path)
        if paged:
            units.setdefault(int(paged.group(1) or paged.group(2)), {})["companion"] = [path]
            continue
        match = UNIT_DIR.match(folder)
        if not rest and Path(folder).stem.lower() == "syllabus":
            syllabus = syllabus or path
        if not match or not rest or rest == "README.md" or Path(rest).suffix.lower() not in DOCUMENTS:
            continue
        kind = _kind(rest)
        if kind == "companion":
            continue
        units.setdefault(int(match.group(1)), {}).setdefault(kind, []).append(path)
    return dict(sorted(units.items())), syllabus


def _titles(course: Course) -> dict[int, str]:
    titles = {int(u.id[1:]): str(u.doc.data.get("title") or "") for u in course.units if re.match(r"^U\d+$", u.id)}
    for one in (course.syllabus.data.get("unit_map") or []) if course.syllabus else []:
        if isinstance(one, dict):
            match = re.match(r"^U(\d+)", str(one.get("id") or ""))
            number = one.get("number") or (match and match.group(1)) or 0
            titles[int(number)] = str(one.get("title") or "") or titles.get(int(number), "")
    return titles


def _label(path: str) -> str:
    """A file as a student reads it: `home-session-1.pdf` → "Home session 1"."""
    if COMPANION_PAGE.match(path):
        return "Home Session Companion"
    words = re.sub(r"[-_]+", " ", Path(path).stem).strip()
    if _kind(path.partition("/")[2]) == "homework":
        return Path(path).name
    return words[:1].upper() + words[1:]


def _address(path: str, site: str, start: str = "") -> str:
    """Where a link to the file goes: a web page to the site, where it opens as one; the rest, beside."""
    if Path(path).suffix.lower() in (".html", ".htm"):
        return f"{site}{path.removesuffix('index.html')}".replace(" ", "%20")
    return path.removeprefix(start).replace(" ", "%20")


def _link(path: str, site: str, start: str = "") -> str:
    return f"[{_label(path).replace('|', '/')}]({_address(path, site, start)})"


def mentor_guide(course: Course, repo: str) -> list[str]:
    """How a student starts the mentor, and keeps it for the semester."""
    mentor = course.root / MENTOR
    heading = re.search(r"^# (.+)$", mentor.read_text(encoding="utf-8"), re.M) if mentor.is_file() else None
    name = heading.group(1).strip() if heading else "AI Mentor"
    return f"""## Start here: your AI Mentor for the whole semester

The **{name}** helps you find the answer yourself: it gives hints first, and it does not solve written homework. \
It can be wrong, so check what it tells you.

### The first time

You need one of these tools: Claude Code, Codex or Antigravity. If the tool downloads the files, it also needs \
[Git](https://git-scm.com/downloads) on your computer.

1. Open the tool and paste this:

   ```text
   Use https://github.com/{repo} , read {RULES} in it, and follow it as my mentor for this course.
   ```

2. The tool may ask for permission to open or download the files. Check that the address is the one above, and allow it.
3. If it made a folder, `{repo.split("/")[1]}`, open that folder as your project in the tool from now on.

### In every new chat

**Paste the same prompt first.** Without it, the tool is an ordinary AI, not the course's mentor. Then ask your \
question, or paste a prompt from the home study page.

### Every week

- **Keep one folder for the whole semester**, and open every chat from it. Then all your chats for the course stay together.
- **Get the newest files first,** if you have a copy on your computer. Write: *"Pull the latest version of the course repository."*
- **Start a new chat for each unit**, or for each study session, with the prompt above. Very long chats get slower, and the mentor can lose \
earlier details.
- **Say where you are.** A new chat may not know what you said in an old one: name the unit, the session, and what you \
did not understand.
- **Keep your own notes in another folder**, so that they do not get in the way when you update this one.

You can say at any time: **easier**, **harder**, **quiz me**, **interview me**, **just tell me**.

**In a chat in the browser** (ChatGPT, Gemini, Claude), make a project for the course there, add [the mentor's rules]({RULES}) and \
the unit's files to it, and ask it to follow the rules in {RULES}.
""".split("\n")


def about(course: Course) -> tuple[str, str]:
    """What the README and the home page say of the course: before its units, and after them. The teacher's
    `course/students/about.md`; while it is missing or unfilled, what course.yaml knows."""
    path = course.root / ABOUT
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n") if path.is_file() else ""
    if text.strip() and "{{" not in text:
        before, _, after = text.partition(UNITS_HERE)
        return before.strip(), after.strip()
    config = course.config
    people = [str(p) for p in config.get("instructors") or [] if p]
    books = [str(b["citation"]) for b in config.get("textbooks") or [] if isinstance(b, dict) and b.get("citation")]
    facts = " · ".join(str(config[k]).strip() for k in ("code", "institution") if config.get(k))
    before = [facts, f"Lecturer{'s' if len(people) > 1 else ''}: {', '.join(people)}" if people else "",
              "This is the open material of the course. New material is added during the semester."]
    return "\n\n".join(x for x in before if x), "## Textbook\n\n" + "\n\n".join(books) if books else ""


def home(course: Course, repo: str, paths: set[str]) -> str:
    units, syllabus = published(paths)
    titles, (before, after) = _titles(course), about(course)
    site = derived_site(repo)
    summaries = {int(u["number"]): str(u.get("summary") or "") for u in
                 ((course.syllabus.data.get("unit_map") or []) if course.syllabus else [])
                 if isinstance(u, dict) and str(u.get("number") or "").isdigit()}
    up = lambda address: address if address.startswith("https://") else "../" + address  # noqa: E731
    rule = (course.root / MENTOR).read_text(encoding="utf-8") if (course.root / MENTOR).is_file() else ""
    return home_page(
        title=str(course.config.get("title") or "The course").strip(), language=str(course.config.get("language") or "en"),
        theme=str(course.companion_settings.get("theme") or ""), intro=before, after=after,
        syllabus="../" + _address(syllabus, "") if syllabus else "", repository=f"https://github.com/{repo}",
        mentor=f"Start the {mentor_name(rule)}" if rule and RULES in paths else "",
        units=[UnitLinks(number, titles.get(number, ""), summaries.get(number, ""),
                         _address(have["companion"][0], site) if have.get("companion") else "",
                         [(_label(p), up(_address(p, site))) for kind in KINDS if kind != "companion" for p in have.get(kind, [])])
               for number, have in units.items()])


def _questions(course: Course, number: int) -> list[str]:
    """The unit's guiding questions with their IDs — what `Home session U02-S04-G2` is looked up in."""
    unit = next((u for u in course.units if u.id == f"U{number:02d}"), None)
    lines: list[str] = []
    for session in unit.sessions if unit else []:
        goals = [g for g in session.data.get("goals") or [] if isinstance(g, dict) and g.get("prompt")]
        if goals:
            count = session.data.get("number") or ""
            lines += [f"### Home session {count}: {session.data.get('title') or session.id}", ""]
            lines += [f"- `{g.get('id')}` {' '.join(str(g['prompt']).split())}" for g in goals] + [""]
    return lines


def unit_block(course: Course, repo: str, number: int, have: dict[str, list[str]]) -> str:
    site, start = derived_site(repo), f"unit{number}/"
    lines = [START, "<!-- Written by Class Kit at each update: edit outside these two marks. -->", ""]
    for kind, heading in KINDS.items():
        if have.get(kind):
            lines += [f"## {heading}", "", *[f"- {_link(p, site, start)}" for p in have[kind]], ""]
    if have.get("companion") or have.get("sessions"):
        questions = _questions(course, number)
        if questions:
            lines += ["## Guiding questions", "", "What you should be able to answer after the home sessions.", "",
                      *questions]
    return "\n".join([*lines, END])


def readme_block(course: Course, repo: str, paths: set[str], guide: bool = True, table: bool = True) -> str:
    units, syllabus = published(paths)
    site, titles = derived_site(repo), _titles(course)
    lines = [START, "<!-- Written by Class Kit at each update: edit outside these two marks. -->", ""]
    before, after = about(course) if table else ("", "")
    if before:
        lines += [before, ""]
    if HOME in paths:
        lines += [f"**The course's website:** {_address(HOME, site)}", ""]
    if table and syllabus:
        lines += ["## Syllabus", "", f"- [Syllabus]({_address(syllabus, site)})", ""]
    if table and units:
        kinds = [k for k in KINDS if any(k in have for have in units.values())]
        lines += ["## Units", "", f"| Unit | {' | '.join(KINDS[k] for k in kinds)} |", "|---" * (len(kinds) + 1) + "|"]
        for number, have in units.items():
            name = f"{number}. {titles[number]}" if titles.get(number) else f"Unit {number}"
            cells = ["<br>".join(_link(p, site) if k != "companion" else f"[Open]({_address(p, site)})"
                                 for p in have.get(k, [])) or "—" for k in kinds]
            lines.append(f"| [{name.replace('|', '/')}](unit{number}/README.md) | {' | '.join(cells)} |")
        lines.append("")
    if not table and units:
        lines += ["Everything that is published, with the guiding questions of each unit: "
                  f"[materials.md]({MATERIALS}).", ""]
    if guide and RULES in paths:
        lines += mentor_guide(course, repo)
    if after:
        lines += [after, ""]
    return "\n".join([*lines, END])


def _outside(current: str) -> str:
    """What the teacher wrote: the file without the part between the marks."""
    if START in current and END in current[current.index(START):]:
        head, rest = current.split(START, 1)
        return head + rest.split(END, 1)[1]
    return current


def _merge(current: str | None, title: str, block: str) -> str:
    """The index with its generated part brought up to date; everything else in it stays."""
    if current is None:
        return f"{title}\n\n{block}\n"
    current = current.replace("\r\n", "\n")
    if START in current and END in current[current.index(START):]:
        head, rest = current.split(START, 1)
        return head + block + rest.split(END, 1)[1]
    return f"{current.rstrip()}\n\n{block}\n"


def readme(course: Course, repo: str, paths: set[str], current: str | None) -> str:
    # What the teacher's own part already does — explain the mentor, list the units — is not done twice.
    code = str(course.config.get("code") or "").strip()
    title = str(course.config.get("title") or "The course").strip()
    if current:         # the heading and the line an earlier version wrote: `about` says both now
        current = current.replace("\r\n", "\n").replace(f"\n{DEFAULT_LINE}\n", "\n")
        if current.startswith(f"# {title} ({code})\n") and code in about(course)[0]:
            current = f"# {title}\n" + current.split("\n", 1)[1]
    own = _outside(current or "")
    block = readme_block(course, repo, paths,
                         guide=not re.search(r"AGENTS\.md|(?:agents|AI-mentor)/mentor\.md", own),
                         table=not re.search(r"\bunit\d+/", own))
    return _merge(current, f"# {title}", block)


def unit_readme(course: Course, repo: str, number: int, have: dict[str, list[str]], current: str | None) -> str:
    title = _titles(course).get(number)
    return _merge(current, f"# Unit {number}{f': {title}' if title else ''}", unit_block(course, repo, number, have))


def materials(course: Course, repo: str, paths: set[str]) -> str:
    """`materials.md`: what is published, for the mentor to read."""
    units, syllabus = published(paths)
    site, titles = derived_site(repo), _titles(course)
    where = lambda p: f"`{p}` — {site}{p.removesuffix('index.html').replace(' ', '%20')}"  # noqa: E731
    lines = ["# Course materials", "",
             "Everything published for students; each path starts at the repository's main folder. The AI Mentor reads this list to find the files: what is not "
             f"here is not published. {BY_CLASS_KIT}", "",
             f"Repository: https://github.com/{repo}", "",
             *([f"Website: {_address(HOME, site)}", ""] if HOME in paths else []),
             f"Syllabus: {where(syllabus) if syllabus else 'not published yet'}", ""]
    if not units:
        lines += ["No unit is published yet.", ""]
    for number, have in units.items():
        lines += [f"## Unit {number}{f': {titles[number]}' if titles.get(number) else ''}", "",
                  f"- Start here, the unit's files and guiding questions: `unit{number}/README.md`"]
        lines += [f"- {KINDS[kind]}: {where(p)}" for kind in KINDS for p in have.get(kind, [])] + [""]
    return "\n".join(lines).rstrip() + "\n"


# --- the plan and the push --------------------------------------------------------------------------

def _tracked(runner: Runner, clone: Path) -> set[str]:
    out = _git(runner, clone, "-c", "core.quotepath=off", "ls-files", "-z", what="reading the repository's files").stdout
    return {name for name in out.split("\0") if name}


def _plan(course: Course, repo: str, clone: Path | None, there: set[str], only: list[str] | None,
          replace: list[str] | None = None) -> Plan:
    items, refused, notes = collect(course)
    asked = set(only or []) | set(replace or [])
    unknown = sorted(asked - {item.id for item in items} - {HOME})
    if unknown:
        raise PublishError(f"not in the list: {', '.join(unknown)}. The list has: "
                           f"{', '.join(item.id for item in items) or 'nothing'}.")
    if only:
        items = [item for item in items if item.id in only]
        notes = [note for note in notes if note.split(":")[0] in only]
    plan = Plan(repo, items=items, refused=refused, notes=notes, missing_repo=clone is None)
    record = read_record(clone)
    after = set(there)
    for item in items:
        for path, data in item.files.items():
            if len(data) > MAX_FILE:
                raise PublishError(f"{path} is {len(data) / 2**20:.0f} MB: GitHub refuses files over 100 MB.")
            if len(data) > LARGE_FILE:
                plan.notes.append(f"{path} is {len(data) / 2**20:.0f} MB — GitHub warns above 50 MB")
        old = {path for path in item.files if path in there}
        if old and item.id not in (replace or []):
            item.conflicts = sorted(path for path in old if foreign(clone, record, path, item.files[path]))
        if item.conflicts:
            item.state = "conflict"
            continue
        if item.mirrors or item.before:
            item.removes = sorted(p for p in record if p in there
                                  and (p.startswith(tuple(b for b in item.before if b.endswith("/"))) or p in item.before
                                       or item.mirrors and p.startswith(item.mirrors + "/"))
                                  and p not in item.files and not foreign(clone, record, p, None))
        changed = item.removes or old != set(item.files) or not all(
            _same(data, (clone / path).read_bytes()) for path, data in item.files.items())
        item.state = "same" if not changed else ("changed" if old else "new")
        after = (after | set(item.files)) - set(item.removes)
    after = {path for path in after if not (path in there and _forwards(clone / path))}

    def now(name: str) -> str | None:
        return (clone / name).read_text(encoding="utf-8") if clone and name in there else None

    homes = now(HOME)
    if homes is not None and MARK not in homes and HOME not in (replace or []):
        plan.notes.append(f"{HOME} is there and is not the plugin's: it is left as it is; to have the site's home page "
                          f"in the companion's theme, on the teacher's word: --replace {HOME}")
        indexes = {}
    else:
        after.add(HOME)
        indexes = {HOME: home(course, repo, after)}
    indexes |= {"README.md": readme(course, repo, after, now("README.md")), MATERIALS: materials(course, repo, after)}
    for number, have in published(after)[0].items():
        name = f"unit{number}/README.md"
        indexes[name] = unit_readme(course, repo, number, have, now(name))
    for name, text in indexes.items():
        current = now(name)
        if name == MATERIALS and current is not None and BY_CLASS_KIT not in current:
            plan.notes.append(f"{MATERIALS} is there and is not the plugin's: it is left as it is, and the mentor "
                              "reads it instead of the plugin's list")
        elif current is None or not _same(text.encode(), current.encode()):
            plan.generated[name] = text.encode()
            if name not in (MATERIALS, HOME) and current is not None and START not in current:
                plan.notes.append(f"{name} is the teacher's: a marked part is added at its end, and the rest stays")
    before = now("materials.md")
    first = now(OLD_HOME)
    plan.moved = ([OLD_HOME] if first and MARK in first else []) + (["materials.md"] if before and BY_CLASS_KIT in before else []) + [OLD_RECORD] * (OLD_RECORD in there)
    if not published(after)[1]:
        plan.notes.append("no syllabus is published: the mentor cannot look up the course's goals and rules — put "
                          "syllabus.pdf in exports/students/")
    plan.old_layout = sorted({"/".join(p.split("/")[:2]) for p in there
                              if re.match(r"(companion/U\d+|sessions|homework)/", p)}) if not only else []
    number = hashlib.sha256(repo.encode())
    for path, data in sorted([(p, d) for i in plan.pending for p, d in i.files.items()] + list(plan.generated.items())):
        number.update(path.encode() + b"\0" + hashlib.sha256(data).digest())
    for path in sorted([p for i in plan.pending for p in i.removes] + plan.moved):
        number.update(b"-" + path.encode() + b"\0")
    plan.number = number.hexdigest()[:10]
    return plan


def listing(course: Course, *, repo: str | None = None, only: list[str] | None = None,
            replace: list[str] | None = None, runner: Runner = run, clone_dir: Path | None = None) -> Plan:
    """What would be pushed, against what the repository holds now. Pushes nothing."""
    name = students_repo(course, repo)
    try:
        clone, _ = open_clone(course, Publication(name, "", ""), create=False, runner=runner, clone_dir=clone_dir)
    except NoRepository:
        return _plan(course, name, None, set(), only, replace)
    return _plan(course, name, clone, _tracked(runner, clone), only, replace)


def push(course: Course, number: str, *, repo: str | None = None, only: list[str] | None = None,
         replace: list[str] | None = None, create: bool = False, runner: Runner = run,
         clone_dir: Path | None = None) -> tuple[Plan, Publication]:
    """Push the plan the teacher approved, and only that one."""
    name = students_repo(course, repo)
    before = listing(course, repo=name, only=only, replace=replace, runner=runner, clone_dir=clone_dir)
    if before.number != number:
        raise PublishError(f"this is not the list that was approved ({number}): something has changed since, and it is "
                           f"now {before.number}. Show it again with `classkit students list`, and ask again.")
    publication = Publication(name, "", "")
    clone, branch = open_clone(course, publication, create=create, runner=runner, clone_dir=clone_dir)
    plan = _plan(course, name, clone, _tracked(runner, clone), only, replace)
    writes = {path: data for item in plan.pending for path, data in item.files.items()} | plan.generated
    removes = [path for item in plan.pending for path in item.removes] + plan.moved
    if not writes and not removes:
        publication.steps.append(f"{name} already holds all of it: nothing to push")
    else:
        record = read_record(clone)
        for path in removes:
            (clone / path).unlink(missing_ok=True)
            record.pop(path, None)
        for path, data in writes.items():
            target = clone / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        # An index is shared with the teacher, by its marks: it is not recorded as the plugin's own.
        record |= {path: digest(data) for item in plan.items if item.state != "conflict"
                   for path, data in item.files.items()}
        write_record(clone, record)
        paths = sorted([*writes, *removes])
        _git(runner, clone, "add", "-A", "--", *paths, RECORD, what="staging the files")
        what = ", ".join(item.id for item in plan.pending) or "the indexes"
        _git(runner, clone, "commit", "-q", "-m", f"Update the students' materials: {what}", what="committing")
        _git(runner, clone, "push", "origin", f"HEAD:{branch}", what=f"pushing to {name}")
        publication.committed, publication.files = True, paths
        publication.steps.append(f"pushed {len(writes)} file(s) to {name}, branch {branch}")
    turn_on_pages(publication, branch, runner)
    return plan, publication


def preview(course: Course, out: Path, *, repo: str | None = None) -> Plan:
    """The repository as a first push would make it, in a folder on this computer: no GitHub, nothing public."""
    if out.exists() and any(out.iterdir()):
        if not any((out / name).is_file() for name in (RECORD, OLD_RECORD)):
            raise PublishError(f"{out} is there and is not a preview: name another folder with --out.")
        shutil.rmtree(out)
    plan = _plan(course, students_repo(course, repo), None, set(), None)
    files = {path: data for item in plan.items for path, data in item.files.items()}
    for path, data in {**files, **plan.generated, RECORD: record_text({p: digest(d) for p, d in files.items()})}.items():
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return plan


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
    conflicts = [item for item in plan.items if item.state == "conflict"]
    if conflicts:
        out += ["", "Conflict — the repository has a file the plugin did not write, or one edited there since. Left as "
                    "it is; to replace it, on the teacher's word, add --replace ID:"]
        out += [f"  {item.id}: {', '.join(item.conflicts)}" for item in conflicts]
    if plan.generated:
        out += ["", f"Brought up to date by itself: {', '.join(plan.generated)}"]
    if plan.moved:
        out += ["", f"Moved from the top into AI-mentor/ or companion/: {', '.join(plan.moved)}"]
    same = [item.id for item in plan.items if item.state == "same"]
    if same:
        out += ["", f"Already there, unchanged: {', '.join(same)}"]
    if plan.old_layout:
        out += ["", f"From the layout before units, left as it is: {', '.join(plan.old_layout)}. The units' folders "
                    "replace it: the teacher deletes it, or starts a new repository."]
    if plan.refused:
        out += ["", "Refused:", *[f"  {line}" for line in plan.refused]]
    if plan.notes:
        out += ["", "Notes:", *[f"  {line}" for line in plan.notes]]
    if plan.pending or plan.generated or plan.moved:
        out += ["", f"Plan {plan.number}. After the teacher's yes: classkit students push --plan {plan.number}"]
    else:
        out += ["", "Nothing new to push."]
    return "\n".join(out)
