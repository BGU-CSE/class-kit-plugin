"""Scaffold → validate round-trip.

The framework ships no example course (D-015), so these tests build a throwaway one
with the scaffold itself and assert against it. That keeps a CI signal without putting
course content in the framework tree, and has the side benefit of testing the templates:
if a template drifts out of line with a schema or a methodology, a fresh scaffold stops
validating clean and these tests fail.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from classkit.cli import main
from classkit.model import load_course
from classkit.scaffold import scaffold_course, scaffold_item, scaffold_unit
from classkit.validate import DEFAULT_SEVERITY, Validator, validate

FRAMEWORK_ROOT = Path(__file__).resolve().parents[1] / "plugin"


@pytest.fixture
def course_root(tmp_path: Path) -> Path:
    root = tmp_path / "course"
    scaffold_course(
        root,
        FRAMEWORK_ROOT,
        code="TEST-101",
        title="Test Course",
        institution="Test University",
        instructor="Test Instructor",
        units=13,
        methodology="question-driven-25",
    )
    scaffold_unit(root, FRAMEWORK_ROOT, 1, "First Unit")
    return root


def findings(course_root: Path):
    return validate(load_course(course_root, FRAMEWORK_ROOT), FRAMEWORK_ROOT)


def errors(course_root: Path) -> list:
    return [f for f in findings(course_root) if f.level == "error"]


def codes(course_root: Path) -> set[str]:
    return {f.code for f in errors(course_root)}


def in_class(course_root: Path) -> Path:
    return next(course_root.glob("units/01-*/in-class.md"))


def session(course_root: Path, number: int) -> Path:
    return next(course_root.glob(f"units/01-*/sessions/{number:02d}.md"))


def item(course_root: Path, number: int) -> Path:
    return course_root / "assessments" / "items" / f"U01-I{number:02d}.md"


def syllabus(course_root: Path) -> Path:
    return course_root / "syllabus" / "syllabus.md"


def warnings(course_root: Path, code: str) -> list:
    return [f for f in findings(course_root) if f.code == code and f.level == "warn"]


def levels(course_root: Path, code: str) -> set[str]:
    """The severities at which `code` fired — empty if it did not fire."""
    return {f.level for f in findings(course_root) if f.code == code}


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, f"fixture drifted: {old!r} not found in {path.name}"
    path.write_text(text.replace(old, new), encoding="utf-8")


# -- the scaffold produces something valid ---------------------------------

def test_fresh_scaffold_has_no_errors(course_root: Path):
    assert errors(course_root) == []


def test_scaffold_creates_the_expected_shape(course_root: Path):
    unit_dir = next(course_root.glob("units/01-*"))
    assert (unit_dir / "unit.md").is_file()
    assert (unit_dir / "in-class.md").is_file()
    assert len(list((unit_dir / "sessions").glob("*.md"))) == 4  # sessions_per_unit


def test_scaffold_never_overwrites(course_root: Path):
    target = in_class(course_root)
    target.write_text("EDITED BY THE TEACHER", encoding="utf-8")

    result = scaffold_unit(course_root, FRAMEWORK_ROOT, 1, "First Unit")

    assert target.read_text(encoding="utf-8") == "EDITED BY THE TEACHER"
    assert result.created == []
    assert target in result.skipped


def test_scaffold_fills_in_only_what_is_missing(course_root: Path):
    session(course_root, 3).unlink()

    result = scaffold_unit(course_root, FRAMEWORK_ROOT, 1, "First Unit")

    assert [p.name for p in result.created] == ["03.md"]
    assert len(result.skipped) == 5


# -- scaffold course: private/, instructors, language, a .gitignore git ignores ----------

def new_course(tmp_path: Path, *extra: str) -> tuple[int, Path]:
    root = tmp_path / "fresh"
    code = main(["scaffold", "course", "--code", "T-1", "--title", "T", "--path", str(root), *extra])
    return code, root


def test_scaffold_course_creates_the_private_folder_and_says_what_it_is_for(tmp_path: Path, capsys):
    code, root = new_course(tmp_path)
    assert code == 0
    assert (root / "materials" / "source" / "private").is_dir()
    out = capsys.readouterr().out
    assert "materials/source/private/.gitkeep" in out
    assert "in materials/source/private/ — it is gitignored" in out


def test_scaffold_course_writes_a_gitattributes_that_keeps_lf(tmp_path: Path):
    code, root = new_course(tmp_path)
    assert code == 0
    assert "* text=auto eol=lf" in (root / ".gitattributes").read_text(encoding="utf-8").splitlines()


def test_a_rerun_leaves_the_teachers_gitattributes_untouched(tmp_path: Path):
    _, root = new_course(tmp_path)
    mine = b"* text=auto eol=lf\n*.pdf binary\n"
    (root / ".gitattributes").write_bytes(mine)
    code, _ = new_course(tmp_path)
    assert code == 0
    assert (root / ".gitattributes").read_bytes() == mine


def test_no_instructor_is_an_empty_list(tmp_path: Path):
    import yaml

    _, root = new_course(tmp_path)
    assert yaml.safe_load((root / "course.yaml").read_text(encoding="utf-8"))["instructors"] == []
    assert [f for f in validate(load_course(root, FRAMEWORK_ROOT), FRAMEWORK_ROOT) if f.level == "error"] == []


def test_an_instructor_is_listed(tmp_path: Path):
    import yaml

    _, root = new_course(tmp_path, "--instructor", 'Chen "C." Avin')
    assert yaml.safe_load((root / "course.yaml").read_text(encoding="utf-8"))["instructors"] == ['Chen "C." Avin']


def test_the_course_language_is_english_with_a_comment_and_no_option(tmp_path: Path):
    """D-001: English only for now; no scaffold option invites a language nothing supports (D-048)."""
    import yaml

    _, root = new_course(tmp_path)
    text = (root / "course.yaml").read_text(encoding="utf-8")
    assert yaml.safe_load(text)["language"] == "en"
    assert "The language the agents write course content in" in text
    with pytest.raises(SystemExit):
        new_course(tmp_path / "other", "--language", "he")


def test_scaffold_course_warns_when_git_ignores_its_gitignore(tmp_path: Path, capsys):
    import shutil
    import subprocess

    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    excludes = tmp_path / "global-excludes"
    excludes.write_text(".gitignore\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "core.excludesFile", str(excludes)], cwd=tmp_path, check=True)

    new_course(tmp_path)
    out = capsys.readouterr().out
    assert "WARNING: course/.gitignore is itself ignored by git" in out
    assert "fix: git add -f course/.gitignore" in out


def test_scaffold_course_does_not_warn_without_reason(tmp_path: Path, capsys):
    new_course(tmp_path)
    assert "WARNING" not in capsys.readouterr().out


# -- the syllabus, the course-level top layer (D-021) -----------------------

def test_scaffold_creates_a_syllabus(course_root: Path):
    assert syllabus(course_root).is_file()


def test_the_scaffolded_syllabus_declares_course_outcomes(course_root: Path):
    course = load_course(course_root, FRAMEWORK_ROOT)

    assert course.syllabus is not None
    assert [o["id"] for o in course.outcomes] == ["CO1", "CO2"]


def test_scaffold_does_not_overwrite_an_authored_syllabus(course_root: Path):
    written_by_hand = "---\ngoal: \"Mine\"\noutcomes: [{id: CO1, statement: \"Mine\"}]\n---\n"
    syllabus(course_root).write_text(written_by_hand, encoding="utf-8")

    scaffold_course(
        course_root,
        FRAMEWORK_ROOT,
        code="TEST-101",
        title="Test Course",
        institution="Test University",
        instructor="Test Instructor",
        units=13,
        methodology="question-driven-25",
    )

    assert syllabus(course_root).read_text(encoding="utf-8") == written_by_hand


def test_a_syllabus_outcome_with_a_malformed_id_fails_the_schema(course_root: Path):
    edit(syllabus(course_root), "  - id: CO1", "  - id: OUTCOME-1")
    assert "schema" in codes(course_root)


def test_a_syllabus_without_outcomes_fails_the_schema(course_root: Path):
    path = syllabus(course_root)
    text = path.read_text(encoding="utf-8")
    head, _, rest = text.partition("outcomes:")
    path.write_text(head + "outcomes: []\n---" + rest.partition("---")[2], encoding="utf-8")

    assert "schema" in codes(course_root)


# -- workload is optional, and its absence is a standing warning (D-031d) ---

def test_a_scaffolded_syllabus_has_no_workload_yet(course_root: Path):
    """Optional so a teacher can draft and validate before credits are settled — but the
    absence must be visible, so it warns rather than passing in silence."""
    assert warnings(course_root, "syllabus_workload_missing")
    assert "syllabus_workload_missing" not in codes(course_root)


def test_declaring_a_workload_silences_the_warning(course_root: Path):
    edit(
        syllabus(course_root),
        "# workload:\n#   credits: 5\n#   credit_system: \"ECTS\"\n#   total_hours: 150",
        "workload:\n  credits: 5\n  credit_system: \"ECTS\"\n  total_hours: 150",
    )

    assert warnings(course_root, "syllabus_workload_missing") == []
    assert errors(course_root) == []


def test_a_workload_missing_its_credit_system_fails_the_schema(course_root: Path):
    edit(
        syllabus(course_root),
        "# workload:\n#   credits: 5\n#   credit_system: \"ECTS\"\n#   total_hours: 150",
        "workload:\n  credits: 5",
    )

    assert "schema" in codes(course_root)


def test_a_deleted_syllabus_is_reported_not_ignored(course_root: Path):
    syllabus(course_root).unlink()

    assert warnings(course_root, "syllabus_workload_missing")


# -- integrity: a reference to something that does not exist is an error (D-037) --

def test_activity_referencing_a_guiding_question_that_exists_nowhere(course_root: Path):
    edit(in_class(course_root), "[U01-S03-G1]", "[U01-S09-G7]")
    assert levels(course_root, "activity_references_guiding_question") == {"error"}


def test_goal_pointing_at_a_nonexistent_objective(course_root: Path):
    edit(session(course_root, 2), "objectives: [U01-O2]", "objectives: [U01-O9]")
    assert levels(course_root, "goal_maps_to_objective") == {"error"}


def test_item_testing_a_guiding_question_that_exists_nowhere(course_root: Path):
    scaffold_item(course_root, FRAMEWORK_ROOT, "U01")
    edit(item(course_root, 1), "guiding_questions: [U01-S01-G1]", "guiding_questions: [U01-S09-G1]")
    assert levels(course_root, "item_reference") == {"error"}


def test_item_belonging_to_a_unit_that_does_not_exist(course_root: Path):
    scaffold_item(course_root, FRAMEWORK_ROOT, "U01")
    edit(item(course_root, 1), "unit: U01", "unit: U07")
    assert levels(course_root, "item_reference") == {"error"}


# -- advisory: absent or unconventional is a warning, never an error (D-037) ---

def test_activity_referencing_nothing_warns(course_root: Path):
    edit(in_class(course_root), "guiding_questions: [U01-S03-G1]", "guiding_questions: []")
    assert levels(course_root, "activity_without_guiding_question") == {"warn"}
    assert errors(course_root) == []


def test_activity_with_no_guiding_questions_key_passes_the_schema(course_root: Path):
    """Presence is pedagogy, not shape: the schema must not turn this advice into an error."""
    edit(in_class(course_root), "    guiding_questions: [U01-S03-G1]\n", "")
    assert levels(course_root, "activity_without_guiding_question") == {"warn"}
    assert errors(course_root) == []


def test_activity_referencing_another_units_guiding_question_warns(course_root: Path):
    scaffold_unit(course_root, FRAMEWORK_ROOT, 2, "Second Unit")
    edit(in_class(course_root), "[U01-S03-G1]", "[U02-S03-G1]")
    assert levels(course_root, "activity_references_other_unit") == {"warn"}
    assert "activity_references_guiding_question" not in codes(course_root)


def test_item_with_no_correct_choice_warns(course_root: Path):
    scaffold_item(course_root, FRAMEWORK_ROOT, "U01")
    edit(item(course_root, 1), "correct: true", "correct: false")
    assert levels(course_root, "item_no_correct_choice") == {"warn"}
    assert errors(course_root) == []


def test_session_that_cannot_be_done_in_time_warns(course_root: Path):
    edit(session(course_root, 2), "est_minutes: 7", "est_minutes: 40")
    assert levels(course_root, "session_budget_feasibility") == {"warn"}


def test_activities_overrunning_the_hour_warns(course_root: Path):
    edit(in_class(course_root), "duration_minutes: 13", "duration_minutes: 40")
    assert levels(course_root, "in_class_duration_match") == {"warn"}


def test_declared_hour_length_differing_from_the_methodology_warns(course_root: Path):
    edit(in_class(course_root), "duration_minutes: 50", "duration_minutes: 90")
    assert levels(course_root, "in_class_duration_match") == {"warn"}


def test_missing_entry_quiz_warns(course_root: Path):
    edit(in_class(course_root), "    type: quiz", "    type: discussion")
    assert levels(course_root, "require_opening_quiz") == {"warn"}


def test_too_few_activities_warns(course_root: Path):
    path = in_class(course_root)
    text = path.read_text(encoding="utf-8")
    head, _, _ = text.partition("  - id: U01-A3")
    path.write_text(head.rstrip() + "\n---\n", encoding="utf-8")
    assert levels(course_root, "activity_count") == {"warn"}


def test_activity_type_the_methodology_disallows_warns(course_root: Path):
    """The schema's enum still limits activity types to the known set; this checks the
    methodology's narrower `allowed_activity_types`, so a stricter methodology is needed."""
    course = load_course(course_root, FRAMEWORK_ROOT)
    course.methodology["in_class"]["allowed_activity_types"] = ["quiz", "discussion"]
    found = {f.level for f in validate(course, FRAMEWORK_ROOT) if f.code == "activity_type"}
    assert found == {"warn"}


def test_a_week_with_no_class_meeting_warns(course_root: Path):
    in_class(course_root).unlink()
    assert levels(course_root, "in_class_missing") == {"warn"}
    assert errors(course_root) == []


def test_objective_no_guiding_question_addresses_is_an_alert(course_root: Path):
    for number in range(1, 5):
        path = session(course_root, number)
        path.write_text(
            path.read_text(encoding="utf-8").replace("[U01-O2]", "[U01-O1]"), encoding="utf-8"
        )
    assert levels(course_root, "objective_coverage") == {"alert"}
    assert errors(course_root) == []


def test_wrong_number_of_sessions_warns(course_root: Path):
    session(course_root, 4).unlink()
    assert levels(course_root, "session_count") == {"warn"}


def test_wrong_number_of_goals_warns(course_root: Path):
    path = session(course_root, 1)
    text = path.read_text(encoding="utf-8")
    head, _, _ = text.partition("  - id: U01-S01-G2")
    path.write_text(head.rstrip() + "\n---\n", encoding="utf-8")
    assert levels(course_root, "goal_count") == {"warn"}


def test_goal_type_the_methodology_disallows_warns(course_root: Path):
    edit(session(course_root, 1), "type: question", "type: reading")
    assert levels(course_root, "goal_type") == {"warn"}


def test_unassessed_guiding_question_is_off_in_core_and_a_warning_when_a_course_turns_it_on(course_root: Path):
    """D-031c: a short entry quiz cannot test every guiding question, so question-driven-25 turns
    the rule off; a course may turn it on, and then it is a warning, never an error."""
    assert levels(course_root, "guiding_question_assessed") == set()
    set_rules(course_root, {"guiding_question_assessed": "warn"})
    assessed = [f for f in findings(course_root) if f.code == "guiding_question_assessed"]
    assert assessed, "expected unassessed guiding questions in a fresh scaffold"
    assert all(f.level == "warn" for f in assessed)


# -- the severity model itself (D-037) --------------------------------------

def test_every_default_severity_is_a_known_severity():
    assert set(DEFAULT_SEVERITY.values()) <= {"error", "alert", "warn", "off"}


def test_only_integrity_rules_default_to_error():
    """The mechanical line of D-037: only a rule that names something that does not exist
    may fail the build by default. A new rule defaulting to error must be added here
    deliberately, with a reason."""
    integrity = {
        "schema",
        "id_consistency",
        "goal_maps_to_objective",
        "outcome_reference",
        "activity_references_guiding_question",
        "item_reference",
        # D-031a: an activity's `items` names an assessment item that does not exist
        "activity_item_reference",
        # D-035: a locator to a slide, page or heading that does not exist in the material
        "material_locator_resolves",
        # D-057: a companion's part names a Guiding Question the unit does not have
        "companion_goal_reference",
        # Homework module (HW-D32): a homework, its plan, an item or a class names something
        # that does not exist — an item, a unit, a Guiding Question, a version, an entry quiz, a
        # tool, an item class, a guide file, an adapted item's original
        "homework_item_reference",
        "homework_unit_reference",
        "homework_plan_reference",
        "homework_version_reference",
        "homework_source_quiz_exists",
        "homework_tools_declared",
        "class_tools_declared",
        "item_class_declared",
        "item_class_guide_reference",
        "item_source_resolvable",
        "homework_defaults_class_reference",
        "homework_answers_reference",
        # HW-D32: an autograded code item with no reference solution or tests — its evaluation
        # strategy names something to run that does not exist
        "code_execution_reference_present",
    }
    defaults_to_error = {code for code, level in DEFAULT_SEVERITY.items() if level == "error"}
    assert defaults_to_error <= integrity


def test_the_methodology_uses_only_known_rules_and_severities():
    import yaml

    data = yaml.safe_load(
        (FRAMEWORK_ROOT / "methodologies" / "question-driven-25.yaml").read_text(encoding="utf-8")
    )
    for code, level in (data.get("rules") or {}).items():
        assert code in DEFAULT_SEVERITY, code
        assert level in {"error", "alert", "warn", "off"}


def test_alerts_are_reported_before_errors_and_warnings(course_root: Path):
    edit(in_class(course_root), "[U01-S03-G1]", "[U01-S09-G7]")  # an error
    for number in range(1, 5):  # an alert
        path = session(course_root, number)
        path.write_text(
            path.read_text(encoding="utf-8").replace("[U01-O2]", "[U01-O1]"), encoding="utf-8"
        )
    validator = Validator(load_course(course_root, FRAMEWORK_ROOT), FRAMEWORK_ROOT)
    validator.run()
    order = [f.level for f in validator.ordered()]

    assert order == sorted(order, key=["alert", "error", "warn"].index)
    assert order[0] == "alert"
    assert str(validator.ordered()[0]).startswith("ALERT")


def run_cli(course_root: Path, *args: str) -> int:
    return main(["validate", str(course_root), *args])


def test_validate_exits_zero_on_alerts_and_warnings(course_root: Path, capsys):
    for number in range(1, 5):
        path = session(course_root, number)
        path.write_text(
            path.read_text(encoding="utf-8").replace("[U01-O2]", "[U01-O1]"), encoding="utf-8"
        )
    assert run_cli(course_root) == 0
    out = capsys.readouterr().out
    assert "ALERT" in out
    assert "1 alert, 0 errors" in out
    assert "Test Course — 1 unit, 12 guiding questions, 0 assessment items" in out  # F-02


def test_validate_exits_one_on_an_error(course_root: Path):
    edit(in_class(course_root), "[U01-S03-G1]", "[U01-S09-G7]")
    assert run_cli(course_root) == 1


def test_strict_fails_on_alerts_and_warnings(course_root: Path):
    # A fresh scaffold has warnings (workload, unassessed questions, unit count).
    assert run_cli(course_root) == 0
    assert run_cli(course_root, "--strict") == 1


def test_a_rule_with_no_default_severity_is_a_programming_error(course_root: Path):
    validator = Validator(load_course(course_root, FRAMEWORK_ROOT), FRAMEWORK_ROOT)
    with pytest.raises(KeyError):
        validator.report("no_such_rule", course_root, "never registered")


# -- the teacher's last word: course.yaml `rules:` (D-037) ------------------

def set_rules(course_root: Path, rules: dict[str, str]) -> None:
    lines = "".join(f"  {code}: {level}\n" for code, level in rules.items())
    with (course_root / "course.yaml").open("a", encoding="utf-8") as handle:
        handle.write(f"\nrules:\n{lines}")


def test_course_rules_can_raise_a_warning_to_an_error(course_root: Path):
    session(course_root, 4).unlink()
    set_rules(course_root, {"session_count": "error"})
    assert levels(course_root, "session_count") == {"error"}


def test_course_rules_win_over_the_methodology(course_root: Path):
    # question-driven-25 sets guiding_question_assessed: off (D-031c)
    set_rules(course_root, {"guiding_question_assessed": "alert"})
    assert levels(course_root, "guiding_question_assessed") == {"alert"}


def test_course_rules_can_switch_a_rule_off(course_root: Path):
    assert levels(course_root, "unit_has_entry_quiz_items") == {"warn"}
    set_rules(course_root, {"unit_has_entry_quiz_items": "off"})
    assert levels(course_root, "unit_has_entry_quiz_items") == set()


def test_course_rules_can_switch_even_an_integrity_rule_off(course_root: Path):
    edit(in_class(course_root), "[U01-S03-G1]", "[U01-S09-G7]")
    set_rules(course_root, {"activity_references_guiding_question": "off"})
    assert errors(course_root) == []


def test_course_rules_with_an_unknown_severity_fail_the_schema(course_root: Path):
    set_rules(course_root, {"session_count": "fatal"})
    assert "schema" in codes(course_root)


def test_a_mistyped_rule_name_in_course_rules_warns(course_root: Path):
    set_rules(course_root, {"sesion_count": "off"})
    assert levels(course_root, "unknown_rule") == {"warn"}


# -- a single deliberate exception: `accepted:` (D-037) ---------------------

def accept(path: Path, rule: str, reason: str = "deliberate — the teacher's call") -> None:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), f"fixture drifted: {path.name} has no front matter"
    entry = f"accepted:\n  - rule: {rule}\n    reason: \"{reason}\"\n"
    path.write_text("---\n" + entry + text[len("---\n"):], encoding="utf-8")


def run_validator(course_root: Path) -> Validator:
    validator = Validator(load_course(course_root, FRAMEWORK_ROOT), FRAMEWORK_ROOT)
    validator.run()
    return validator


def test_accepted_suppresses_that_rule_for_that_file(course_root: Path):
    edit(session(course_root, 2), "est_minutes: 7", "est_minutes: 40")
    accept(session(course_root, 2), "session_budget_feasibility", "long session on purpose")

    validator = run_validator(course_root)

    assert not [f for f in validator.findings if f.code == "session_budget_feasibility"]
    assert [f.code for f in validator.suppressed] == ["session_budget_feasibility"]


def test_accepted_does_not_reach_other_files(course_root: Path):
    edit(session(course_root, 2), "est_minutes: 7", "est_minutes: 40")
    edit(session(course_root, 3), "est_minutes: 7", "est_minutes: 40")
    accept(session(course_root, 2), "session_budget_feasibility")

    still_reported = [
        f for f in findings(course_root) if f.code == "session_budget_feasibility"
    ]
    assert [Path(f.where).name for f in still_reported] == ["03.md"]


def test_accepted_does_not_reach_other_rules_in_the_same_file(course_root: Path):
    edit(session(course_root, 2), "est_minutes: 7", "est_minutes: 40")
    edit(session(course_root, 2), "type: question", "type: reading")
    accept(session(course_root, 2), "session_budget_feasibility")

    assert levels(course_root, "goal_type") == {"warn"}


def test_a_week_with_no_class_meeting_can_be_accepted_in_unit_md(course_root: Path):
    in_class(course_root).unlink()
    accept(next(course_root.glob("units/01-*/unit.md")), "in_class_missing", "holiday week")
    assert levels(course_root, "in_class_missing") == set()


def test_accepted_is_allowed_on_every_front_matter_artifact(course_root: Path):
    scaffold_item(course_root, FRAMEWORK_ROOT, "U01")
    for path in [
        syllabus(course_root),
        next(course_root.glob("units/01-*/unit.md")),
        session(course_root, 1),
        in_class(course_root),
        item(course_root, 1),
    ]:
        accept(path, "goal_count")

    assert "schema" not in codes(course_root)


def test_the_accepted_definition_is_identical_in_every_schema():
    """Five copies of one definition — this is what stops them drifting apart."""
    import json

    definitions = {
        name: json.loads((FRAMEWORK_ROOT / "schemas" / name).read_text(encoding="utf-8"))[
            "properties"
        ]["accepted"]
        for name in [
            "syllabus.schema.json",
            "unit.schema.json",
            "study-session.schema.json",
            "in-class-session.schema.json",
            "assessment-item.schema.json",
        ]
    }
    first = next(iter(definitions.values()))
    assert all(d == first for d in definitions.values())


def test_an_accepted_entry_without_a_reason_is_advice_not_a_schema_error(course_root: Path):
    """D-038: a missing reason is the teacher's call — it warns, and the entry still works."""
    path = session(course_root, 1)
    text = path.read_text(encoding="utf-8")
    path.write_text(
        "---\naccepted:\n  - rule: goal_count\n" + text[len("---\n"):], encoding="utf-8"
    )
    assert "schema" not in codes(course_root)
    assert levels(course_root, "accepted_without_reason") == {"warn"}


def test_an_empty_reason_counts_as_missing(course_root: Path):
    accept(session(course_root, 1), "goal_count", reason="  ")
    assert levels(course_root, "accepted_without_reason") == {"warn"}


def test_a_capitalised_rule_typo_is_advice_not_a_schema_error(course_root: Path):
    """D-038: every mistyped code is caught the same way — by `unknown_rule`, at warn."""
    accept(session(course_root, 1), "Goal_Count")
    assert "schema" not in codes(course_root)
    assert levels(course_root, "unknown_rule") == {"warn"}


def test_accepting_a_rule_that_does_not_exist_warns(course_root: Path):
    accept(session(course_root, 1), "sesion_budget")
    assert levels(course_root, "unknown_rule") == {"warn"}


def test_validate_counts_accepted_exceptions(course_root: Path, capsys):
    edit(session(course_root, 2), "est_minutes: 7", "est_minutes: 40")
    accept(session(course_root, 2), "session_budget_feasibility")
    accept(session(course_root, 3), "goal_type")  # nothing to suppress

    run_cli(course_root)
    out = capsys.readouterr().out

    assert "1 finding suppressed by 2 accepted exceptions in 2 files (1 no longer matches anything)" in out
    assert "(1 no longer matches anything)" in out
    assert "[session_budget_feasibility]" not in out


# -- objectives roll up to outcomes that exist (outcome_reference, D-037) ----

def unit_md(course_root: Path) -> Path:
    return next(course_root.glob("units/01-*/unit.md"))


def test_an_objective_naming_a_declared_outcome_is_fine(course_root: Path):
    # The scaffolded placeholders name CO1 only — every real syllabus has a CO1 (D-047).
    assert levels(course_root, "outcome_reference") == set()
    assert errors(course_root) == []


def test_an_objective_naming_an_undeclared_outcome_is_an_error(course_root: Path):
    edit(unit_md(course_root), "outcomes: [CO1]", "outcomes: [CO9]")
    assert levels(course_root, "outcome_reference") == {"error"}


def test_an_objective_naming_no_outcome_is_not_a_schema_error(course_root: Path):
    """Presence is advisory (D-037): `objective_maps_to_outcome`, below."""
    assert "schema" not in codes(course_root)


# -- objective_maps_to_outcome (alert, consistency; D-046) ----------------------

def test_an_objective_naming_no_outcome_is_an_alert(course_root: Path):
    text = unit_md(course_root).read_text(encoding="utf-8")
    unit_md(course_root).write_text(text.replace("    outcomes: [CO1]\n", "", 1), encoding="utf-8")
    found = [f for f in findings(course_root) if f.code == "objective_maps_to_outcome"]
    assert [f.level for f in found] == ["alert"]
    assert "U01-O1" in found[0].message and found[0].where.endswith("unit.md")
    # Not "attach an outcome" alone: the planning standard forbids the nearest one to silence it.
    assert "if no outcome fits, say so: add an outcome in the syllabus, or accept" in found[0].message
    assert errors(course_root) == []


def test_an_empty_outcomes_list_is_the_same_as_none(course_root: Path):
    text = unit_md(course_root).read_text(encoding="utf-8")
    head, _, tail = text.partition("-O2")
    unit_md(course_root).write_text(head + "-O2" + tail.replace("outcomes: [CO1]", "outcomes: []", 1),
                                    encoding="utf-8")
    found = [f for f in findings(course_root) if f.code == "objective_maps_to_outcome"]
    assert len(found) == 1 and "U01-O2" in found[0].message


def test_a_scaffolded_unit_raises_no_outcome_alert(course_root: Path):
    # Its placeholders name CO1 only — every real syllabus has one (D-047) — so the coverage
    # chain lands on a clean skeleton.
    assert levels(course_root, "objective_maps_to_outcome") == set()


def test_objective_maps_to_outcome_can_be_accepted_in_unit_md(course_root: Path):
    edit(unit_md(course_root), "    outcomes: [CO1]\n", "")
    edit(unit_md(course_root), "objectives:\n",
         "accepted:\n  - rule: objective_maps_to_outcome\n    reason: \"orientation week\"\nobjectives:\n")
    assert levels(course_root, "objective_maps_to_outcome") == set()


# -- unit_map_mismatch (warn, consistency; D-046) ---------------------------------

def with_unit_map(course_root: Path, *entries: tuple[int, str], units: int | None = None) -> None:
    """Give the scaffolded syllabus a unit map (and, optionally, set course.yaml's `units`)."""
    lines = "".join(f'  - number: {n}\n    title: "{t}"\n' for n, t in entries)
    edit(syllabus(course_root), 'goal: "TODO"\n', f'goal: "TODO"\nunit_map:\n{lines}')
    if units is not None:
        edit(course_root / "course.yaml", "units: 13", f"units: {units}")


def mismatches(course_root: Path) -> list:
    return [f for f in findings(course_root) if f.code == "unit_map_mismatch"]


def test_a_syllabus_without_a_unit_map_has_nothing_to_disagree_with(course_root: Path):
    assert mismatches(course_root) == []


def test_a_unit_matching_its_map_entry_is_fine_and_entries_without_units_are_not_started(course_root: Path):
    with_unit_map(course_root, (1, "first   unit"), (2, "Heaps"), (3, "Graphs"), units=3)
    assert mismatches(course_root) == []  # case and spacing are not a difference


def test_a_title_differing_from_the_map_warns_against_unit_md(course_root: Path):
    with_unit_map(course_root, (1, "Asymptotic analysis"), (2, "Heaps"), units=2)
    found = mismatches(course_root)
    assert [f.level for f in found] == ["warn"]
    assert "Asymptotic analysis" in found[0].message and found[0].where.endswith("unit.md")


def test_a_unit_not_on_the_map_warns(course_root: Path):
    with_unit_map(course_root, (1, "First Unit"), (2, "Heaps"), units=2)
    scaffold_unit(course_root, FRAMEWORK_ROOT, 4, "Extra")
    found = mismatches(course_root)
    assert len(found) == 1 and "unit 4 is not on" in found[0].message


def test_a_map_whose_length_differs_from_course_yaml_warns_against_the_syllabus(course_root: Path):
    with_unit_map(course_root, (1, "First Unit"), (2, "Heaps"))  # course.yaml says 13
    found = mismatches(course_root)
    assert [f.level for f in found] == ["warn"]
    assert "2 units; course.yaml declares 13" in found[0].message
    assert found[0].where.endswith("syllabus.md")


def test_a_bare_yaml_off_in_rules_means_off(course_root: Path):
    """YAML 1.1 reads an unquoted `off` as boolean false; it must still mean severity off."""
    with (course_root / "course.yaml").open("a", encoding="utf-8") as handle:
        handle.write("\nrules:\n  unit_has_entry_quiz_items: off\n")
    assert "schema" not in codes(course_root)
    assert levels(course_root, "unit_has_entry_quiz_items") == set()


# -- materials: locators resolve, sources are ingested (D-035) ----------------

def ingest_a_deck(course_root: Path, slides: int = 3) -> None:
    """Put a small generated deck in materials/source/ and ingest it — it becomes M0001."""
    from materials_fixtures import make_pptx

    from classkit import ingest

    make_pptx(
        course_root / "materials" / "source" / "lecture.pptx",
        [(f"Title {n}", f"Body {n}") for n in range(1, slides + 1)],
    )
    ingest.run(course_root, fetch=False)


def cite(course_root: Path, locator: str) -> None:
    """Point the first study path of session 1 at `locator`."""
    edit(session(course_root, 1), 'ref: "U01"', f'ref: "{locator}"')


def test_a_fresh_scaffold_has_no_materials_findings(course_root: Path):
    assert levels(course_root, "material_locator_resolves") == set()
    assert levels(course_root, "materials_not_ingested") == set()


def test_a_locator_to_an_existing_slide_resolves(course_root: Path):
    ingest_a_deck(course_root, slides=3)
    cite(course_root, "M0001#slide-3")
    assert levels(course_root, "material_locator_resolves") == set()
    assert errors(course_root) == []


def test_a_locator_to_a_missing_slide_is_an_error(course_root: Path):
    """The fabricated "slide 18" of a 3-slide deck — invariant 7 made partly mechanical."""
    ingest_a_deck(course_root, slides=3)
    cite(course_root, "M0001#slide-18")
    found = [f for f in findings(course_root) if f.code == "material_locator_resolves"]
    assert {f.level for f in found} == {"error"}
    assert "slide-1 … slide-3" in found[0].message


def test_a_locator_to_an_unknown_material_is_an_error(course_root: Path):
    ingest_a_deck(course_root)
    cite(course_root, "M0042")
    assert levels(course_root, "material_locator_resolves") == {"error"}


def test_a_locator_before_any_ingest_is_an_error(course_root: Path):
    cite(course_root, "M0001#slide-1")
    assert levels(course_root, "material_locator_resolves") == {"error"}


def test_a_locator_to_a_removed_source_is_an_error(course_root: Path):
    from classkit import ingest

    ingest_a_deck(course_root)
    (course_root / "materials" / "source" / "lecture.pptx").unlink()
    ingest.run(course_root, fetch=False)
    cite(course_root, "M0001#slide-1")
    assert levels(course_root, "material_locator_resolves") == {"error"}


def test_a_locator_in_an_activitys_materials_is_checked(course_root: Path):
    ingest_a_deck(course_root)
    text = in_class(course_root).read_text(encoding="utf-8")
    assert "  - id: U01-A1" in text, "fixture drifted: in-class template changed"
    first = text.index("  - id: U01-A1")
    end = text.index("\n", first)
    in_class(course_root).write_text(
        text[: end + 1] + "    materials: [\"M0001#slide-99\"]\n" + text[end + 1 :], encoding="utf-8"
    )
    assert levels(course_root, "material_locator_resolves") == {"error"}


def test_a_textbook_citation_is_not_a_locator(course_root: Path):
    """Un-ingested sources may still be cited by key (§8.2) — the rule only reads M-locators."""
    cite(course_root, "CLRS ch.6 pp.151-153")
    assert levels(course_root, "material_locator_resolves") == set()


def test_a_new_source_file_warns_until_ingested(course_root: Path):
    from classkit import ingest

    (course_root / "materials" / "source" / "notes.md").write_text("# Notes\n", encoding="utf-8")
    assert levels(course_root, "materials_not_ingested") == {"warn"}

    ingest.run(course_root, fetch=False)
    assert levels(course_root, "materials_not_ingested") == set()


def test_a_changed_source_file_warns(course_root: Path):
    from classkit import ingest

    notes = course_root / "materials" / "source" / "notes.md"
    notes.write_text("# Notes\n", encoding="utf-8")
    ingest.run(course_root, fetch=False)
    notes.write_text("# Notes, revised\n", encoding="utf-8")
    assert levels(course_root, "materials_not_ingested") == {"warn"}


def test_a_moved_source_file_warns_until_ingested(course_root: Path):
    from classkit import ingest

    notes = course_root / "materials" / "source" / "notes.md"
    notes.write_text("# Notes\n", encoding="utf-8")
    ingest.run(course_root, fetch=False)
    (course_root / "materials" / "source" / "week1").mkdir()
    notes.rename(course_root / "materials" / "source" / "week1" / "notes.md")
    assert levels(course_root, "materials_not_ingested") == {"warn"}

    ingest.run(course_root, fetch=False)
    assert levels(course_root, "materials_not_ingested") == set()


def test_a_removed_source_file_warns_until_ingested(course_root: Path):
    from classkit import ingest

    notes = course_root / "materials" / "source" / "notes.md"
    notes.write_text("# Notes\n", encoding="utf-8")
    ingest.run(course_root, fetch=False)
    notes.unlink()
    assert levels(course_root, "materials_not_ingested") == {"warn"}

    ingest.run(course_root, fetch=False)
    assert levels(course_root, "materials_not_ingested") == set()


def test_locators_read_the_ingested_file_as_it_is_now(course_root: Path):
    """§8.7: anchors are checked against the .md with the teacher's hand edits in it — a heading
    they add resolves, and an anchor they remove stops resolving."""
    from classkit import ingest

    (course_root / "materials" / "source" / "notes.md").write_text(
        "# Notes\n\n## Heaps\n\ntext\n", encoding="utf-8"
    )
    ingest.run(course_root, fetch=False)
    copy = ingest.ingested_file(course_root, "M0001")
    text = copy.read_text(encoding="utf-8")
    assert "## Heaps" in text, "fixture drifted: extraction changed"
    copy.write_text(text.replace("## Heaps", "## Binary heaps") + "\n## Worked example\n", encoding="utf-8")

    cite(course_root, "M0001#worked-example")
    assert levels(course_root, "material_locator_resolves") == set()

    cite_again = session(course_root, 1)
    edit(cite_again, 'ref: "M0001#worked-example"', 'ref: "M0001#heaps"')
    assert levels(course_root, "material_locator_resolves") == {"error"}


def test_a_new_link_warns_until_ingested(course_root: Path):
    from classkit.ingest.links import add_url

    add_url(course_root / "materials" / "source", "https://example.org/heaps")
    assert levels(course_root, "materials_not_ingested") == {"warn"}


def test_a_malformed_manifest_record_fails_the_schema(course_root: Path):
    from classkit import ingest

    (course_root / "materials" / "source" / "notes.md").write_text("# Notes\n", encoding="utf-8")
    ingest.run(course_root, fetch=False)
    edit(course_root / "materials" / "manifest.yaml", "kind: other", "kind: lecture-ish")
    assert levels(course_root, "schema") == {"error"}


def test_an_unreadable_manifest_is_an_error_not_a_crash(course_root: Path):
    (course_root / "materials" / "manifest.yaml").write_text("- id: [unclosed\n", encoding="utf-8")
    assert levels(course_root, "schema") == {"error"}


# -- private and instructor-only material (D-040) ----------------------------

def ingest_a_manual(course_root: Path, audience: str = "instructor", *, private: bool = False) -> None:
    """A small solutions-manual PDF, ingested as M0001 with the given audience."""
    from materials_fixtures import make_pdf

    from classkit import ingest

    folder = course_root / "materials" / "source" / ("private" if private else "")
    make_pdf(folder / "manual.pdf", ["Solution 6.1-1", "Solution 6.1-2", "Solution 6.2-1"])
    ingest.run(course_root, fetch=False)
    ingest.set_fields(course_root, "M0001", kind="exercise", audience=audience)


def test_citing_instructor_material_in_a_study_path_is_an_alert(course_root: Path):
    """F-22: the solutions manual cited to students passed silently."""
    ingest_a_manual(course_root)
    cite(course_root, "M0001#page-2")
    found = [f for f in findings(course_root) if f.code == "instructor_material_cited"]
    assert {f.level for f in found} == {"alert"}
    assert "M0001#page-2" in found[0].message and "audience: instructor" in found[0].message
    assert errors(course_root) == []  # an alert, never an error (D-037, D-040)


def test_citing_student_material_in_a_study_path_is_fine(course_root: Path):
    ingest_a_manual(course_root, audience="student")
    cite(course_root, "M0001#page-2")
    assert levels(course_root, "instructor_material_cited") == set()


def test_instructor_material_in_the_in_class_plan_is_legitimate(course_root: Path):
    """The hour is the teacher's: "discuss the manual's solution on p. 2" is allowed there."""
    ingest_a_manual(course_root)
    text = in_class(course_root).read_text(encoding="utf-8")
    end = text.index("\n", text.index("  - id: U01-A1"))
    in_class(course_root).write_text(
        text[: end + 1] + "    materials: [\"M0001#page-2\"]\n" + text[end + 1 :], encoding="utf-8"
    )
    assert levels(course_root, "instructor_material_cited") == set()
    assert levels(course_root, "material_locator_resolves") == set()


def test_a_teacher_may_accept_an_instructor_citation(course_root: Path):
    ingest_a_manual(course_root)
    cite(course_root, "M0001#page-2")
    edit(session(course_root, 1), "goals:", "accepted:\n  - rule: instructor_material_cited\n"
         "    reason: \"TA-only revision session\"\ngoals:")
    assert levels(course_root, "instructor_material_cited") == set()


def test_a_new_file_in_private_does_not_make_validate_differ_per_machine(course_root: Path):
    """What is under source/private/ differs per machine; validate ignores it (spec §2.2)."""
    from materials_fixtures import make_pdf

    make_pdf(course_root / "materials" / "source" / "private" / "clrs.pdf", ["Heaps"])
    assert levels(course_root, "materials_not_ingested") == set()
    (course_root / "materials" / "source" / "notes.md").write_text("# Notes\n", encoding="utf-8")
    assert levels(course_root, "materials_not_ingested") == {"warn"}  # the rest is still checked


def test_a_private_source_missing_here_is_not_reported_by_validate(course_root: Path):
    ingest_a_manual(course_root, audience="student", private=True)
    cite(course_root, "M0001#page-3")
    (course_root / "materials" / "source" / "private" / "manual.pdf").unlink()  # a TA's clone
    assert levels(course_root, "materials_not_ingested") == set()
    assert levels(course_root, "material_locator_resolves") == set()  # resolves against the index


def git(course_root: Path, *args: str) -> None:
    import subprocess

    subprocess.run(["git", *args], cwd=course_root.parent, check=True, capture_output=True)


needs_git = pytest.mark.skipif(__import__("shutil").which("git") is None, reason="git is not installed")


@needs_git
def test_private_material_tracked_by_git_is_a_warning(course_root: Path):
    from materials_fixtures import make_pdf

    git(course_root, "init", "-q")
    make_pdf(course_root / "materials" / "source" / "private" / "clrs.pdf", ["Heaps"])
    assert levels(course_root, "private_material_committed") == set()  # ignored: fine

    git(course_root, "add", "-f", "course/materials/source/private/clrs.pdf")  # forced past .gitignore
    found = [f for f in findings(course_root) if f.code == "private_material_committed"]
    assert {f.level for f in found} == {"warn"}
    assert "materials/source/private/clrs.pdf" in found[0].message
    assert errors(course_root) == []


@needs_git
def test_a_committed_full_text_is_a_warning_too(course_root: Path):
    git(course_root, "init", "-q")
    full = course_root / "materials" / "private-text" / "M0001-clrs.md"
    full.parent.mkdir(parents=True)
    full.write_text("---\nid: M0001\n---\n", encoding="utf-8")
    git(course_root, "add", "-f", "course/materials/private-text/M0001-clrs.md")
    assert levels(course_root, "private_material_committed") == {"warn"}


def test_private_material_committed_is_skipped_outside_git(course_root: Path):
    from materials_fixtures import make_pdf

    make_pdf(course_root / "materials" / "source" / "private" / "clrs.pdf", ["Heaps"])
    assert levels(course_root, "private_material_committed") == set()


# -- course_gitignore_missing (D-041) ------------------------------------------------

def test_a_fresh_scaffold_has_a_complete_course_gitignore(course_root: Path):
    assert levels(course_root, "course_gitignore_missing") == set()
    assert ".DS_Store" in (course_root / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_course_gitignore_missing_warns_when_the_file_is_absent(course_root: Path):
    (course_root / ".gitignore").unlink()
    assert levels(course_root, "course_gitignore_missing") == {"warn"}
    assert DEFAULT_SEVERITY["course_gitignore_missing"] == "warn"


def test_course_gitignore_missing_warns_when_a_rule_is_missing(course_root: Path):
    path = course_root / ".gitignore"
    path.write_text("materials/source/private/\n# materials/private-text/\n", encoding="utf-8")
    (found,) = [f for f in findings(course_root) if f.code == "course_gitignore_missing"]
    assert found.level == "warn" and "materials/private-text/" in found.message
    assert "materials/source/private/ or" not in found.message


def test_course_gitignore_accepts_rules_without_slashes(course_root: Path):
    (course_root / ".gitignore").write_text("/materials/source/private\nmaterials/private-text\n",
                                            encoding="utf-8")
    assert levels(course_root, "course_gitignore_missing") == set()


# -- material_locator_in_text (D-040): locators in prose ------------------------------

def append_body(path: Path, text: str) -> None:
    path.write_text(path.read_text(encoding="utf-8") + "\n" + text + "\n", encoding="utf-8")


def test_a_broken_locator_in_a_session_body_warns(course_root: Path):
    ingest_a_deck(course_root, slides=3)
    append_body(session(course_root, 1), "Read `M0001#slide-3`, then `M0001#slide-18`.")
    found = [f for f in findings(course_root) if f.code == "material_locator_in_text"]
    assert [f.level for f in found] == ["warn"]  # integrity in substance, advisory in severity
    assert "M0001#slide-18" in found[0].message and "slide-1 … slide-3" in found[0].message
    assert DEFAULT_SEVERITY["material_locator_in_text"] == "warn"
    assert errors(course_root) == []


def test_a_broken_locator_in_the_saved_coverage_report_warns(course_root: Path):
    ingest_a_deck(course_root, slides=3)
    (course_root / "materials" / "coverage.md").write_text(
        "# Coverage report — 2026-10-01\n\nHeaps: M0001#slide-2; sorting: M0002#page-4.\n", encoding="utf-8")
    found = [f for f in findings(course_root) if f.code == "material_locator_in_text"]
    assert len(found) == 1 and "M0002#page-4" in found[0].message
    assert found[0].where.endswith("materials/coverage.md")


def test_locators_in_the_log_and_in_ingested_text_are_not_checked(course_root: Path):
    ingest_a_deck(course_root, slides=3)
    append_body(course_root / "LOG.md", "M0099#slide-1 was removed last year.")
    deck = next((course_root / "materials" / "ingested").glob("M0001-*.md"))
    append_body(deck, "see M0099#page-1")
    assert levels(course_root, "material_locator_in_text") == set()


def test_a_bare_id_or_a_locator_in_a_comment_is_not_checked_in_prose(course_root: Path):
    ingest_a_deck(course_root)
    append_body(syllabus(course_root), "M0099 is mentioned bare; <!-- e.g. M0099#slide-1 -->")
    assert levels(course_root, "material_locator_in_text") == set()


def test_a_study_path_may_be_of_kind_slides_or_notes(course_root: Path):
    ingest_a_deck(course_root)
    edit(session(course_root, 1), 'kind: mentor\n    ref: "U01"', 'kind: slides\n    ref: "M0001#slide-1"')
    edit(session(course_root, 2), "kind: mentor", "kind: notes")
    assert "schema" not in {f.code for f in findings(course_root)}


def test_a_planned_unit_is_not_checked_for_objective_coverage(course_root: Path):
    """D-047: whether a guiding question addresses each objective has no answer before the unit is
    designed; an alert that always fires in the planned state teaches teachers to ignore alerts."""
    from classkit.approve import approve_unit

    text = unit_md(course_root).read_text(encoding="utf-8")
    third = '  - id: U01-O3\n    statement: "Compare two algorithms"\n    outcomes: [CO1]\n'
    unit_md(course_root).write_text(text.replace("\n# DIFFICULTIES", "\n" + third + "\n# DIFFICULTIES", 1)
                                    if "\n# DIFFICULTIES" in text else text, encoding="utf-8")
    assert "U01-O3" in unit_md(course_root).read_text(encoding="utf-8"), "fixture drifted"
    assert "objective_coverage" in {f.code for f in findings(course_root)}  # not yet planned

    approve_unit(course_root, 1, stage="planned", on="2026-10-05")
    assert "objective_coverage" not in {f.code for f in findings(course_root)}


# -- the two informational rules (audit, 2026-10-05: every rule needs a test) ----------

def test_fewer_units_than_declared_is_a_warning_naming_the_count(course_root: Path):
    found = [f for f in findings(course_root) if f.code == "unit_count"]
    assert [f.level for f in found] == ["warn"]
    assert "1 of 13 units exist so far" in found[0].message


def test_more_units_than_declared_is_a_warning(course_root: Path):
    text = (course_root / "course.yaml").read_text(encoding="utf-8")
    assert "units: 13" in text, "fixture drifted: course.yaml no longer says units: 13"
    (course_root / "course.yaml").write_text(text.replace("units: 13", "units: 1", 1), encoding="utf-8")
    scaffold_unit(course_root, FRAMEWORK_ROOT, 2, "Second Unit")
    found = [f for f in findings(course_root) if f.code == "unit_count"]
    assert [f.level for f in found] == ["warn"]
    assert "declares 1 units but 2 exist" in found[0].message


def test_as_many_units_as_declared_raises_no_unit_count(course_root: Path):
    text = (course_root / "course.yaml").read_text(encoding="utf-8")
    (course_root / "course.yaml").write_text(text.replace("units: 13", "units: 1", 1), encoding="utf-8")
    assert levels(course_root, "unit_count") == set()


def test_without_jsonschema_the_schema_layer_is_skipped_with_a_warning(course_root: Path, monkeypatch):
    import builtins

    real_import = builtins.__import__

    def no_jsonschema(name, *args, **kwargs):
        if name == "jsonschema":
            raise ImportError("simulated: jsonschema not installed")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_jsonschema)
    found = [f for f in findings(course_root) if f.code == "schema_unavailable"]
    assert [f.level for f in found] == ["warn"]
    assert "not schema-checked" in found[0].message
    assert "schema" not in {f.code for f in findings(course_root)}


# -- accepted: for one item (D-048) ------------------------------------------------------

def _no_outcomes(course_root: Path) -> None:
    text = unit_md(course_root).read_text(encoding="utf-8")
    unit_md(course_root).write_text(text.replace("    outcomes: [CO1]\n", ""), encoding="utf-8")


def _accept(course_root: Path, entry: str) -> None:
    text = unit_md(course_root).read_text(encoding="utf-8")
    unit_md(course_root).write_text(text.replace("---\n", "---\naccepted:\n" + entry, 1), encoding="utf-8")


def test_an_accepted_entry_naming_one_item_covers_only_that_item(course_root: Path):
    _no_outcomes(course_root)
    _accept(course_root, '  - {rule: objective_maps_to_outcome, id: U01-O1, reason: "landscape"}\n')
    found = [f for f in findings(course_root) if f.code == "objective_maps_to_outcome"]
    assert [f.item for f in found] == ["U01-O2"]  # O1 accepted; O2 still reported


def test_an_accepted_entry_without_an_id_still_covers_the_whole_file(course_root: Path):
    _no_outcomes(course_root)
    _accept(course_root, '  - {rule: objective_maps_to_outcome, reason: "all deliberate"}\n')
    assert levels(course_root, "objective_maps_to_outcome") == set()


def test_an_accepted_id_that_matches_nothing_is_counted_as_stale(course_root: Path):
    from classkit.model import load_course
    from classkit.validate import Validator

    _no_outcomes(course_root)
    _accept(course_root, '  - {rule: objective_maps_to_outcome, id: U01-O9, reason: "renamed?"}\n')
    validator = Validator(load_course(course_root, FRAMEWORK_ROOT), FRAMEWORK_ROOT)
    validator.run()
    [acceptance] = validator.acceptances
    assert acceptance.item == "U01-O9" and acceptance.suppressed == []
    assert {f.item for f in validator.findings if f.code == "objective_maps_to_outcome"} == {"U01-O1", "U01-O2"}


def test_each_kind_of_finding_carries_the_id_of_what_it_is_about(course_root: Path):
    """The item id is the first id a rule's message names (D-048) — pinned here per kind, so a
    reworded message cannot silently break per-item acceptance."""
    _no_outcomes(course_root)
    set_rules(course_root, {"guiding_question_assessed": "warn"})
    edit(in_class(course_root), "[U01-S03-G1]", "[U01-S09-G7]")
    by_code: dict = {}
    for f in findings(course_root):
        by_code.setdefault(f.code, f.item)  # the first finding of each kind
    assert by_code["objective_maps_to_outcome"] == "U01-O1"
    assert by_code["activity_references_guiding_question"].startswith("U01-A")
    assert by_code["guiding_question_assessed"].startswith("U01-S")


# -- methodology_replaces_framework (plugin migration, Phase 4) ----------------------

def own_methodology(course_root: Path, name: str) -> Path:
    import yaml

    data = yaml.safe_load(
        (FRAMEWORK_ROOT / "methodologies" / "question-driven-25.yaml").read_text(encoding="utf-8"))
    data["id"] = name
    data["home_study"]["session_minutes"] = 30
    path = course_root / "methodologies" / f"{name}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def test_a_course_methodology_with_the_frameworks_name_warns(course_root: Path):
    own_methodology(course_root, "question-driven-25")
    assert levels(course_root, "methodology_replaces_framework") == {"warn"}
    assert DEFAULT_SEVERITY["methodology_replaces_framework"] == "warn"
    found = [f for f in findings(course_root) if f.code == "methodology_replaces_framework"]
    assert [f.where for f in found] == ["course/methodologies/question-driven-25.yaml"]


def test_a_course_methodology_with_its_own_name_does_not_warn(course_root: Path):
    own_methodology(course_root, "my-30")
    edit(course_root / "course.yaml", 'methodology: "question-driven-25"', 'methodology: "my-30"')
    assert levels(course_root, "methodology_replaces_framework") == set()


def test_the_frameworks_methodology_does_not_warn(course_root: Path):
    assert levels(course_root, "methodology_replaces_framework") == set()



# -- the home study: answers, study time, deferral, the path pool (step 4: D-019, D-020, D-023) --

G1_ANSWER = '    answer:\n      - kind: slides\n        ref: "TODO — where the answer is: a material locator, e.g. a slide of your deck"\n'


def test_a_fresh_scaffold_raises_none_of_the_home_study_rules(course_root: Path):
    for code in ("session_budget_feasibility", "answer_reference_present",
                 "deferred_question_resolved_in_class", "min_paths_per_session", "goal_paths_moved"):
        assert levels(course_root, code) == set(), code


def test_a_session_over_its_budget_beyond_the_tolerance_warns(course_root: Path):
    edit(session(course_root, 1), "est_minutes: 7", "est_minutes: 9")  # 27 + 2 > 25 + 3
    found = [f for f in findings(course_root) if f.code == "session_budget_feasibility"]
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-S01"
    assert "~29 min" in found[0].message and "tolerance 3" in found[0].message


def test_a_session_within_the_tolerance_is_fine(course_root: Path):
    path = session(course_root, 1)
    text = path.read_text(encoding="utf-8").replace("est_minutes: 7", "est_minutes: 9", 2)
    path.write_text(text, encoding="utf-8")  # 9 + 9 + 7 + 2 = 27 ≤ 25 + 3
    assert levels(course_root, "session_budget_feasibility") == set()


def test_a_question_without_an_estimate_makes_the_session_unverifiable(course_root: Path):
    edit(session(course_root, 1), "    est_minutes: 7\n    answer:\n      - kind: slides", "    answer:\n      - kind: slides")
    found = [f for f in findings(course_root) if f.code == "session_budget_feasibility"]
    assert {f.level for f in found} == {"warn"}
    assert "U01-S01-G1 has no `est_minutes`" in found[0].message
    assert "schema" not in {f.code for f in findings(course_root)}  # pedagogy, not shape (D-038)


def test_a_question_with_no_answer_warns(course_root: Path):
    edit(session(course_root, 1), G1_ANSWER, "")
    found = [f for f in findings(course_root) if f.code == "answer_reference_present"]
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-S01-G1"
    assert errors(course_root) == []


def test_a_deferred_question_needs_no_answer_but_must_be_picked_up_in_class(course_root: Path):
    path = session(course_root, 2)  # no activity of the scaffolded hour names U01-S02-G2
    text = path.read_text(encoding="utf-8")
    start = text.index("    answer:", text.index("- id: U01-S02-G2"))
    end = text.index('ref: "TODO"\n', start) + len('ref: "TODO"\n')
    path.write_text(text[:start] + "    defer_to_class: true\n" + text[end:], encoding="utf-8")
    assert levels(course_root, "answer_reference_present") == set()
    found = [f for f in findings(course_root) if f.code == "deferred_question_resolved_in_class"]
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-S02-G2"


def test_a_deferred_question_an_activity_picks_up_is_fine(course_root: Path):
    edit(session(course_root, 1), G1_ANSWER, "    defer_to_class: true\n")  # A1 and A2 name U01-S01-G1
    assert levels(course_root, "deferred_question_resolved_in_class") == set()
    assert levels(course_root, "answer_reference_present") == set()


def test_a_session_with_no_study_paths_warns(course_root: Path):
    edit(session(course_root, 1), '\npaths:\n  - kind: mentor\n    ref: "U01"\n', "\n")
    assert levels(course_root, "min_paths_per_session") == {"warn"}
    assert errors(course_root) == []


def test_an_older_session_with_per_question_paths_stays_valid_and_is_asked_to_move_them(course_root: Path):
    edit(session(course_root, 1), "    est_minutes: 7\n    answer:\n      - kind: slides",
         "    est_minutes: 7\n    paths:\n      - kind: article\n        ref: \"a blog post\"\n"
         "        est_minutes: 6\n    answer:\n      - kind: slides")
    found = [f for f in findings(course_root) if f.code == "goal_paths_moved"]
    assert {f.level for f in found} == {"warn"} and [f.item for f in found] == ["U01-S01"]  # once per session
    assert "build-unit 1 session 1" in found[0].message
    assert "schema" not in {f.code for f in findings(course_root)}


def test_a_session_whose_paths_are_still_per_question_is_not_also_short_of_paths(course_root: Path):
    edit(session(course_root, 1), '\npaths:\n  - kind: mentor\n    ref: "U01"\n', "\n")
    edit(session(course_root, 1), "    est_minutes: 7\n    answer:\n      - kind: slides",
         "    est_minutes: 7\n    paths:\n      - kind: mentor\n        ref: \"U01\"\n    answer:\n      - kind: slides")
    assert levels(course_root, "goal_paths_moved") == {"warn"}
    assert levels(course_root, "min_paths_per_session") == set()


def test_an_answer_locator_is_checked_and_a_resource_needs_a_kind_unless_it_is_a_locator(course_root: Path):
    ingest_a_deck(course_root, slides=3)
    edit(session(course_root, 1), G1_ANSWER, '    answer:\n      - ref: "M0001#slide-9"\n')
    assert levels(course_root, "material_locator_resolves") == {"error"}
    edit(session(course_root, 1), 'ref: "M0001#slide-9"', 'ref: "M0001#slide-3"')
    assert levels(course_root, "material_locator_resolves") == set()
    assert "schema" not in {f.code for f in findings(course_root)}  # a locator needs no kind
    edit(session(course_root, 1), 'ref: "M0001#slide-3"', 'ref: "CLRS §2.3"')
    assert levels(course_root, "schema") == {"error"}  # anything else does


def test_citing_instructor_material_as_an_answer_is_an_alert(course_root: Path):
    ingest_a_manual(course_root)
    edit(session(course_root, 1), G1_ANSWER, '    answer:\n      - ref: "M0001#page-2"\n')
    assert levels(course_root, "instructor_material_cited") == {"alert"}


# -- the entry quiz (step 5: D-031c, D-038) ------------------------------------------

def test_a_unit_with_no_entry_quiz_item_warns_against_unit_md(course_root: Path):
    found = [f for f in findings(course_root) if f.code == "unit_has_entry_quiz_items"]
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01"
    assert found[0].where.endswith("unit.md")


def test_an_entry_quiz_item_of_the_unit_silences_it(course_root: Path):
    scaffold_item(course_root, FRAMEWORK_ROOT, "U01")  # multiple-choice, usage: [in-class-quiz]
    assert levels(course_root, "unit_has_entry_quiz_items") == set()


def test_a_homework_item_is_not_an_entry_quiz(course_root: Path):
    scaffold_item(course_root, FRAMEWORK_ROOT, "U01", "open")  # usage: [homework]
    assert levels(course_root, "unit_has_entry_quiz_items") == {"warn"}


def test_a_planned_unit_is_not_checked_for_its_entry_quiz(course_root: Path):
    """The quiz is built with the unit; before that the warning would always fire (D-047's reasoning)."""
    from classkit.approve import approve_unit

    approve_unit(course_root, 1, stage="planned", on="2026-11-16", why="test")
    assert levels(course_root, "unit_has_entry_quiz_items") == set()


def test_an_open_quiz_item_without_a_rubric_is_advice_not_a_schema_error(course_root: Path):
    scaffold_item(course_root, FRAMEWORK_ROOT, "U01", "open")
    path = item(course_root, 1)
    text = path.read_text(encoding="utf-8").replace("usage: [homework]", "usage: [in-class-quiz]")
    head, _, rest = text.partition("rubric:\n")
    path.write_text(head + rest[rest.index("---"):], encoding="utf-8")
    assert "schema" not in {f.code for f in findings(course_root)}
    found = [f for f in findings(course_root) if f.code == "open_item_without_rubric"]
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-I01"


def test_a_homework_items_rubric_is_in_its_answers_file_so_it_is_not_asked_for(course_root: Path):
    scaffold_item(course_root, FRAMEWORK_ROOT, "U01", "open", item_class="diy")
    assert levels(course_root, "open_item_without_rubric") == set()


def test_a_homework_items_key_is_in_its_answers_file_so_no_correct_choice_is_asked_for(course_root: Path):
    """Its committed file must not mark a choice correct (the leak check), so this check would always fire."""
    scaffold_item(course_root, FRAMEWORK_ROOT, "U01", item_class="diy")
    assert levels(course_root, "item_no_correct_choice") == set()


# -- the class hour (step 6: D-028, D-031a, D-031e) ----------------------------------

def _unmap(course_root: Path, activity: str, minutes: int, reason: str = "exam logistics") -> None:
    """Make `activity` build on no guiding question, with `minutes` and a reason."""
    path = in_class(course_root)
    text = path.read_text(encoding="utf-8")
    start = text.index(f"  - id: {activity}\n")
    end = text.find("\n  - id: ", start + 1)
    block = text[start:] if end == -1 else text[start:end]
    new = re.sub(r"    guiding_questions: \[[^\]]*\]\n", f'    reason: "{reason}"\n', block)
    new = re.sub(r"duration_minutes: \d+", f"duration_minutes: {minutes}", new)
    path.write_text(text.replace(block, new), encoding="utf-8")


def test_an_activity_may_give_a_reason_for_building_on_no_guiding_question(course_root: Path):
    _unmap(course_root, "U01-A5", 5)
    assert "schema" not in {f.code for f in findings(course_root)}
    assert levels(course_root, "activity_without_guiding_question") == {"warn"}
    assert levels(course_root, "in_class_unmapped_time_cap") == set()  # 5 ≤ 10


def test_unmapped_time_over_the_cap_warns(course_root: Path):
    _unmap(course_root, "U01-A4", 13)
    _unmap(course_root, "U01-A5", 5)  # 18 > 10
    found = [f for f in findings(course_root) if f.code == "in_class_unmapped_time_cap"]
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-IC"
    assert "18 min" in found[0].message and "the cap is 10" in found[0].message


def test_the_course_may_raise_the_cap_and_has_the_last_word(course_root: Path):
    _unmap(course_root, "U01-A4", 13)
    _unmap(course_root, "U01-A5", 5)
    with (course_root / "course.yaml").open("a", encoding="utf-8") as handle:
        handle.write("\nin_class:\n  max_unmapped_minutes: 20\n")
    assert "schema" not in {f.code for f in findings(course_root)}
    assert levels(course_root, "in_class_unmapped_time_cap") == set()
    assert load_course(course_root, FRAMEWORK_ROOT).max_unmapped_minutes == 20


def test_an_activity_using_an_item_that_does_not_exist_is_an_error(course_root: Path):
    edit(in_class(course_root), "    items: []", "    items: [U01-I07]")
    found = [f for f in findings(course_root) if f.code == "activity_item_reference"]
    assert {f.level for f in found} == {"error"} and found[0].item == "U01-A1"


def test_an_activity_using_an_existing_item_is_fine(course_root: Path):
    scaffold_item(course_root, FRAMEWORK_ROOT, "U01")
    edit(in_class(course_root), "    items: []", "    items: [U01-I01]")
    assert levels(course_root, "activity_item_reference") == set()
    assert errors(course_root) == []


# -- the entry quiz against its settings (D-056) ---------------------------------------------

# A quiz that keeps every rule: three versions of two items, an easy and a hard one in each, no
# guiding question twice, and each version's items from different sessions.
BALANCED_QUIZ = [
    (1, "easy", "U01-S01-G1"), (1, "hard", "U01-S02-G1"),
    (2, "easy", "U01-S01-G2"), (2, "hard", "U01-S02-G2"),
    (3, "easy", "U01-S03-G1"), (3, "hard", "U01-S04-G1"),
]


def make_quiz(course_root: Path, spec=BALANCED_QUIZ) -> list[Path]:
    """Write the unit's quiz items from (version, difficulty, guiding question) triples."""
    paths = []
    for number, (version, difficulty, goal) in enumerate(spec, start=1):
        scaffold_item(course_root, FRAMEWORK_ROOT, "U01")
        path = item(course_root, number)
        edit(path, "quiz_group: 1", f"quiz_group: {version}")
        edit(path, "difficulty: medium", f"difficulty: {difficulty}")
        edit(path, "guiding_questions: [U01-S01-G1]", f"guiding_questions: [{goal}]")
        paths.append(path)
    return paths


def quiz_findings(course_root: Path, code: str) -> list:
    return [f for f in findings(course_root) if f.code == code]


QUIZ_RULES = ("quiz_groups", "quiz_item_shape", "quiz_group_balance", "quiz_topic_overlap",
              "quiz_minutes", "multiple_choice_one_correct")


def test_the_quiz_rules_default_to_warnings():
    assert {DEFAULT_SEVERITY[code] for code in QUIZ_RULES} == {"warn"}


def test_a_fresh_scaffold_raises_none_of_the_quiz_rules(course_root: Path):
    for code in QUIZ_RULES:
        assert levels(course_root, code) == set(), code


def test_the_placeholder_hour_gives_the_quiz_its_settings_minutes(course_root: Path):
    text = in_class(course_root).read_text(encoding="utf-8")
    assert 'title: "Entry quiz"\n    duration_minutes: 5' in text
    assert 'title: "Misconception debrief"\n    duration_minutes: 15' in text  # 20 - 5: the hour still sums


def test_a_balanced_quiz_raises_none_of_the_quiz_rules(course_root: Path):
    make_quiz(course_root)
    for code in QUIZ_RULES:
        assert levels(course_root, code) == set(), code
    assert errors(course_root) == []


def test_a_version_with_no_items_warns(course_root: Path):
    make_quiz(course_root, BALANCED_QUIZ[:4])  # versions 1 and 2 only
    found = quiz_findings(course_root, "quiz_groups")
    assert {f.level for f in found} == {"warn"} and [f.item for f in found] == ["U01"]
    assert "version 3 of 3" in found[0].message


def test_a_version_with_the_wrong_number_of_items_warns(course_root: Path):
    make_quiz(course_root, BALANCED_QUIZ + [(3, "medium", "U01-S03-G2")])
    found = quiz_findings(course_root, "quiz_groups")
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01"
    assert "version 3 of the entry quiz has 3 items" in found[0].message


def test_an_item_naming_no_version_warns_when_the_quiz_has_several(course_root: Path):
    paths = make_quiz(course_root)
    edit(paths[0], "quiz_group: 1\n", "")
    found = quiz_findings(course_root, "quiz_groups")
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-I01"


def test_an_item_in_a_version_the_quiz_does_not_have_warns(course_root: Path):
    paths = make_quiz(course_root)
    edit(paths[5], "quiz_group: 3", "quiz_group: 4")
    found = quiz_findings(course_root, "quiz_groups")
    assert found[0].item == "U01-I06" and "version 4" in found[0].message


def test_a_quiz_item_of_another_format_warns(course_root: Path):
    paths = make_quiz(course_root)
    edit(paths[0], "format: multiple-choice", "format: multiple-select")
    found = quiz_findings(course_root, "quiz_item_shape")
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-I01"


def test_a_quiz_item_with_the_wrong_number_of_choices_warns(course_root: Path):
    paths = make_quiz(course_root)
    text = paths[1].read_text(encoding="utf-8")
    cut = text.index("  - label: D")
    paths[1].write_text(text[:cut] + text[text.index("---", cut):], encoding="utf-8")
    found = quiz_findings(course_root, "quiz_item_shape")
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-I02"
    assert "3 choices" in found[0].message and "I don't know" in found[0].message


def test_an_item_of_another_format_is_not_also_counted_for_its_choices(course_root: Path):
    paths = make_quiz(course_root)
    edit(paths[0], "format: multiple-choice", "format: true-false")
    found = quiz_findings(course_root, "quiz_item_shape")
    assert len(found) == 1 and "true-false" in found[0].message


def test_a_version_that_is_not_a_number_is_the_schemas_to_report(course_root: Path):
    paths = make_quiz(course_root)
    edit(paths[0], "quiz_group: 1", 'quiz_group: "one"')
    assert "schema" in {f.code for f in findings(course_root)}  # and no crash


def test_a_version_whose_items_share_a_difficulty_warns(course_root: Path):
    paths = make_quiz(course_root)
    edit(paths[1], "difficulty: hard", "difficulty: easy")
    found = quiz_findings(course_root, "quiz_group_balance")
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01"
    assert any("version 1" in f.message and "same difficulty" in f.message for f in found)


def test_versions_of_different_difficulty_warn(course_root: Path):
    paths = make_quiz(course_root)
    edit(paths[5], "difficulty: hard", "difficulty: medium")  # version 3: easy + medium
    found = quiz_findings(course_root, "quiz_group_balance")
    assert {f.level for f in found} == {"warn"} and len(found) == 1
    assert "easier quiz" in found[0].message


def test_an_item_with_no_difficulty_cannot_be_balanced(course_root: Path):
    paths = make_quiz(course_root)
    edit(paths[0], "difficulty: easy\n", "")
    found = quiz_findings(course_root, "quiz_group_balance")
    assert any("U01-I01 has no `difficulty`" in f.message for f in found)


def test_a_guiding_question_tested_twice_warns(course_root: Path):
    paths = make_quiz(course_root)
    edit(paths[4], "[U01-S03-G1]", "[U01-S01-G1]")  # version 3 repeats version 1's question
    found = quiz_findings(course_root, "quiz_topic_overlap")
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-I05"


def test_a_versions_items_from_one_session_warn(course_root: Path):
    paths = make_quiz(course_root)
    edit(paths[1], "[U01-S02-G1]", "[U01-S01-G3]")  # version 1: both from session 1
    found = quiz_findings(course_root, "quiz_topic_overlap")
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01"
    assert "U01-S01" in found[0].message


def test_a_quiz_activity_of_other_minutes_warns(course_root: Path):
    edit(in_class(course_root), 'title: "Entry quiz"\n    duration_minutes: 5',
         'title: "Entry quiz"\n    duration_minutes: 8')
    found = quiz_findings(course_root, "quiz_minutes")
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-A1"


def test_a_multiple_choice_item_with_two_correct_choices_warns(course_root: Path):
    paths = make_quiz(course_root)
    text = paths[0].read_text(encoding="utf-8")
    paths[0].write_text(text.replace("correct: false", "correct: true", 1), encoding="utf-8")
    found = quiz_findings(course_root, "multiple_choice_one_correct")
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-I01"
    assert "multiple-select" in found[0].message


def test_the_courses_quiz_settings_win_key_by_key(course_root: Path):
    make_quiz(course_root, BALANCED_QUIZ[:2])
    with (course_root / "course.yaml").open("a", encoding="utf-8") as handle:
        handle.write("\nin_class:\n  quiz:\n    groups: 1\n    export:\n      slides: html\n")
    assert "schema" not in {f.code for f in findings(course_root)}
    for code in QUIZ_RULES:
        assert levels(course_root, code) == set(), code
    settings = load_course(course_root, FRAMEWORK_ROOT).quiz_settings
    assert settings["groups"] == 1 and settings["items_per_group"] == 2
    assert settings["export"] == {"script": True, "slides": "html"}


def test_a_methodology_without_quiz_settings_runs_none_of_the_quiz_rules(course_root: Path):
    import yaml

    path = own_methodology(course_root, "no-quiz")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    del data["in_class"]["quiz"]
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    edit(course_root / "course.yaml", 'methodology: "question-driven-25"', 'methodology: "no-quiz"')
    make_quiz(course_root, [(1, "easy", "U01-S01-G1"), (1, "easy", "U01-S01-G1")])
    for code in QUIZ_RULES[:-1]:
        assert levels(course_root, code) == set(), code


def test_a_homework_item_has_no_quiz_version(course_root: Path):
    scaffold_item(course_root, FRAMEWORK_ROOT, "U01", item_class="diy")
    assert "quiz_group" not in item(course_root, 1).read_text(encoding="utf-8")


def test_a_new_units_hour_takes_the_courses_quiz_minutes(course_root: Path):
    with (course_root / "course.yaml").open("a", encoding="utf-8") as handle:
        handle.write("\nin_class:\n  quiz:\n    minutes: 7\n")
    scaffold_unit(course_root, FRAMEWORK_ROOT, 2, "Second Unit")
    text = next(course_root.glob("units/02-*/in-class.md")).read_text(encoding="utf-8")
    assert 'title: "Entry quiz"\n    duration_minutes: 7' in text
    assert 'title: "Misconception debrief"\n    duration_minutes: 13' in text


# -- the Home Session Companion (D-057, spec §8.11) ----------------------------------------------

def companion(course_root: Path, parts: str, unit: str = "U01") -> Path:
    """Write the first unit's companion.md with the given `parts:` YAML (already indented)."""
    path = next(course_root.glob("units/01-*")) / "companion.md"
    path.write_text(f"---\nunit: {unit}\nparts:\n{parts}---\n\nNotes.\n", encoding="utf-8")
    return path


def all_parts(minutes: float = 5) -> str:
    """A part for every Guiding Question of the scaffolded unit, each one text of `minutes`."""
    return "".join(
        f"  - goal: U01-S{s:02d}-G{g}\n    items:\n      - kind: text\n        body: \"Why.\"\n"
        f"        minutes: {minutes}\n" for s in range(1, 5) for g in range(1, 4))


def companion_findings(course_root: Path, code: str) -> list:
    return [f for f in findings(course_root) if f.code == code]


def test_a_companion_that_teaches_every_question_validates_clean(course_root):
    companion(course_root, all_parts())
    found = [f for f in findings(course_root) if f.code.startswith("companion_") or "companion" in f.where]
    assert found == []
    assert not [f for f in errors(course_root) if "companion" in f.where]


def test_a_course_without_a_companion_has_no_companion_findings(course_root):
    assert not [f for f in findings(course_root) if f.code.startswith("companion_")]


def test_companion_schema_is_checked(course_root):
    companion(course_root, "  - goal: U01-S01-G1\n    items:\n      - kind: podcast\n")
    found = [f for f in errors(course_root) if f.code == "schema" and f.where.endswith("companion.md")]
    assert found


def test_companion_unit_must_be_its_folders(course_root):
    companion(course_root, all_parts(), unit="U02")
    found = companion_findings(course_root, "id_consistency")
    assert {f.level for f in found} == {"error"} and found[0].item == "U01"


def test_companion_goal_reference_is_an_error(course_root):
    companion(course_root, all_parts() + "  - goal: U01-S09-G1\n    items:\n      - kind: text\n"
                                        "        body: x\n        minutes: 1\n")
    found = companion_findings(course_root, "companion_goal_reference")
    assert {f.level for f in found} == {"error"} and found[0].item == "U01-S09-G1"


def test_companion_teaches_warns_on_a_part_with_nothing_to_teach(course_root):
    companion(course_root, all_parts().replace(
        "  - goal: U01-S01-G2\n    items:\n      - kind: text\n        body: \"Why.\"\n        minutes: 5\n",
        "  - goal: U01-S01-G2\n    items: []\n"))
    found = companion_findings(course_root, "companion_teaches")
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-S01-G2"


def test_companion_book_reference_warns_on_a_bare_reference_the_page_no_longer_shows(course_root):
    companion(course_root, all_parts().replace(
        "  - goal: U01-S01-G3\n    items:\n      - kind: text\n        body: \"Why.\"\n        minutes: 5\n",
        "  - goal: U01-S01-G3\n    items:\n      - kind: text\n        body: \"Why.\"\n        minutes: 5\n"
        "    see_also:\n      - ref: M0001#page-3\n        note: \"CLRS §1.1, p. 5\"\n"))
    found = companion_findings(course_root, "companion_book_reference")
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-S01-G3"


def test_a_book_reference_with_its_picture_is_accepted(course_root):
    companion(course_root, all_parts().replace(
        "  - goal: U01-S01-G3\n    items:\n      - kind: text\n        body: \"Why.\"\n        minutes: 5\n",
        "  - goal: U01-S01-G3\n    items:\n      - kind: text\n        body: \"Why.\"\n        minutes: 5\n"
        "    see_also:\n      - ref: M0001#page-3\n        note: \"CLRS §1.1, p. 5\"\n"
        "        picture: {src: media/proof.svg, title: A proof, alt: A full square}\n"))
    assert not companion_findings(course_root, "companion_book_reference")
    assert not [f for f in findings(course_root) if f.code == "schema"]


def test_a_companion_may_go_further_with_a_text_or_a_prompt(course_root):
    companion(course_root, all_parts().replace(
        "  - goal: U01-S01-G3\n    items:\n      - kind: text\n        body: \"Why.\"\n        minutes: 5\n",
        "  - goal: U01-S01-G3\n    items:\n      - kind: text\n        body: \"Why.\"\n        minutes: 5\n"
        "    more:\n      - kind: prompt\n        text: Ask me one more.\n"))
    assert not [f for f in findings(course_root) if f.code.startswith("companion_") or f.code == "schema"]
    companion(course_root, all_parts().replace(
        "  - goal: U01-S01-G3\n    items:\n      - kind: text\n        body: \"Why.\"\n        minutes: 5\n",
        "  - goal: U01-S01-G3\n    items:\n      - kind: text\n        body: \"Why.\"\n        minutes: 5\n"
        "    more:\n      - kind: video\n        src: https://www.youtube.com/watch?v=abc\n"))
    assert [f for f in errors(course_root) if f.code == "schema" and f.where.endswith("companion.md")]


def test_companion_question_key_warns_on_a_question_the_page_cannot_check(course_root):
    video = ("  - goal: U01-S01-G1\n    items:\n      - kind: video\n        title: Why\n"
             "        src: https://www.youtube.com/watch?v=abc\n        minutes: 5\n        questions:\n"
             "          - format: multiple-choice\n            prompt: Which?\n            choices:\n"
             "              - {label: A, text: one, correct: true}\n"
             "              - {label: B, text: two, correct: true}\n"
             "          - format: numeric\n            prompt: How many?\n")
    companion(course_root, video + all_parts().split("\n", 5)[5])
    found = companion_findings(course_root, "companion_question_key")
    assert {f.level for f in found} == {"warn"} and len(found) == 2 and found[0].item == "U01-S01-G1"


def test_companion_time_warns_when_a_session_overruns(course_root):
    companion(course_root, all_parts().replace("minutes: 5\n", "minutes: 25\n", 1))
    found = companion_findings(course_root, "companion_time")
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-S01"
    assert "U01-S01-G1 25 min (estimated 7)" in found[0].message


def test_companion_time_warns_when_an_item_has_no_minutes(course_root):
    companion(course_root, all_parts().replace("        minutes: 5\n", "", 1))
    found = companion_findings(course_root, "companion_time")
    assert {f.level for f in found} == {"warn"} and found[0].item == "U01-S01"
    assert "cannot be checked" in found[0].message


def test_companion_goal_missing_warns_for_a_question_it_does_not_teach(course_root):
    companion(course_root, "".join(all_parts().split("  - goal: ")[:2][1:]).join(["  - goal: ", ""]))
    found = companion_findings(course_root, "companion_goal_missing")
    assert {f.level for f in found} == {"warn"} and len(found) == 11 and found[0].item == "U01-S01-G2"


def test_companion_locators_are_checked_with_the_sessions(course_root):
    companion(course_root, all_parts().replace(
        "        minutes: 5\n", "        minutes: 5\n    see_also:\n      - ref: M0001#page-3\n", 1))
    found = [f for f in companion_findings(course_root, "material_locator_resolves")
             if f.where.endswith("companion.md")]
    assert {f.level for f in found} == {"error"} and found[0].item == "M0001#page-3"


def test_a_companion_exception_is_accepted_in_its_own_file(course_root):
    path = companion(course_root, all_parts().split("  - goal: U01-S01-G2")[0])
    accept(path, "companion_goal_missing", "the sessions' own paths are enough")
    validator = run_validator(course_root)
    assert not [f for f in validator.findings if f.code == "companion_goal_missing"]
    assert {f.code for f in validator.suppressed} == {"companion_goal_missing"}
