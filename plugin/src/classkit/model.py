"""Locating and loading a course tree.

Layout, as created by `classkit scaffold course`:

    course/
      course.yaml
      LOG.md                the course log (D-036) — not loaded here; see log.py
      syllabus/syllabus.md
      units/
        01-slug/
          unit.md
          sessions/01.md 02.md ...
          in-class.md
          companion.md        its Home Session Companion, optional (D-057)
      companion/media/        the companion's video files, kept out of git (D-057)
      assessments/
        items/ quizzes/ homework/ exams/
        homework/HW01.md ...           a homework: its plan, its items, its approval
        item-classes.yaml              the homework's item classes      } created by
        homework-defaults.yaml         the teacher's homework defaults  } `scaffold homework`
        homework-document.yaml         how the homework documents look  } (all optional)
      materials/
      policies/
"""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .frontmatter import load, load_yaml


@dataclass
class Doc:
    """One parsed Markdown document: its front matter plus its prose body."""

    path: Path
    data: dict
    body: str = ""

    @property
    def id(self) -> str:
        return str(self.data.get("id", f"<no id: {self.path.name}>"))

    @property
    def accepted(self) -> list[dict]:
        """The teacher's accepted exceptions for this file (D-037): ``[{rule, reason}]``.

        Malformed entries are dropped here and reported by the schema layer instead.
        """
        entries = self.data.get("accepted") or []
        if not isinstance(entries, list):
            return []
        return [e for e in entries if isinstance(e, dict) and isinstance(e.get("rule"), str)]


@dataclass
class Unit:
    doc: Doc
    directory: Path
    sessions: list[Doc] = field(default_factory=list)
    in_class: Doc | None = None
    #: `companion.md` — the unit's Home Session Companion (D-057); None until one is built
    companion: Doc | None = None

    @property
    def id(self) -> str:
        return self.doc.id

    @property
    def objectives(self) -> list[dict]:
        return self.doc.data.get("objectives") or []

    def goals(self) -> list[dict]:
        """Every goal from every study session in this unit, in order."""
        return [g for s in self.sessions for g in (s.data.get("goals") or [])]


@dataclass
class Course:
    root: Path
    config: dict
    methodology: dict
    time_constants: dict
    #: The methodology file in use: the course's own (`course/methodologies/`) or the framework's.
    methodology_file: Path | None = None
    #: `syllabus/syllabus.md` — the course-level top layer (D-021). `None` when the file
    #: does not exist: the syllabus is scaffolded, but a course tree can be edited by hand
    #: and the loader reports what is there rather than assuming.
    syllabus: Doc | None = None
    units: list[Unit] = field(default_factory=list)
    items: list[Doc] = field(default_factory=list)
    #: `assessments/homework/HW*.md`, by id (homework module). Homework is optional (HW-D13).
    homework: list[Doc] = field(default_factory=list)
    #: the homework's configuration files, by name (`item-classes.yaml`, …): each one's parsed
    #: content — or, when it cannot be read, the reason, which `validate` reports. Absent: no file.
    homework_config: dict[str, dict | str] = field(default_factory=dict)
    #: `assessments/answers/*.md` on this machine — gitignored, so they may be absent (HW-D35)
    answers: list[Doc] = field(default_factory=list)

    @property
    def max_unmapped_minutes(self) -> int | float:
        """The cap on a class hour's minutes spent on activities that build on no guiding question
        (D-028, D-031e): the course's `in_class.max_unmapped_minutes` over the methodology's, over 10."""
        for block in (self.config.get("in_class"), self.methodology.get("in_class")):
            value = block.get("max_unmapped_minutes") if isinstance(block, dict) else None
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return value
        return 10

    @property
    def quiz_settings(self) -> dict:
        """The entry quiz's settings (D-056): the methodology's `in_class.quiz`, with the course's
        own `in_class.quiz` laid over it key by key (`export` too). Empty when neither has one —
        then the quiz rules do not run."""
        settings: dict = {}
        for block in (self.methodology.get("in_class"), self.config.get("in_class")):
            quiz = block.get("quiz") if isinstance(block, dict) else None
            if not isinstance(quiz, dict):
                continue
            for key, value in quiz.items():
                if key == "export" and isinstance(value, dict):
                    settings["export"] = {**(settings.get("export") or {}), **value}
                else:
                    settings[key] = value
        return settings

    @property
    def companion_settings(self) -> dict:
        """The Home Session Companion's addresses (D-057): `course.yaml` `companion`, each key a
        string — empty when not given. `repo` is the students' repository, as owner/name."""
        block = self.config.get("companion")
        block = block if isinstance(block, dict) else {}
        return {key: str(block.get(key) or "").strip()
                for key in ("site_url", "agent_repo_url", "api_url", "repo", "theme")}

    @property
    def companion_server(self) -> dict:
        """The server `classkit server deploy` put up for the companion (D-057): `course.yaml`
        `companion.server` — provider, name, database_id, account_id, allowed_origins — or {}."""
        block = self.config.get("companion")
        server = block.get("server") if isinstance(block, dict) else None
        return dict(server) if isinstance(server, dict) else {}

    def has_homework(self) -> bool:
        """Whether the course has any homework — a homework file, a homework item or an answers
        file. Until then nothing about homework is required of it (HW-D13)."""
        return bool(self.homework or self.answers or any(answers_private(i.data) for i in self.items))

    def answers_of(self, item: Doc) -> dict | None:
        """An item with its answers: for a homework item, its file's fields with its answers file's
        laid over them (`correct` and `rationales` folded back into its choices) — or None when
        that answers file is not on this machine. Any other item: its own fields."""
        if not answers_private(item.data):
            return item.data
        found = next((a for a in self.answers if a.path.stem == item.id), None)
        if found is None:
            return None
        merged = dict(item.data)
        merged.update({k: v for k, v in found.data.items() if k in ANSWER_FIELDS})
        correct = found.data.get("correct") if isinstance(found.data.get("correct"), list) else []
        rationales = found.data.get("rationales") if isinstance(found.data.get("rationales"), dict) else {}
        if isinstance(item.data.get("choices"), list):
            merged["choices"] = [
                {**c, "correct": c.get("label") in correct,
                 **({"rationale": rationales[c["label"]]} if c.get("label") in rationales else {})}
                if isinstance(c, dict) else c for c in item.data["choices"]]
        return merged

    def config_file(self, name: str) -> dict | None:
        """A homework configuration file's content, or None when it is absent or unreadable."""
        value = self.homework_config.get(name)
        return value if isinstance(value, dict) else None

    @property
    def item_classes(self) -> dict:
        """The item classes (`item-classes.yaml`), by name — {} when there is none."""
        return {k: v for k, v in (self.config_file(ITEM_CLASSES) or {}).items() if isinstance(v, dict)}

    def documents(self) -> list[Doc]:
        """Every front-matter document in the course — the files that may carry `accepted:`."""
        docs: list[Doc] = [self.syllabus] if self.syllabus is not None else []
        for unit in self.units:
            docs.append(unit.doc)
            docs.extend(unit.sessions)
            if unit.in_class is not None:
                docs.append(unit.in_class)
            if unit.companion is not None:
                docs.append(unit.companion)
        docs.extend(self.items)
        docs.extend(self.homework)
        return docs

    @property
    def outcomes(self) -> list[dict]:
        """The Course Outcomes declared in the syllabus, in order."""
        if self.syllabus is None:
            return []
        return [o for o in (self.syllabus.data.get("outcomes") or []) if isinstance(o, dict)]


#: A unit's Home Session Companion (D-057), and where its video files are kept — in the course,
#: out of git (the companion's command keeps them out, as it does exports).
COMPANION_FILE = "companion.md"
COMPANION_MEDIA = Path("companion") / "media"

#: Where homework lives, and its configuration files (homework module, HW-D01, HW-D02, HW-D16, HW-D30).
HOMEWORK_DIR = Path("assessments") / "homework"
ITEM_CLASSES = "item-classes.yaml"
HOMEWORK_DEFAULTS = "homework-defaults.yaml"
HOMEWORK_DOCUMENT = "homework-document.yaml"
HOMEWORK_CONFIG = (ITEM_CLASSES, HOMEWORK_DEFAULTS, HOMEWORK_DOCUMENT)

#: A homework item's answers, kept out of git (HW-D35): `assessments/answers/UNN-INN.md`, gitignored.
ANSWERS_DIR = Path("assessments") / "answers"
#: The fields that are answers — in a homework item's answers file, never in its committed item file.
#: A choice's `correct` and `rationale` are answers too; the answers file holds them as `correct`
#: (labels) and `rationales` (label → text).
ANSWER_FIELDS = ("model_answer", "rubric", "expected_solution", "tests")


def answers_private(item: dict) -> bool:
    """Whether an item keeps its answers out of git: a homework item — its `usage` includes
    `homework` — that is not also an entry-quiz item, whose answers stay in its file as Core keeps
    them (HW-D35)."""
    usage = item.get("usage")
    usage = usage if isinstance(usage, list) else []
    return "homework" in usage and "in-class-quiz" not in usage


_HOMEWORK_FILE = re.compile(r"HW\d{2}")


def homework_files(course_root: Path) -> list[Path]:
    """The homework files, `assessments/homework/HWNN.md`, in order — only names of that form, so a
    teacher's `HW-notes.md` or `HW03 copy.md` beside them is not taken for a homework."""
    directory = course_root / HOMEWORK_DIR
    if not directory.is_dir():
        return []
    return sorted(p for p in directory.glob("HW*.md") if p.is_file() and _HOMEWORK_FILE.fullmatch(p.stem))


class LayoutError(Exception):
    """The framework or course tree is not where it was expected to be."""


def find_framework_root(start: Path | None = None) -> Path:
    """Walk upward looking for the framework repo (it holds schemas/ and methodologies/)."""
    candidates = []
    if start is not None:
        candidates.append(Path(start).resolve())
    candidates.append(Path.cwd().resolve())
    candidates.append(Path(__file__).resolve().parents[2])

    for candidate in candidates:
        for directory in [candidate, *candidate.parents]:
            if (directory / "schemas").is_dir() and (directory / "methodologies").is_dir():
                return directory
    raise LayoutError(
        "cannot find the framework root (a directory containing schemas/ and methodologies/)"
    )


def find_course_root(start: Path | None = None) -> Path:
    """Walk upward looking for the course tree (the directory holding course.yaml)."""
    base = Path(start).resolve() if start else Path.cwd().resolve()

    if (base / "course.yaml").is_file():
        return base
    for directory in [base, *base.parents]:
        if (directory / "course" / "course.yaml").is_file():
            return directory / "course"
    raise LayoutError(
        "cannot find a course (no course/course.yaml found here or above). "
        "Run `classkit scaffold course` first, or pass an explicit path."
    )


def methodology_path(framework_root: Path, name: str, course_root: Path | None = None) -> Path:
    """The methodology file a course uses: its own, `course/methodologies/<name>.yaml`, when it has
    one by that name, else the framework's. A teacher's own methodology lives in the course, which
    an update of the plugin never touches (plugin migration, Phase 4; assessment §6.5; D-011)."""
    if course_root is not None:
        own = course_root / "methodologies" / f"{name}.yaml"
        if own.is_file():
            return own
    return framework_root / "methodologies" / f"{name}.yaml"


def load_methodology(framework_root: Path, name: str, course_root: Path | None = None) -> dict:
    path = methodology_path(framework_root, name, course_root)
    if not path.is_file():
        folders = [framework_root / "methodologies"]
        if course_root is not None:
            folders.insert(0, course_root / "methodologies")
        available = sorted({p.stem for folder in folders for p in folder.glob("*.yaml")})
        raise LayoutError(
            f"unknown methodology {name!r}. Available: {', '.join(available) or '(none)'}"
        )
    return load_yaml(path)


def load_time_constants(framework_root: Path, overrides: dict | None) -> dict:
    constants = load_yaml(framework_root / "defaults" / "time-constants.yaml")
    constants.update(overrides or {})
    return constants


def normalize_rules(block: dict) -> None:
    """Read a bare ``off`` in a ``rules:`` block as the severity it was meant to be.

    YAML 1.1 — which PyYAML implements — parses an unquoted ``off`` (and ``no``) as the
    boolean ``False``. ``rules: {session_count: off}`` is exactly what the spec tells a
    teacher to write, so it must mean ``"off"``, not fail the schema.
    """
    rules = block.get("rules")
    if isinstance(rules, dict):
        block["rules"] = {code: ("off" if level is False else level) for code, level in rules.items()}


#: A unit's stage `built` was called this until 0.3.0 (D-050); it is still read, as `built`.
OLD_BUILT = "designed"


def normalize_approved(data: dict) -> None:
    """Read an `approved: {date: 2026-10-05}` record as it was meant (D-043, spec §8.9) — the
    syllabus's, and a unit's (D-046).

    An unquoted date parses as a ``datetime.date``; it becomes an ISO string, which is what the
    schema and `classkit status` expect. The key was ``on`` until D-044 — but YAML 1.1 reads a bare
    ``on`` as the boolean ``True`` (the same trap as ``off``), so it was renamed; a record written
    with ``on:`` is still read, as ``date``. A unit's stage ``built`` was called ``designed`` until
    0.3.0 (D-050, with the command's rename to /class-kit:build-unit); a record with the old name is read as
    ``built``.
    """
    record = data.get("approved")
    if not isinstance(record, dict):
        return
    if True in record and "date" not in record:
        record["date"] = record.pop(True)
    if isinstance(record.get("date"), datetime.date):
        record["date"] = record["date"].isoformat()
    if record.get("stage") == OLD_BUILT:
        record["stage"] = "built"


def normalize_item(data: dict) -> None:
    """Read an item's `answer` as `model_answer`, its name since D-031g (renamed with homework,
    HW-D08): an item written before the rename still validates, as an old unit stage `designed` is
    read as `built`."""
    if "answer" in data and "model_answer" not in data:
        data["model_answer"] = data.pop("answer")


def normalize_homework(data: dict) -> None:
    """A homework's `approved` record as for a unit, and an unquoted `due_date` — which YAML reads as
    a date — as the YYYY-MM-DD text the schema expects."""
    normalize_approved(data)
    if isinstance(data.get("due_date"), datetime.date):
        data["due_date"] = data["due_date"].isoformat()


def load_course(course_root: Path, framework_root: Path) -> Course:
    config = load_yaml(course_root / "course.yaml")
    methodology_name = config.get("methodology", "question-driven-25")
    methodology = load_methodology(framework_root, methodology_name, course_root)
    normalize_rules(config)
    normalize_rules(methodology)
    constants = load_time_constants(framework_root, config.get("time_constants"))

    course = Course(
        root=course_root,
        config=config,
        methodology=methodology,
        time_constants=constants,
        methodology_file=methodology_path(framework_root, methodology_name, course_root),
    )

    syllabus_file = course_root / "syllabus" / "syllabus.md"
    if syllabus_file.is_file():
        s_data, s_body = load(syllabus_file)
        normalize_approved(s_data)
        course.syllabus = Doc(syllabus_file, s_data, s_body)

    units_dir = course_root / "units"
    if units_dir.is_dir():
        for unit_dir in sorted(p for p in units_dir.iterdir() if p.is_dir()):
            unit_file = unit_dir / "unit.md"
            if not unit_file.is_file():
                continue
            data, body = load(unit_file)
            normalize_approved(data)
            unit = Unit(doc=Doc(unit_file, data, body), directory=unit_dir)

            sessions_dir = unit_dir / "sessions"
            if sessions_dir.is_dir():
                for session_file in sorted(sessions_dir.glob("*.md")):
                    s_data, s_body = load(session_file)
                    unit.sessions.append(Doc(session_file, s_data, s_body))

            in_class_file = unit_dir / "in-class.md"
            if in_class_file.is_file():
                ic_data, ic_body = load(in_class_file)
                unit.in_class = Doc(in_class_file, ic_data, ic_body)

            companion_file = unit_dir / COMPANION_FILE
            if companion_file.is_file():
                c_data, c_body = load(companion_file)
                normalize_approved(c_data)
                unit.companion = Doc(companion_file, c_data, c_body)

            course.units.append(unit)

    items_dir = course_root / "assessments" / "items"
    if items_dir.is_dir():
        for item_file in sorted(items_dir.glob("*.md")):
            i_data, i_body = load(item_file)
            normalize_item(i_data)
            course.items.append(Doc(item_file, i_data, i_body))

    for homework_file in homework_files(course_root):
        h_data, h_body = load(homework_file)
        normalize_homework(h_data)
        course.homework.append(Doc(homework_file, h_data, h_body))

    answers_dir = course_root / ANSWERS_DIR
    for answers_file in sorted(answers_dir.glob("U*-I*.md")) if answers_dir.is_dir() else []:
        a_data, a_body = load(answers_file)
        course.answers.append(Doc(answers_file, a_data, a_body))

    for name in HOMEWORK_CONFIG:
        path = course_root / "assessments" / name
        if path.is_file():
            try:
                course.homework_config[name] = load_yaml(path) or {}
            except (OSError, UnicodeDecodeError, ValueError, yaml.YAMLError) as exc:
                course.homework_config[name] = str(exc).strip()

    return course
