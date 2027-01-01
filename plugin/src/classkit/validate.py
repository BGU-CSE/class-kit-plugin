"""Course validation.

Two layers:

1. **Schema** — does every file's front matter have the shape tools need to read it?
2. **Semantics** — does the course hold together as a flipped course under its
   declared methodology?

**The teacher is the authority** (D-037): validation informs, it never overrules. Every
rule is one of two kinds, split by a mechanical line:

* **Integrity** — a finding that *names something that does not exist* (a dangling id, an
  unreadable file). Default severity ``error``; the only kind that fails ``validate``.
* **Advisory** — something is *absent or unconventional*: a session over budget, an hour
  drifting off the home study, a week with no class meeting. Default ``warn``, or
  ``alert`` (high priority, reported first) for the coverage chain.

Severity is resolved as: the course's ``course.yaml`` ``rules:`` → the methodology's
``rules:`` → ``DEFAULT_SEVERITY``. A teacher may also accept one exception in a file's
own front matter (``accepted: [{rule, reason}]``); that rule's findings for that file are
then suppressed, and counted rather than hidden.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .model import HOMEWORK_CONFIG, Course, Unit
from .validate_homework import HomeworkChecks

SEVERITIES = ("error", "alert", "warn", "off")

# Every rule the validator knows, with its default severity (spec §8.4). Used when neither
# the course nor the methodology says otherwise. The table is complete on purpose: a rule
# missing from it is a programming error (``report`` raises), and a rule name a teacher
# types that is not in it is a typo worth telling them about (``unknown_rule``).
DEFAULT_SEVERITY = {
    # -- integrity: names something that does not exist --------------------
    "schema": "error",
    "id_consistency": "error",
    "goal_maps_to_objective": "error",
    "outcome_reference": "error",
    "activity_references_guiding_question": "error",
    # D-031a: an id in an activity's `items` names no assessment item — the quiz is written first.
    "activity_item_reference": "error",
    "item_reference": "error",
    "material_locator_resolves": "error",
    # Homework module (HOMEWORK-SPEC §7.2, HW-D32), all consistency rules, silent without homework
    # (HW-D13). A homework, its plan or an item names something that does not exist:
    "homework_item_reference": "error",       # an item it lists, a slot's item or source, item_tools' keys
    "homework_unit_reference": "error",       # a unit it covers
    "homework_plan_reference": "error",       # a slot's Guiding Question, version label or sample question
    "homework_version_reference": "error",    # a version's target; two versions with one label
    "homework_source_quiz_exists": "error",   # the entry quiz a quiz-report homework comes from
    "homework_tools_declared": "error",       # a tool course.yaml's `tools` does not declare
    "class_tools_declared": "error",          # the same, in an item class's default_tools
    "item_class_declared": "error",           # an item class item-classes.yaml does not define
    "item_class_guide_reference": "error",    # a class's writing or checking guide, as a file
    "item_source_resolvable": "error",        # the item an adapted item was made from
    "homework_defaults_class_reference": "error",  # a class the defaults count
    "homework_answers_reference": "error",    # an answers file for no item, or a choice it does not have
    # An autograded code item with nothing to run: the strategy cannot be used (HW-D32).
    "code_execution_reference_present": "error",
    # -- advisory, high priority: the coverage chain -----------------------
    "objective_coverage": "alert",
    # D-046, consistency: an objective that rolls up to no Course Outcome — wrong the moment it is
    # written, so it fires exactly when /class-kit:plan-unit writes objectives. (Its reverse,
    # outcome_coverage, is a completeness rule and parked.)
    "objective_maps_to_outcome": "alert",
    # Homework module: a unit the homework covers that none of its items (or, before the build, its
    # planned slots) tests.
    "homework_coverage": "alert",
    # D-040, consistency: a student-facing place points at instructor-only material. An alert,
    # not an error — nothing reaches a student until it is published, and every exporter
    # refuses instructor material in code (the hard guarantee is there).
    "instructor_material_cited": "alert",
    # -- advisory ----------------------------------------------------------
    "schema_unavailable": "warn",
    "unit_count": "warn",
    # D-046, consistency: a unit's number and title live in the syllabus's unit map and in its
    # unit.md — the one place duplication makes drift likely. A map entry with no directory yet is
    # *not started*, not a mismatch.
    "unit_map_mismatch": "warn",
    "session_count": "warn",
    "goal_count": "warn",
    "goal_type": "warn",
    # Step 4 (D-019, D-020, D-023), consistency: the home study. The budget is one teacher-approved
    # number per question, summed (a missing one makes the session unverifiable); a question has
    # where its answer is found, or is deferred to the class meeting, which must then pick it up.
    "session_budget_feasibility": "warn",
    "answer_reference_present": "warn",
    "deferred_question_resolved_in_class": "warn",
    "min_paths_per_session": "warn",
    # D-020: an older session lists study paths per question; they are one pool per session now.
    "goal_paths_moved": "warn",
    "in_class_missing": "warn",
    "in_class_duration_match": "warn",
    "activity_count": "warn",
    "activity_type": "warn",
    "require_opening_quiz": "warn",
    "activity_without_guiding_question": "warn",
    "activity_references_other_unit": "warn",
    # D-028, D-031e, invariant 4: activities building on no guiding question may be legitimate, but
    # their total time is capped — an hour made of them is a lecture again.
    "in_class_unmapped_time_cap": "warn",
    "item_no_correct_choice": "warn",
    # Step 5 (D-031c, D-038), consistency: the entry quiz. A unit with no entry-quiz item gives the
    # class hour nothing to open with; an open quiz item with no rubric cannot be marked alike.
    "unit_has_entry_quiz_items": "warn",
    "open_item_without_rubric": "warn",
    # A multiple-choice item has one correct choice; several right answers make it multiple-select.
    "multiple_choice_one_correct": "warn",
    # D-056, consistency: the entry quiz against its settings — the course's `in_class.quiz` over the
    # methodology's. Silent without settings, and until the unit has a quiz item.
    "quiz_groups": "warn",          # the versions and the items in each; every item names its version
    "quiz_item_shape": "warn",      # the format and the number of choices
    "quiz_group_balance": "warn",   # difficulties differ within a version; every version has one mix
    "quiz_topic_overlap": "warn",   # a guiding question tested twice; a version's items from one session
    "quiz_minutes": "warn",         # the class hour's quiz activity takes the settings' minutes
    "syllabus_workload_missing": "warn",
    "guiding_question_assessed": "warn",
    "unknown_rule": "warn",
    "accepted_without_reason": "warn",
    "materials_not_ingested": "warn",
    # Plugin migration, Phase 4, consistency: the course's own methodology has the name of one the
    # framework ships, so it silently replaces it for this course and no longer gets its changes.
    "methodology_replaces_framework": "warn",
    # D-040, consistency: git tracks private material — it is in the repo's history.
    "private_material_committed": "warn",
    # D-041, consistency: course/.gitignore is absent or does not keep private material out of git.
    "course_gitignore_missing": "warn",
    # D-040, consistency: a `M<NNNN>#anchor` in a Markdown body names something that does not
    # exist. Integrity in substance, advisory in severity: prose is read by people and may be a
    # dated snapshot (materials/coverage.md) that legitimately goes stale.
    "material_locator_in_text": "warn",
    # Homework module, advisory (HW-D32): departures the teacher may mean.
    "homework_item_usage": "warn",            # an item listed without `homework` in its usage
    "homework_units_declared": "warn",        # an item or slot from a unit the homework does not cover
    "homework_budget_fits": "warn",           # minutes against total_minutes (HW-D06)
    "homework_versions_targeted": "warn",     # versions and their targets (HW-D26)
    "graded_requires_rubric": "warn",         # a graded homework's open or code item without a rubric
    "item_class_bundle_drift": "warn",        # an item's Bloom or minutes outside its class
    "item_class_evaluation_declared": "warn",  # a class that does not say how its items are checked
    "homework_defaults_consistent": "warn",   # defaults that plan no item, or do not fit the budget
    # HW-D35, consistency, like private_material_committed: a homework item's answers are in git —
    # in its committed item file, or an answers file git tracks.
    "homework_answers_committed": "warn",
    # D-057, the Home Session Companion (spec §8.11). Silent for a unit without companion.md. A part
    # for a Guiding Question the unit does not have is integrity; the rest is advice.
    "companion_goal_reference": "error",
    "companion_teaches": "warn",          # a part that only points to the book, teaching nothing
    "companion_book_reference": "warn",   # a book reference with no picture, which the page does not show
    "companion_question_key": "warn",     # a question on a video the page cannot check
    "companion_time": "warn",             # a session's companion against the session's budget
    "companion_goal_missing": "warn",     # a Guiding Question the companion does not teach
}

# The order findings are printed in: alerts first (spec §8.4), then errors, then warnings.
REPORT_ORDER = {"alert": 0, "error": 1, "warn": 2}

SCHEMA_FOR = {
    "course": "course.schema.json",
    "syllabus": "syllabus.schema.json",
    "unit": "unit.schema.json",
    "session": "study-session.schema.json",
    "in-class": "in-class-session.schema.json",
    "item": "assessment-item.schema.json",
    "methodology": "methodology.schema.json",
    "manifest": "manifest.schema.json",
    "homework": "homework.schema.json",
    "item-classes.yaml": "item-classes.schema.json",
    "homework-defaults.yaml": "homework-defaults.schema.json",
    "homework-document.yaml": "homework-document.schema.json",
    "answers": "answers.schema.json",
    "companion": "companion.schema.json",
}

# Where a material locator (`M0007`, `M0007#slide-18`, spec §8.1) may appear, per artifact: a
# path into the front matter, `*` meaning every element of a list. `material_locator_resolves`
# checks every string these reach.
LOCATOR_FIELDS: dict[str, tuple[tuple[str, ...], ...]] = {
    "session": (
        ("goals", "*", "answer", "*", "ref"),  # where a guiding question's answer is (D-019)
        ("paths", "*", "ref"),  # the session's study paths (D-020)
        ("goals", "*", "paths", "*", "ref"),  # an older session's per-question paths
    ),
    "in-class": (
        ("activities", "*", "materials", "*"),  # what an activity uses in the room
    ),
    "companion": (
        ("parts", "*", "see_also", "*", "ref"),  # where a student can read more (D-057)
        ("parts", "*", "rests_on", "*"),  # where a part's content comes from
    ),
}

# The student-facing subset of LOCATOR_FIELDS (D-040): a material cited here is one a student
# is pointed at, so it must not be `audience: instructor` (`instructor_material_cited`). Later
# phases add a Gem's knowledge files. `activities[].materials` is deliberately absent: the
# in-class plan is the teacher's, and "discuss the manual's solution on p. 13" is legitimate there.
STUDENT_FACING_FIELDS: dict[str, tuple[tuple[str, ...], ...]] = {
    "session": (
        ("goals", "*", "answer", "*", "ref"),
        ("paths", "*", "ref"),
        ("goals", "*", "paths", "*", "ref"),
    ),
    # The companion's book references are shown to students (D-057); `rests_on` is not.
    "companion": (
        ("parts", "*", "see_also", "*", "ref"),
    ),
}

# What `course/.gitignore` must list (D-041, `course_gitignore_missing`) — the same two paths
# `classkit doctor` asks git about.
GITIGNORE_REQUIRED = ("materials/source/private/", "materials/private-text/")
# … and, once the course has homework, where its answers are kept (HW-D35).
ANSWERS_IGNORED = "assessments/answers/"

# What `private_material_committed` asks git about (D-040). `:(icase)` because macOS git ignores
# `Private/` too, and ingest treats any case of it as private.
PRIVATE_PATHSPECS = (":(icase)materials/source/private", ":(icase)materials/private-text")

# The id a finding is about (D-048): a course id (U01, U01-O3, U01-S02, U01-S02-G1, U01-IC, U01-A1,
# U01-I01, CO2, HW01) or a material locator (M0007, M0007#slide-18) — the first one its message names.
ITEM_ID = re.compile(r"\b(?:U\d{2}(?:-(?:O\d+|S\d{2}(?:-G\d+)?|IC|A\d+|I\d+))?|CO\d+|HW\d{2})\b"
                     r"|(?<![\w/.#-])M\d{4}(?:#[\w-]+)?")

# `M0007` or `M0007#slide-18` inside a string — not part of a longer word, a URL path, or an
# anchor of its own.
LOCATOR = re.compile(r"(?<![\w/.#-])(M\d{4})(?!\w)(?:#([\w-]+))?")

# Course files whose Markdown *body* `material_locator_in_text` reads, besides every front-matter
# document (syllabus, units, sessions, in-class, items). Not LOG.md — history: a locator to a
# since-removed material is a true record — and not ingested/ or private-text/, derived text.
PROSE_FILES = (Path("materials") / "coverage.md",)

_HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)


def _reach(data, path: tuple[str, ...]):
    """Every value at `path` inside `data`, following `*` into lists."""
    if not path:
        yield data
        return
    head, rest = path[0], path[1:]
    if head == "*":
        if isinstance(data, list):
            for element in data:
                yield from _reach(element, rest)
    elif isinstance(data, dict) and head in data:
        yield from _reach(data[head], rest)


_MARK = {"error": "ERROR", "alert": "ALERT", "warn": "warn "}


@dataclass
class Finding:
    level: str  # "error" | "alert" | "warn"
    code: str
    where: str
    message: str
    #: the item the finding is about (D-048) — an objective, a guiding question, an activity, an
    #: assessment item, a unit, a material locator — so an `accepted:` entry can name just it
    item: str | None = None

    def __str__(self) -> str:
        return f"{_MARK[self.level]}  {self.where}\n       [{self.code}] {self.message}"


@dataclass
class Acceptance:
    """One `accepted:` entry: a teacher's deliberate exception to one rule, in one file."""

    path: Path
    rule: str
    reason: str
    #: the one item this exception covers (D-048); None — the whole file
    item: str | None = None
    #: findings this entry suppressed in the last run — 0 means it no longer matches anything
    suppressed: list[Finding] = field(default_factory=list)


def _as_dict(value) -> dict:
    return value if isinstance(value, dict) else {}


class Validator(HomeworkChecks):
    def __init__(self, course: Course, framework_root: Path):
        self.course = course
        self.framework_root = framework_root
        self.findings: list[Finding] = []
        # Who has the last word (spec §8.4): the course's own `rules:` over the
        # methodology's, over the framework defaults.
        self.rules = {
            **_as_dict(course.methodology.get("rules")),
            **_as_dict(course.config.get("rules")),
        }
        self.acceptances: list[Acceptance] = [
            Acceptance(doc.path.resolve(), str(entry["rule"]), str(entry.get("reason") or "").strip(),
                       str(entry["id"]).strip() if entry.get("id") else None)
            for doc in course.documents()
            for entry in doc.accepted
        ]

    # -- reporting ---------------------------------------------------------

    def severity(self, code: str) -> str:
        if code not in DEFAULT_SEVERITY:
            raise KeyError(f"validation rule {code!r} has no entry in DEFAULT_SEVERITY")
        level = self.rules.get(code, DEFAULT_SEVERITY[code])
        return level if level in SEVERITIES else DEFAULT_SEVERITY[code]

    def report(self, code: str, where: str | Path, message: str, *, item: str | None = None) -> None:
        """Record a finding. `item` is what it is about (D-048); when not given, it is the first
        id the message names — every rule's message leads with its subject ("objective U01-O3 …",
        "U01-S02-G1: …", "cites M0007#slide-3 …"), and a test pins that per rule."""
        level = self.severity(code)
        if level == "off":
            return
        finding_path = Path(where).resolve()
        where_str = str(where)
        try:
            where_str = Path(where_str).relative_to(self.course.root.parent).as_posix()
        except (ValueError, OSError):
            pass
        if item is None:
            found = ITEM_ID.search(message)
            item = found.group(0) if found else None
        finding = Finding(level, code, where_str, message, item)

        # A teacher's accepted exception for this rule in this file suppresses it — but it
        # is recorded against the acceptance, so `validate` can still count it. An entry naming
        # an `id` covers only that item (D-048).
        for acceptance in self.acceptances:
            if acceptance.rule == code and acceptance.path == finding_path \
                    and (acceptance.item is None or acceptance.item == item):
                acceptance.suppressed.append(finding)
                return
        self.findings.append(finding)

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.level == "error"]

    @property
    def suppressed(self) -> list[Finding]:
        """Findings a teacher's `accepted:` entry silenced — counted, never shown as noise."""
        return [f for a in self.acceptances for f in a.suppressed]

    def ordered(self) -> list[Finding]:
        """Findings in report order: alerts, then errors, then warnings (stable within each)."""
        return sorted(self.findings, key=lambda f: REPORT_ORDER[f.level])

    # -- entry point -------------------------------------------------------

    def run(self) -> list[Finding]:
        self.course_goal_ids = {
            str(goal.get("id"))
            for unit in self.course.units
            for goal in unit.goals()
            if isinstance(goal, dict)
        }
        self.check_schemas()
        self.check_rule_names()
        self.check_methodology_source()
        self.check_syllabus()
        self.check_unit_count()
        self.check_unit_map()
        for unit in self.course.units:
            self.check_unit(unit)
        self.check_items()
        self.check_assessment_coverage()
        self.check_homework()
        self.check_materials()
        return self.findings

    # -- layer 1: schema ---------------------------------------------------

    def check_schemas(self) -> None:
        try:
            import jsonschema  # noqa: PLC0415
        except ImportError:
            self.report(
                "schema_unavailable",
                self.course.root / "course.yaml",
                "jsonschema is not installed, so front matter was not schema-checked. "
                "Install the tooling with `pip install -e .` in the framework repo.",
            )
            return

        import json  # noqa: PLC0415

        cache: dict[str, dict] = {}

        def check(kind: str, where: Path, data: dict) -> None:
            if kind not in cache:
                cache[kind] = json.loads(
                    (self.framework_root / "schemas" / SCHEMA_FOR[kind]).read_text(encoding="utf-8")
                )
            validator = jsonschema.Draft202012Validator(cache[kind])
            for error in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
                location = "/".join(str(p) for p in error.path) or "(root)"
                self.report("schema", where, f"{location}: {error.message}")

        check("course", self.course.root / "course.yaml", self.course.config)
        if self.course.syllabus is not None:
            check("syllabus", self.course.syllabus.path, self.course.syllabus.data)
        check("methodology", self._methodology_file(), self.course.methodology)
        for unit in self.course.units:
            check("unit", unit.doc.path, unit.doc.data)
            for session in unit.sessions:
                check("session", session.path, session.data)
            if unit.in_class:
                check("in-class", unit.in_class.path, unit.in_class.data)
            if unit.companion:
                check("companion", unit.companion.path, unit.companion.data)
        for item in self.course.items:
            check("item", item.path, item.data)
        manifest = self._manifest()
        if manifest is not None:
            check("manifest", self.course.root / "materials" / "manifest.yaml", manifest)
        for homework in self.course.homework:
            check("homework", homework.path, homework.data)
        for answers in self.course.answers:
            check("answers", answers.path, answers.data)
        # The homework's configuration files (homework module) — each only when it exists.
        for name in HOMEWORK_CONFIG:
            content = self.course.homework_config.get(name)
            path = self.course.root / "assessments" / name
            if isinstance(content, dict):
                check(name, path, content)
            elif isinstance(content, str):
                self.report("schema", path, f"cannot be read: {content}")

    # -- layer 2: semantics ------------------------------------------------

    def _methodology_file(self) -> Path:
        """The file the course's methodology was read from — the course's own, or the framework's."""
        return self.course.methodology_file or (
            self.framework_root / "methodologies" / f"{self.course.methodology.get('id')}.yaml")

    def check_methodology_source(self) -> None:
        """A teacher's own methodology lives in `course/methodologies/` and is read first. One with
        the name of a methodology the framework ships replaces it for this course — silently, and
        for good: the framework's later changes to it never reach the course, and a reader who sees
        the familiar name expects the familiar numbers. Advisory: the teacher may mean it."""
        own = self.course.methodology_file
        if own is None or not own.is_relative_to(self.course.root):
            return
        if (self.framework_root / "methodologies" / own.name).is_file():
            self.report(
                "methodology_replaces_framework", own,
                f"methodology {own.stem!r}: the course's own file has the name of the framework's, "
                "so it replaces it for this course and no longer gets its changes. Give it a name "
                "of its own (for example `my-30`) and set that name in course.yaml.")

    def check_rule_names(self) -> None:
        """A rule name nothing recognises is almost certainly a typo — and a mistyped
        override or acceptance silently does nothing, so the teacher believes a rule is
        handled when it is not. Advisory: the unrecognised entry merely has no effect."""
        known = set(DEFAULT_SEVERITY)
        sources = [
            (self.course.root / "course.yaml", "course.yaml `rules:`",
             _as_dict(self.course.config.get("rules"))),
            (
                self._methodology_file(),
                "the methodology's `rules:`",
                _as_dict(self.course.methodology.get("rules")),
            ),
        ]
        for where, label, rules in sources:
            for code in sorted(set(rules) - known):
                self.report("unknown_rule", where, f"{label} names {code!r}, which is not a "
                            "validation rule, so the entry has no effect.")
        for acceptance in self.acceptances:
            if acceptance.rule not in known:
                self.report(
                    "unknown_rule",
                    acceptance.path,
                    f"`accepted:` names {acceptance.rule!r}, which is not a validation rule, "
                    "so it suppresses nothing.",
                )
        # A silenced finding nobody can later explain is what a reason prevents — but a
        # missing reason is the teacher's call, so it is advice, not a failure (D-038).
        for acceptance in self.acceptances:
            if not acceptance.reason:
                self.report(
                    "accepted_without_reason",
                    acceptance.path,
                    f"`accepted:` for {acceptance.rule!r} gives no `reason`. It still takes "
                    "effect; a reason is what lets someone understand the exception next year.",
                )

    def check_syllabus(self) -> None:
        """The syllabus's own checks. The coverage chain between Course Outcomes and unit
        objectives is checked separately, once objectives carry `outcomes`.

        `workload` is optional (D-031d) so a teacher can draft and validate a syllabus
        before credits are settled — but a syllabus that never gains one is a syllabus
        nobody can plan against, so its absence is a standing warning rather than silence.
        """
        syllabus = self.course.syllabus
        where = self.course.root / "syllabus" / "syllabus.md"

        if syllabus is None:
            self.report(
                "syllabus_workload_missing",
                where,
                "there is no syllabus/syllabus.md, so the course declares no workload. "
                "Run `classkit scaffold course` to create the skeleton.",
            )
            return

        if not syllabus.data.get("workload"):
            self.report(
                "syllabus_workload_missing",
                syllabus.path,
                "the syllabus declares no workload. Fill in `workload` (credits, "
                "credit_system, and optionally total_hours) once they are settled.",
            )

    def check_unit_count(self) -> None:
        declared = self.course.config.get("units")
        actual = len(self.course.units)
        if not isinstance(declared, int):
            return
        if actual > declared:
            self.report(
                "unit_count",
                self.course.root / "course.yaml",
                f"course.yaml declares {declared} units but {actual} exist on disk.",
            )
        elif actual < declared:
            self.report(
                "unit_count",
                self.course.root / "course.yaml",
                f"{actual} of {declared} units exist so far.",
            )

    def check_unit_map(self) -> None:
        """`unit_map_mismatch` (D-040, D-046): the syllabus's unit map and the units disagree — a
        unit directory whose number is not on the map or whose title differs from its entry, or a
        map whose length differs from `course.yaml` `units`. A consistency rule. A map entry with
        no directory yet is *not started*, not a mismatch; a syllabus with no map yet (not drafted)
        has nothing to disagree with."""
        syllabus = self.course.syllabus
        entries = [e for e in (syllabus.data.get("unit_map") or []) if isinstance(e, dict)] \
            if syllabus is not None and isinstance(syllabus.data.get("unit_map"), list) else []
        if not entries:
            return

        declared = self.course.config.get("units")
        if isinstance(declared, int) and len(entries) != declared:
            self.report(
                "unit_map_mismatch",
                syllabus.path,
                f"the unit map has {len(entries)} units; course.yaml declares {declared}.",
            )

        titles = {e.get("number"): str(e.get("title") or "") for e in entries if isinstance(e.get("number"), int)}

        def same(a: str, b: str) -> bool:
            return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()

        for unit in self.course.units:
            match = re.match(r"(\d{2})-", unit.directory.name)
            number = int(match.group(1)) if match else unit.doc.data.get("number")
            if not isinstance(number, int):
                continue
            if number not in titles:
                self.report(
                    "unit_map_mismatch",
                    unit.doc.path,
                    f"unit {number} is not on the syllabus's unit map. Add it to the map "
                    "(/class-kit:build-syllabus), or remove the unit if it was a mistake.",
                    item=unit.id,
                )
            elif not same(str(unit.doc.data.get("title") or ""), titles[number]):
                self.report(
                    "unit_map_mismatch",
                    unit.doc.path,
                    f"unit {number} is titled {unit.doc.data.get('title')!r} here but "
                    f"{titles[number]!r} on the syllabus's unit map — make them the same, in "
                    "whichever file is wrong.",
                    item=unit.id,
                )

    def check_unit(self, unit: Unit) -> None:
        methodology = self.course.methodology
        home = methodology.get("home_study", {})
        in_class_cfg = methodology.get("in_class", {})

        objective_ids = {o.get("id") for o in unit.objectives if isinstance(o, dict)}
        goal_ids: set[str] = set()

        # --- objectives roll up to Course Outcomes that exist (D-021, D-037). Naming one that
        # does not exist is integrity; naming none at all is advisory — an alert (D-046).
        outcome_ids = {str(o.get("id")) for o in self.course.outcomes}
        for objective in unit.objectives:
            if not isinstance(objective, dict):
                continue
            if not objective.get("outcomes"):
                self.report(
                    "objective_maps_to_outcome",
                    unit.doc.path,
                    f"objective {objective.get('id')} names no Course Outcome, so it rolls up to "
                    "nothing in the syllabus. Add `outcomes: [CO…]` — the outcome(s) it serves; "
                    "or, if no outcome fits, say so: add an outcome in the syllabus, or accept "
                    "the exception (`accepted:` in unit.md). Never attach the nearest outcome "
                    "just to silence this.",
                )
            for outcome in objective.get("outcomes") or []:
                if outcome not in outcome_ids:
                    self.report(
                        "outcome_reference",
                        unit.doc.path,
                        f"objective {objective.get('id')} rolls up to {outcome!r}, which the "
                        "syllabus does not declare as a Course Outcome.",
                    )

        # --- study sessions
        expected_sessions = home.get("sessions_per_unit")
        if isinstance(expected_sessions, int) and len(unit.sessions) != expected_sessions:
            self.report(
                "session_count",
                unit.doc.path,
                f"{unit.id} has {len(unit.sessions)} study sessions; "
                f"methodology '{methodology.get('id')}' expects {expected_sessions}.",
            )

        goal_range = home.get("goals_per_session") or {}
        allowed_types = home.get("allowed_goal_types") or []
        min_paths = (methodology.get("study_paths") or {}).get("min_paths_per_session", 0)
        picked_up = {
            goal_id
            for activity in ((unit.in_class.data.get("activities") or []) if unit.in_class else [])
            if isinstance(activity, dict)
            for goal_id in (activity.get("guiding_questions") or [])
        }

        for session in unit.sessions:
            goals = session.data.get("goals") or []

            if goal_range:
                low, high = goal_range.get("min"), goal_range.get("max")
                if isinstance(low, int) and isinstance(high, int) and not low <= len(goals) <= high:
                    self.report(
                        "goal_count",
                        session.path,
                        f"{session.id} has {len(goals)} goals; methodology expects {low}-{high}.",
                    )

            if session.data.get("unit") != unit.id:
                self.report(
                    "id_consistency",
                    session.path,
                    f"{session.id} declares unit {session.data.get('unit')!r}, "
                    f"but sits in {unit.id}.",
                )

            number = session.data.get("number")
            if isinstance(number, int):
                expected_id = f"{unit.id}-S{number:02d}"
                if session.id != expected_id:
                    self.report(
                        "id_consistency",
                        session.path,
                        f"id {session.id!r} does not match unit+number (expected {expected_id!r}).",
                    )

            for goal in goals:
                if not isinstance(goal, dict):
                    continue
                goal_id = str(goal.get("id", ""))
                goal_ids.add(goal_id)

                if goal_id and not goal_id.startswith(f"{session.id}-G"):
                    self.report(
                        "id_consistency",
                        session.path,
                        f"goal {goal_id!r} is not prefixed by its session id {session.id!r}.",
                    )

                if allowed_types and goal.get("type") not in allowed_types:
                    self.report(
                        "goal_type",
                        session.path,
                        f"{goal_id}: type {goal.get('type')!r} is not allowed by methodology "
                        f"'{methodology.get('id')}' (allowed: {', '.join(allowed_types)}).",
                    )

                for objective in goal.get("objectives") or []:
                    if objective not in objective_ids:
                        self.report(
                            "goal_maps_to_objective",
                            session.path,
                            f"{goal_id} references objective {objective!r}, "
                            f"which {unit.id} does not define.",
                        )

                # D-019, D-023: where the answer is found — or a thinking prompt the class picks up.
                if goal.get("defer_to_class") is True:
                    if goal_id not in picked_up:
                        self.report(
                            "deferred_question_resolved_in_class",
                            session.path,
                            f"{goal_id} is deferred to class (`defer_to_class: true`), but no "
                            f"activity of {unit.id}'s class hour picks it up. Add it to an "
                            "activity's `guiding_questions` — deferring costs class time — or "
                            "give it an `answer` and drop the deferral.",
                        )
                elif not goal.get("answer"):
                    self.report(
                        "answer_reference_present",
                        session.path,
                        f"{goal_id} has no `answer` — where the correct answer is found (a "
                        "material locator, a book's section) — and is not deferred to class. "
                        "Add one, or, for a thinking prompt the class meeting resolves, set "
                        "`defer_to_class: true`.",
                    )

            # D-020: a session written before step 4 lists its study paths per question. One
            # finding per session, not per question; those paths still count as the session's.
            old_style = [str(g.get("id", "?")) for g in goals if isinstance(g, dict) and g.get("paths")]
            if old_style:
                self.report(
                    "goal_paths_moved",
                    session.path,
                    f"{session.id} lists study paths per question ({', '.join(old_style)}), the form "
                    "written before D-020: they are one pool per session now, in the session's "
                    "`paths`, and each question has its own `est_minutes` and `answer`. "
                    f"/class-kit:build-unit {int(unit.id[1:])} session {session.data.get('number', '?')} "
                    "rewrites it in the new form.",
                    item=session.id,
                )

            paths = session.data.get("paths") or []
            if len(paths) < min_paths and not old_style:
                self.report(
                    "min_paths_per_session",
                    session.path,
                    f"{session.id} offers {len(paths)} study path{'' if len(paths) == 1 else 's'}; "
                    f"the methodology suggests at least {min_paths}. A path is any resource a "
                    "student may use for the whole session — the class Gem, a chapter, a video.",
                )

            self.check_session_feasibility(session, goals)

        # --- objective coverage — not for a unit whose recorded stage is *planned* (D-047): it asks
        # whether a guiding question addresses each objective, which has no answer before the unit
        # is built (the placeholder sessions name only the first objectives), and an alert that
        # always fires in that state teaches the teacher to ignore alerts (D-033).
        record = unit.doc.data.get("approved")
        planned = isinstance(record, dict) and record.get("stage") == "planned"
        covered = set() if planned else {
            objective
            for session in unit.sessions
            for goal in (session.data.get("goals") or [])
            if isinstance(goal, dict)
            for objective in (goal.get("objectives") or [])
        }
        for objective in ([] if planned else sorted(o for o in objective_ids if o)):
            if objective not in covered:
                self.report(
                    "objective_coverage",
                    unit.doc.path,
                    f"objective {objective} is not addressed by any guiding question.",
                )

        # --- the entry quiz (D-031c): ≥1 item of this unit for the class hour to open with. Not for a
        # unit whose recorded stage is *planned* — the quiz is built with the unit, so before that
        # the warning would always fire (the same reasoning as objective_coverage, D-047).
        if not planned and not any(
            item.data.get("unit") == unit.id and _is_quiz_item(item.data) for item in self.course.items
        ):
            self.report(
                "unit_has_entry_quiz_items",
                unit.doc.path,
                f"{unit.id} has no entry-quiz item (`usage: [in-class-quiz]`), so its class hour has "
                f"nothing to open with — the quiz is what makes the hour depend on the prework. "
                f"/class-kit:build-unit {int(unit.id[1:])} quiz writes it.",
            )

        self.check_quiz(unit)
        self.check_companion(unit)

        # --- in-class session
        if unit.in_class is None:
            self.report("in_class_missing", unit.doc.path, f"{unit.id} has no in-class.md.")
            return

        self.check_in_class(unit, goal_ids, in_class_cfg)

    def check_companion(self, unit: Unit) -> None:
        """The unit's Home Session Companion (D-057, spec §8.11). Consistency rules: silent for a unit
        without `companion.md`. Its locators are checked with the sessions' (`material_locator_resolves`,
        `instructor_material_cited`)."""
        doc = unit.companion
        if doc is None:
            return
        if doc.data.get("unit") != unit.id:
            self.report("id_consistency", doc.path,
                        f"the companion declares unit {doc.data.get('unit')!r}, but sits in {unit.id}.",
                        item=unit.id)
        goals = {str(g.get("id")): (session, g) for session in unit.sessions
                 for g in (session.data.get("goals") or []) if isinstance(g, dict)}
        parts: dict[str, list[dict]] = {}
        for part in doc.data.get("parts") or []:
            if not isinstance(part, dict):
                continue
            goal_id = str(part.get("goal", ""))
            if goal_id not in goals:
                self.report("companion_goal_reference", doc.path,
                            f"{goal_id}: the companion teaches a Guiding Question {unit.id} does not "
                            "have. Name one of its sessions' questions, or drop the part.", item=goal_id)
                continue
            parts.setdefault(goal_id, []).append(part)
            items = [i for i in (part.get("items") or []) if isinstance(i, dict)]
            if not any(i.get("kind") in ("video", "text", "prompt") for i in items):
                self.report("companion_teaches", doc.path,
                            f"{goal_id}: the part teaches nothing — "
                            + ("it only points to the book. " if part.get("see_also") else "it has no item. ")
                            + "A companion teaches every question it takes on: a video, a short text, or a "
                            "prompt for the Companion Agent; the book is a supplement (D-057).", item=goal_id)
            if any(isinstance(r, dict) and not r.get("picture") for r in part.get("see_also") or []):
                self.report("companion_book_reference", doc.path,
                            f"{goal_id}: `see_also` holds a bare book reference, which the page does not "
                            "show. Give it a `picture` — drawn for the page, or from a material that is not "
                            "private — or put a short text or a prompt for the AI assistant under `more` "
                            "(D-057).",
                            item=goal_id)
            for item in items:
                for number, question in enumerate(item.get("questions") or [], start=1):
                    problem = _question_problem(question) if isinstance(question, dict) else None
                    if problem:
                        self.report("companion_question_key", doc.path,
                                    f"{goal_id}: question {number} on the video "
                                    f"{item.get('title') or item.get('src') or ''!s} — {problem}",
                                    item=goal_id)
        for goal_id, (session, goal) in goals.items():
            if goal_id not in parts and goal.get("defer_to_class") is not True:
                self.report("companion_goal_missing", doc.path,
                            f"{goal_id}: the companion does not teach this Guiding Question, so a student "
                            "following the page meets it only in the session. Add a part, or accept the "
                            "exception if the session's own study paths are enough.", item=goal_id)
        self.check_companion_time(unit, doc, parts)

    def check_companion_time(self, unit: Unit, doc, parts: dict[str, list[dict]]) -> None:
        """`companion_time`: a session the companion teaches, timed as a student will spend it — the
        companion's items for the questions it teaches, the question's own estimate for the others,
        and the overhead — against the session's budget, as `session_budget_feasibility` times the
        session itself. An item with no `minutes` makes it unverifiable. Sessions the companion does
        not touch are left to `session_budget_feasibility`."""
        home = self.course.methodology.get("home_study", {})
        tolerance = home.get("budget_tolerance_minutes", 0)
        tolerance = tolerance if isinstance(tolerance, (int, float)) else 0
        overhead = self.course.time_constants.get("session_overhead_minutes", 0)
        overhead = overhead if isinstance(overhead, (int, float)) else 0
        number = lambda value: isinstance(value, (int, float)) and not isinstance(value, bool)  # noqa: E731
        for session in unit.sessions:
            goals = [g for g in (session.data.get("goals") or []) if isinstance(g, dict)]
            if not any(str(g.get("id")) in parts for g in goals):
                continue
            budget = session.data.get("duration_minutes") or home.get("session_minutes")
            if not number(budget):
                continue
            total, unknown, over = float(overhead), [], []
            for goal in goals:
                goal_id = str(goal.get("id"))
                if goal_id in parts:
                    minutes = 0.0
                    for item in (i for p in parts[goal_id] for i in (p.get("items") or []) if isinstance(i, dict)):
                        if number(item.get("minutes")):
                            minutes += item["minutes"]
                        else:
                            unknown.append(f"{goal_id} ({item.get('kind', 'item')} "
                                           f"{item.get('title') or ''!s})".replace(" )", ")"))
                    total += minutes
                    if number(goal.get("est_minutes")) and minutes > goal["est_minutes"]:
                        over.append(f"{goal_id} {minutes:g} min (estimated {goal['est_minutes']:g})")
                elif number(goal.get("est_minutes")):
                    total += goal["est_minutes"]
                else:
                    unknown.append(goal_id)
            if unknown:
                self.report("companion_time", doc.path,
                            f"{session.id}: no `minutes` for {', '.join(unknown)}, so the companion's "
                            f"{budget:g}-minute session cannot be checked (the rest come to ~{total:g} "
                            "min with the overhead). A video's minutes are its length plus its questions.",
                            item=session.id)
            elif total > budget + tolerance:
                self.report("companion_time", doc.path,
                            f"{session.id}: following the companion takes ~{total:g} min with the "
                            f"{overhead:g}-minute overhead, but the session is {budget:g} min"
                            + (f" (tolerance {tolerance:g})" if tolerance else "")
                            + (f" — over its questions' estimates: {'; '.join(over)}" if over else "")
                            + ". Shorten or cut an item, or change the estimate in the session with the "
                            "teacher — never by shaving the minutes.", item=session.id)

    def check_quiz(self, unit: Unit) -> None:
        """The unit's entry quiz against its settings (D-056). Consistency rules: silent without
        settings, and until the unit has a quiz item."""
        settings = self.course.quiz_settings
        items = sorted((i for i in self.course.items
                        if i.data.get("unit") == unit.id and _is_quiz_item(i.data)), key=lambda i: i.id)
        if not settings or not items:
            return

        # --- each item's shape: its format, and how many choices its file has
        fmt, count = settings.get("format"), settings.get("choices")
        for item in items:
            data = item.data
            if isinstance(fmt, str) and data.get("format") != fmt:
                self.report(
                    "quiz_item_shape", item.path,
                    f"{item.id} is {data.get('format')!r}; the quiz's items are {fmt!r} "
                    "(its settings, `in_class.quiz.format`).",
                )
            choices = data.get("choices")
            if _is_int(count) and isinstance(choices, list) and len(choices) != count \
                    and (not isinstance(fmt, str) or data.get("format") == fmt):
                extra = (", not counting the \"I don't know\" the export adds"
                         if settings.get("dont_know_choice") else "")
                self.report(
                    "quiz_item_shape", item.path,
                    f"{item.id} has {len(choices)} choices; the quiz's items have {count}{extra} "
                    "(`in_class.quiz.choices`).",
                )

        # --- the versions: one per group that meets separately, each with its number of items
        groups, per = settings.get("groups"), settings.get("items_per_group")
        versions: dict[int, list] = {}
        for item in items:
            version = item.data.get("quiz_group")
            if version is not None and not _is_int(version):
                continue  # not a number: the schema reports it
            if version is None:
                if _is_int(groups) and groups > 1:
                    self.report(
                        "quiz_groups", item.path,
                        f"{item.id} names no `quiz_group`: the quiz has {groups} versions, one per "
                        "group that meets separately, and each item belongs to one.",
                    )
                    continue
                version = 1
            if _is_int(groups) and _is_int(version) and version > groups:
                self.report(
                    "quiz_groups", item.path,
                    f"{item.id} is in version {version}, but the quiz has {groups} "
                    "(`in_class.quiz.groups`).",
                )
                continue
            versions.setdefault(version, []).append(item)
        if _is_int(groups):
            missing = [str(v) for v in range(1, groups + 1) if v not in versions]
            if missing:
                self.report(
                    "quiz_groups", unit.doc.path,
                    f"{unit.id}: the entry quiz has no item in version {', '.join(missing)} of "
                    f"{groups} — each group that meets separately gets its own version "
                    "(`in_class.quiz.groups`).",
                    item=unit.id,
                )
        if _is_int(per):
            for version, members in sorted(versions.items()):
                if len(members) != per:
                    self.report(
                        "quiz_groups", unit.doc.path,
                        f"{unit.id}: version {version} of the entry quiz has {len(members)} item"
                        f"{'s' if len(members) != 1 else ''} ({', '.join(m.id for m in members)}); "
                        f"each version has {per} (`in_class.quiz.items_per_group`).",
                        item=unit.id,
                    )

        # --- difficulty: within a version the items differ; every version has the same mix
        mixes: dict[int, tuple] = {}
        for version, members in sorted(versions.items()):
            levels = [m.data.get("difficulty") for m in members]
            if len(members) > 1 and not all(levels):
                unset = [m.id for m in members if not m.data.get("difficulty")]
                self.report(
                    "quiz_group_balance", unit.doc.path,
                    f"{unit.id}: version {version} of the entry quiz cannot be balanced — "
                    f"{', '.join(unset)} {'has' if len(unset) == 1 else 'have'} no `difficulty`.",
                    item=unit.id,
                )
                continue
            if len(set(levels)) < len(levels):
                shown = ", ".join(f"{m.id} {level}" for m, level in zip(members, levels))
                self.report(
                    "quiz_group_balance", unit.doc.path,
                    f"{unit.id}: version {version} of the entry quiz has items of the same difficulty "
                    f"({shown}); within a version they differ — an easier item and a harder one.",
                    item=unit.id,
                )
            if all(levels):
                mixes[version] = tuple(sorted(levels, key=DIFFICULTY_ORDER.index))
        if len(set(mixes.values())) > 1:
            shown = "; ".join(f"version {v}: {', '.join(mix)}" for v, mix in sorted(mixes.items()))
            self.report(
                "quiz_group_balance", unit.doc.path,
                f"{unit.id}: the versions of the entry quiz differ in difficulty ({shown}) — one "
                "group would get an easier quiz. Give every version the same mix.",
                item=unit.id,
            )

        # --- topics: no guiding question tested twice; a version's items from different sessions
        tested: dict[str, str] = {}
        for item in items:
            for goal in item.data.get("guiding_questions") or []:
                if goal in tested:
                    self.report(
                        "quiz_topic_overlap", item.path,
                        f"{item.id} tests {goal}, which {tested[goal]} tests too. Each guiding "
                        "question appears once in the quiz, so no version repeats another's topic.",
                    )
                else:
                    tested[goal] = item.id
        for version, members in sorted(versions.items()):
            for index, first in enumerate(members):
                for second in members[index + 1:]:
                    shared = sorted(_sessions_of(first.data) & _sessions_of(second.data))
                    if shared:
                        self.report(
                            "quiz_topic_overlap", unit.doc.path,
                            f"{unit.id}: version {version} of the entry quiz takes {first.id} and "
                            f"{second.id} from the same study session ({', '.join(shared)}); a "
                            "version's items are on different topics — take them from different sessions.",
                            item=unit.id,
                        )

    def check_session_feasibility(self, session, goals: list) -> None:
        """`session_budget_feasibility` (D-020, D-038): the session's guiding questions' study
        times plus the overhead fit its budget, within the methodology's tolerance — arithmetic
        over numbers the teacher approved. Whether each number is honest is the critic's
        judgment, against the time constants as a yardstick (D-025); no time is derived here. A
        question with no `est_minutes` makes the session unverifiable, which is reported too."""
        home = self.course.methodology.get("home_study", {})
        budget = session.data.get("duration_minutes") or home.get("session_minutes")
        if not isinstance(budget, (int, float)):
            return
        tolerance = home.get("budget_tolerance_minutes", 0)
        tolerance = tolerance if isinstance(tolerance, (int, float)) else 0
        overhead = self.course.time_constants.get("session_overhead_minutes", 0)
        overhead = overhead if isinstance(overhead, (int, float)) else 0

        total = float(overhead)
        unknown: list[str] = []
        for goal in goals:
            if not isinstance(goal, dict):
                continue
            minutes = goal.get("est_minutes")
            if isinstance(minutes, (int, float)) and not isinstance(minutes, bool):
                total += minutes
            else:
                unknown.append(str(goal.get("id", "?")))

        if unknown:
            self.report(
                "session_budget_feasibility",
                session.path,
                f"{session.id}: {', '.join(unknown)} {'has' if len(unknown) == 1 else 'have'} no "
                f"`est_minutes`, so the {budget:g}-minute budget cannot be checked (the rest "
                f"come to ~{total:g} min with the overhead).",
                item=session.id,
            )
        elif total > budget + tolerance:
            self.report(
                "session_budget_feasibility",
                session.path,
                f"{session.id}: its guiding questions take ~{total:g} min with the "
                f"{overhead:g}-minute overhead, but the session is {budget:g} min"
                + (f" (tolerance {tolerance:g})" if tolerance else "")
                + ". Cut or move a question — do not shave the estimates.",
                item=session.id,
            )

    def check_in_class(self, unit: Unit, goal_ids: set[str], config: dict) -> None:
        doc = unit.in_class
        activities = doc.data.get("activities") or []

        expected_minutes = config.get("minutes")
        declared = doc.data.get("duration_minutes")
        tolerance = config.get("duration_tolerance_minutes", 5)

        if isinstance(expected_minutes, int) and declared != expected_minutes:
            self.report(
                "in_class_duration_match",
                doc.path,
                f"declares {declared} min; methodology expects {expected_minutes}.",
            )

        total = sum(
            a.get("duration_minutes", 0)
            for a in activities
            if isinstance(a, dict) and isinstance(a.get("duration_minutes"), (int, float))
        )
        if isinstance(declared, (int, float)) and abs(total - declared) > tolerance:
            self.report(
                "in_class_duration_match",
                doc.path,
                f"activities total {total} min but the session is {declared} min "
                f"(tolerance ±{tolerance}).",
            )

        count_range = config.get("activities") or {}
        low, high = count_range.get("min"), count_range.get("max")
        if isinstance(low, int) and isinstance(high, int) and not low <= len(activities) <= high:
            self.report(
                "activity_count",
                doc.path,
                f"{len(activities)} activities; methodology expects {low}-{high}.",
            )

        if config.get("require_opening_quiz"):
            first = activities[0] if activities else None
            if not isinstance(first, dict) or first.get("type") != "quiz":
                self.report(
                    "require_opening_quiz",
                    doc.path,
                    "the first activity must be a quiz — it is what makes the meeting "
                    "depend on the prework rather than restate it.",
                )

        # D-056: the quiz takes the minutes its settings give it.
        quiz_minutes = self.course.quiz_settings.get("minutes")
        quiz = next((a for a in activities if isinstance(a, dict) and a.get("type") == "quiz"), None)
        if _is_int(quiz_minutes) and quiz is not None and quiz.get("duration_minutes") != quiz_minutes:
            self.report(
                "quiz_minutes",
                doc.path,
                f"{quiz.get('id', '?')}, the entry quiz, takes {quiz.get('duration_minutes')} min; its "
                f"settings give it {quiz_minutes} (`in_class.quiz.minutes`).",
            )

        # D-028, D-031e: the time of activities that build on no guiding question, against the cap —
        # the course's `in_class.max_unmapped_minutes` over the methodology's.
        unmapped = [a for a in activities if isinstance(a, dict) and not a.get("guiding_questions")]
        unmapped_minutes = sum(a.get("duration_minutes") for a in unmapped
                               if isinstance(a.get("duration_minutes"), (int, float)))
        cap = self.course.max_unmapped_minutes
        if unmapped and unmapped_minutes > cap:
            self.report(
                "in_class_unmapped_time_cap",
                doc.path,
                f"{unit.id}-IC: {unmapped_minutes:g} min of the hour go to activities that build on no "
                f"guiding question ({', '.join(str(a.get('id', '?')) for a in unmapped)}); the cap is "
                f"{cap:g}. An hour made of them is a lecture again — build them on the week's guiding "
                "questions, or cut them. Only the teacher raises the cap "
                "(course.yaml `in_class: {max_unmapped_minutes: …}`).",
                item=f"{unit.id}-IC",
            )

        item_ids = {item.id for item in self.course.items}
        allowed = config.get("allowed_activity_types") or []
        for activity in activities:
            if not isinstance(activity, dict):
                continue
            activity_id = str(activity.get("id", "?"))

            if activity_id and not activity_id.startswith(f"{unit.id}-A"):
                self.report(
                    "id_consistency",
                    doc.path,
                    f"activity {activity_id!r} is not prefixed by its unit id {unit.id!r}.",
                )

            if allowed and activity.get("type") not in allowed:
                self.report(
                    "activity_type",
                    doc.path,
                    f"{activity_id}: type {activity.get('type')!r} is not allowed "
                    f"(allowed: {', '.join(allowed)}).",
                )

            # D-031a: the quiz's items are written before the hour, so an id that names no item was
            # invented.
            for item_id in activity.get("items") or []:
                if item_id not in item_ids:
                    self.report(
                        "activity_item_reference",
                        doc.path,
                        f"{activity_id} uses item {item_id!r}, which is not an assessment item in "
                        "this course (assessments/items/). Write the item first, or remove the id.",
                    )

            # One concern, three findings (D-028, D-037): naming a guiding question that does
            # not exist is broken data; naming one from another unit, or naming none, is a
            # departure the teacher may have meant.
            referenced = activity.get("guiding_questions") or []
            if not referenced:
                self.report(
                    "activity_without_guiding_question",
                    doc.path,
                    f"{activity_id} references no guiding question. Most activities should "
                    "build on the home study, or the hour drifts back into a lecture.",
                )
            for goal_id in referenced:
                if goal_id in goal_ids:
                    continue
                if goal_id in self.course_goal_ids:
                    self.report(
                        "activity_references_other_unit",
                        doc.path,
                        f"{activity_id} references {goal_id!r}, a guiding question of another "
                        f"unit rather than {unit.id}.",
                    )
                else:
                    self.report(
                        "activity_references_guiding_question",
                        doc.path,
                        f"{activity_id} references {goal_id!r}, which is not a guiding "
                        "question anywhere in this course.",
                    )

    def check_items(self) -> None:
        all_goal_ids = self.course_goal_ids
        unit_ids = {unit.id for unit in self.course.units}

        for item in self.course.items:
            if item.data.get("unit") not in unit_ids:
                self.report(
                    "item_reference",
                    item.path,
                    f"{item.id} belongs to unit {item.data.get('unit')!r}, which does not exist.",
                )
            for goal_id in item.data.get("guiding_questions") or []:
                if goal_id not in all_goal_ids:
                    self.report(
                        "item_reference",
                        item.path,
                        f"{item.id} tests {goal_id!r}, which is not a guiding question "
                        "anywhere in this course.",
                    )
            # D-038: an open item's rubric is pedagogy, not shape — a homework item's is in its
            # answers file and checked there (HW-D35), so only the other items are read here.
            if item.data.get("format") == "open" and not item.data.get("rubric") \
                    and not _homework_only(item.data):
                self.report(
                    "open_item_without_rubric",
                    item.path,
                    f"{item.id} is an open item with no `rubric`, so two people marking it would "
                    "not mark it alike. Add criteria that are observable properties of an answer.",
                )
            # Likewise its key: a homework item's file may not mark a choice correct (HW-D35).
            choices = item.data.get("choices") or []
            if choices and not _homework_only(item.data) \
                    and not any(c.get("correct") for c in choices if isinstance(c, dict)):
                self.report(
                    "item_no_correct_choice",
                    item.path,
                    f"{item.id} has no choice marked correct.",
                )
            marked = [str(c.get("label")) for c in choices if isinstance(c, dict) and c.get("correct")]
            if item.data.get("format") == "multiple-choice" and not _homework_only(item.data) \
                    and len(marked) > 1:
                self.report(
                    "multiple_choice_one_correct",
                    item.path,
                    f"{item.id} is multiple-choice but marks {len(marked)} choices correct "
                    f"({', '.join(marked)}); a multiple-choice item has one. If several are right, it "
                    "is `multiple-select`.",
                )

    def check_assessment_coverage(self) -> None:
        assessed = {
            goal_id
            for item in self.course.items
            for goal_id in (item.data.get("guiding_questions") or [])
        }
        for unit in self.course.units:
            for session in unit.sessions:
                for goal in session.data.get("goals") or []:
                    if not isinstance(goal, dict):
                        continue
                    goal_id = str(goal.get("id"))
                    if goal_id not in assessed:
                        self.report(
                            "guiding_question_assessed",
                            session.path,
                            f"{goal_id} is not tested by any assessment item.",
                        )


    # -- materials (D-035) ---------------------------------------------------

    def _manifest(self) -> list | None:
        """The materials manifest, or None if there is none — or if it cannot be read, which
        is reported once, as an integrity error (an unreadable file)."""
        if hasattr(self, "_manifest_cache"):
            return self._manifest_cache
        from .ingest.manifest import ManifestError, load  # noqa: PLC0415

        path = self.course.root / "materials" / "manifest.yaml"
        self._manifest_cache = None
        if path.is_file():
            try:
                self._manifest_cache = load(self.course.root)
            except ManifestError as exc:
                self.report("schema", path, f"cannot be read: {exc}")
        return self._manifest_cache

    def check_materials(self) -> None:
        self.check_course_gitignore()
        self.check_material_locators()
        self.check_locators_in_text()
        self.check_instructor_material()
        self.check_materials_ingested()
        self.check_private_material_committed()

    def _cited(self, table: dict[str, tuple[tuple[str, ...], ...]]) -> list[tuple[object, str, str | None]]:
        """Every material locator in the fields `table` names: (document, material id, anchor)."""
        documents: list[tuple[str, object]] = []
        for unit in self.course.units:
            documents += [("session", s) for s in unit.sessions]
            if unit.in_class is not None:
                documents.append(("in-class", unit.in_class))
            if unit.companion is not None:
                documents.append(("companion", unit.companion))
        return [
            (doc, match.group(1), match.group(2))
            for kind, doc in documents
            for field_path in table.get(kind, ())
            for value in _reach(doc.data, field_path)
            if isinstance(value, str)
            for match in LOCATOR.finditer(value)
        ]

    def check_material_locators(self) -> None:
        """Every `M<NNNN>` / `M<NNNN>#anchor` names a material that exists and, if it names an
        anchor, a heading that exists in that material's ingested file (D-035). Integrity: a
        fabricated "slide 18" of a 12-slide deck is a reference to something that does not exist.
        It proves the place exists — not that the answer is there; that is the critic's job.

        A private material's committed file is its index (D-040), which has every anchor of the
        full text — so its locators resolve on every clone, with or without the book."""
        for doc, material_id, anchor in self._cited(LOCATOR_FIELDS):
            problem = self._locator_problem(material_id, anchor)
            if problem:
                locator = material_id + (f"#{anchor}" if anchor else "")
                self.report("material_locator_resolves", doc.path, f"cites {locator}, but {problem}")

    def check_locators_in_text(self) -> None:
        """`material_locator_in_text` (D-040): the same check over `M<NNNN>#anchor` in the Markdown
        bodies of the course's own files. A warning, not an error, though it names something that
        does not exist: front matter is data tools act on; prose is read by people, and may be a
        dated snapshot. Only fully qualified locators with an anchor are read — a bare `M0007` in
        prose may be anything, and the shorthand `#page-39` cannot be told from an ordinary
        Markdown link. HTML comments (a template's instructions) are skipped. A consistency rule."""
        bodies: list[tuple[Path, str]] = [(doc.path, doc.body) for doc in self.course.documents()]
        for relative in PROSE_FILES:
            path = self.course.root / relative
            if not path.is_file():
                continue
            try:
                bodies.append((path, _body(path.read_text(encoding="utf-8"))))
            except (OSError, UnicodeDecodeError):
                continue
        for path, body in bodies:
            seen: set[str] = set()
            for match in LOCATOR.finditer(_HTML_COMMENT.sub("", body or "")):
                material_id, anchor = match.group(1), match.group(2)
                if not anchor or match.group(0) in seen:
                    continue
                seen.add(match.group(0))
                problem = self._locator_problem(material_id, anchor)
                if problem:
                    self.report("material_locator_in_text", path,
                                f"the text cites {match.group(0)}, but {problem}")

        # The syllabus's unit map (D-044): its `evidence` is front matter, but nothing about the
        # syllabus's content is an error (D-043) — so an invented locator behind a unit's plan is
        # reported here, at this rule's severity, before `/class-kit:plan-unit` follows it.
        syllabus = self.course.syllabus
        if syllabus is not None:
            for entry in syllabus.data.get("unit_map") or []:
                if not isinstance(entry, dict):
                    continue
                for value in entry.get("evidence") or []:
                    for match in LOCATOR.finditer(value if isinstance(value, str) else ""):
                        problem = self._locator_problem(match.group(1), match.group(2))
                        if problem:
                            self.report("material_locator_in_text", syllabus.path,
                                        f"the unit map's evidence for unit {entry.get('number')} "
                                        f"cites {match.group(0)}, but {problem}")

    def _locator_problem(self, material_id: str, anchor: str | None) -> str | None:
        """Why `material_id` / `material_id#anchor` does not resolve — or None when it does. The
        one definition both locator rules share. It proves the place exists, not that the answer
        is there; that is the critic's job. A private material's committed file is its index
        (D-040), which has every anchor of the full text, so its locators resolve on every clone."""
        from .ingest import extract, ingested_file  # noqa: PLC0415

        manifest = self._manifest()
        if not hasattr(self, "_materials"):
            self._materials = {str(r.get("id")): r for r in (manifest or []) if isinstance(r, dict)}
            self._anchors: dict[str, list[str] | None] = {}
        record = self._materials.get(material_id)
        if manifest is None:
            return "no materials have been ingested (there is no materials/manifest.yaml). Run /class-kit:ingest."
        if record is None:
            return f"{material_id} is not in materials/manifest.yaml."
        if record.get("merged_into"):
            return (f"{material_id} was merged into {record['merged_into']}; cite "
                    f"{record['merged_into']} instead (its anchors may differ).")
        if record.get("removed_at"):
            return f"the source of {material_id} was removed (marked {record['removed_at']})."
        if not anchor:
            return None
        if record.get("status") not in ("ingested", "no-text"):
            return (f"{material_id} is a {record.get('status')} material, which has no "
                    f"anchors; cite {material_id} alone (a timestamp goes in the note).")
        if material_id not in self._anchors:
            path = ingested_file(self.course.root, material_id)
            try:
                self._anchors[material_id] = extract.anchors(_body(path.read_text(encoding="utf-8"))) if path else None
            except (OSError, UnicodeDecodeError):
                self._anchors[material_id] = None
        known = self._anchors[material_id]
        if known is None:
            return f"the ingested file of {material_id} is missing or unreadable. Run /class-kit:ingest."
        if anchor.rstrip("-") not in known:
            return f"{material_id} has no anchor {anchor!r} ({_summarize(known)})."
        return None

    def check_instructor_material(self) -> None:
        """A student-facing place (STUDENT_FACING_FIELDS) cites a material whose `audience` is
        `instructor` — a solutions manual in a study path (D-040). Advisory, high priority: the
        teacher may mean it, and nothing reaches a student until it is published; the hard
        guarantee is the exporters' refusal. A consistency rule."""
        cited = self._cited(STUDENT_FACING_FIELDS)
        if not cited:
            return
        materials = {str(r.get("id")): r for r in (self._manifest() or []) if isinstance(r, dict)}
        for doc, material_id, anchor in cited:
            record = materials.get(material_id)
            if record is None or record.get("audience") != "instructor":
                continue
            locator = material_id + (f"#{anchor}" if anchor else "")
            self.report(
                "instructor_material_cited",
                doc.path,
                f"cites {locator} where students are pointed (a study path or a guiding "
                f"question's answer), but {material_id} ({record.get('title')}) is "
                "for instructors only (audience: instructor) — students would be pointed at it. "
                "Cite it from the in-class plan instead; or, if students may see it, "
                f"`classkit material set {material_id} --audience student`.",
            )

    def check_course_gitignore(self) -> None:
        """`course/.gitignore` is absent, or does not list `materials/source/private/` and
        `materials/private-text/` (D-041). Committed state, the same on every clone — so it
        catches the clone that never received the file. It reads the file, so it cannot see one
        present here but never committed; `classkit doctor`, which asks git, catches that. A
        consistency rule."""
        path = self.course.root / ".gitignore"
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            self.report(
                "course_gitignore_missing", path,
                "the course has no .gitignore, so nothing keeps private material "
                "(materials/source/private/, materials/private-text/) out of git. Re-run "
                "`classkit scaffold course --code CODE --title TITLE` — it only creates what is missing.",
            )
            return
        except (OSError, UnicodeDecodeError):
            text = ""
        listed = {line.strip().lstrip("/").rstrip("/") for line in text.splitlines()
                  if line.strip() and not line.lstrip().startswith("#")}
        required = GITIGNORE_REQUIRED + ((ANSWERS_IGNORED,) if self.course.has_homework() else ())
        missing = [p for p in required if p.rstrip("/") not in listed]
        if missing:
            self.report(
                "course_gitignore_missing", path,
                f"course/.gitignore does not list {' or '.join(missing)}, so private material "
                f"there would be committed. Add the line{'s' if len(missing) > 1 else ''} "
                f"{', '.join(f'`{m}`' for m in missing)}.",
            )

    def check_private_material_committed(self) -> None:
        """Git tracks a file under `materials/source/private/` or `materials/private-text/`
        (D-040): it is in the repository's history, and the .gitignore did not stop it — it was
        added before, or forced. Detecting is the framework's; cleaning history is the
        teacher's. Asks git, so every clone gets the same answer; outside a git repository, or
        without git, it is skipped silently (`classkit doctor` says why). A consistency rule."""
        try:
            result = subprocess.run(
                ["git", "ls-files", "-z", "--", *PRIVATE_PATHSPECS],
                cwd=self.course.root, capture_output=True, check=False,
            )
        except OSError:
            return
        if result.returncode != 0:
            return  # not a git repository
        tracked = [p for p in result.stdout.decode("utf-8", "replace").split("\0") if p]
        if not tracked:
            return
        shown = ", ".join(tracked[:5]) + (f", and {len(tracked) - 5} more" if len(tracked) > 5 else "")
        self.report(
            "private_material_committed",
            self.course.root / "materials" / "manifest.yaml",
            f"git tracks {len(tracked)} private file(s): {shown}. They are in the repository's "
            "history, so anyone with the repo has them. `git rm --cached PATH` stops tracking a "
            "file from the next commit; removing it from history (e.g. git filter-repo) is your "
            "decision. Run `classkit doctor` to check that course/.gitignore covers private/.",
        )

    def check_materials_ingested(self) -> None:
        """A source file that is new, changed, moved or gone since the last ingest — the
        manifest, and so every locator check, is out of date. Advisory: the teacher may be
        mid-way through adding material.

        Ignores `source/private/` (D-040): what is there differs per machine, and `validate`
        must give the same answer on every clone. `classkit doctor` reports it."""
        from .ingest import core, links  # noqa: PLC0415
        from .ingest.manifest import ManifestError, load  # noqa: PLC0415

        try:
            records = load(self.course.root)
        except ManifestError:
            return  # already reported as unreadable
        files = core.scan(self.course.root)
        listed = links.read(self.course.root / "materials" / "source")
        _state, plan = core.reconcile(self.course.root, [r for r in records if isinstance(r, dict)],
                                      files, listed, local=False)
        outstanding = plan.outstanding()
        if not outstanding:
            return
        shown = "; ".join(outstanding[:5]) + (f"; and {len(outstanding) - 5} more" if len(outstanding) > 5 else "")
        self.report(
            "materials_not_ingested",
            self.course.root / "materials" / "manifest.yaml",
            f"{len(outstanding)} change(s) in materials/source/ since the last ingest — {shown}."
            + (" Run /class-kit:ingest (or `classkit ingest`)." if plan.needs_ingest() else ""),
        )


def _usage(data: dict) -> list:
    usage = data.get("usage")
    return usage if isinstance(usage, list) else [usage] if usage else []


DIFFICULTY_ORDER = ["easy", "medium", "hard"]


def _question_problem(question: dict) -> str | None:
    """Why the page cannot check a question on a companion's video — or None (D-057)."""
    if question.get("format") == "multiple-choice":
        choices = [c for c in (question.get("choices") or []) if isinstance(c, dict)]
        if len(choices) < 2:
            return "a multiple-choice question needs at least two `choices`."
        correct = sum(1 for c in choices if c.get("correct") is True)
        if correct != 1:
            return f"it marks {correct} choices correct; the page checks one (`correct: true`)."
    elif question.get("format") == "numeric":
        answer = question.get("answer")
        if not isinstance(answer, (int, float)) or isinstance(answer, bool):
            return "a numeric question needs its `answer`, a number."
    return None


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _sessions_of(data: dict) -> set[str]:
    """The study sessions an item's guiding questions belong to: `U01-S02` for `U01-S02-G3`."""
    return {str(goal).rsplit("-G", 1)[0] for goal in data.get("guiding_questions") or []
            if "-G" in str(goal)}


def _is_quiz_item(data: dict) -> bool:
    """An entry-quiz item: its `usage` includes `in-class-quiz`."""
    return "in-class-quiz" in _usage(data)


def _homework_only(data: dict) -> bool:
    """A homework item — `usage` includes `homework` and not `in-class-quiz` — keeps its answers out
    of git, in `assessments/answers/` (HW-D35); the schema uses the same test."""
    usage = _usage(data)
    return "homework" in usage and "in-class-quiz" not in usage


def _body(text: str) -> str:
    """An ingested file's body — anchors are its headings, never its front matter."""
    from .frontmatter import FrontMatterError, parse  # noqa: PLC0415

    try:
        return parse(text)[1]
    except FrontMatterError:
        return text  # a hand edit that dropped the front matter still has its headings


def _summarize(anchors: list[str]) -> str:
    """What anchors a material does have, briefly: 'slide-1 … slide-12', or the first few."""
    if not anchors:
        return "it has no anchors"
    for prefix in ("slide", "page"):
        numbered = [a for a in anchors if re.fullmatch(rf"{prefix}-\d+", a)]
        if numbered and len(numbered) == len(anchors):
            return f"it has {numbered[0]} … {numbered[-1]}"
    head = ", ".join(anchors[:6])
    return f"it has {head}" + (f", … ({len(anchors)} in all)" if len(anchors) > 6 else "")


def validate(course: Course, framework_root: Path) -> list[Finding]:
    return Validator(course, framework_root).run()
