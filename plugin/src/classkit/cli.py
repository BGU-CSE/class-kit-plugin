"""Command-line entry point: `classkit`."""

from __future__ import annotations

import argparse
import datetime
import sys
from pathlib import Path

import yaml

from . import (
    approve,
    companion_export,
    companion_publish,
    companion_server,
    doctor,
    ingest,
    log,
    quiz_export,
    status,
    students_repo,
)
from .frontmatter import FrontMatterError
from .ingest import links as linkfile
from .ingest.manifest import AUDIENCES, KINDS, ROLES, SOURCE_DIR, ManifestError
from .ingest.report import log_summary, plural, preflight_text, run_text
from .model import LayoutError, find_course_root, find_framework_root, load_course
from .scaffold import (
    ITEM_FORMATS,
    Result,
    scaffold_course,
    scaffold_homework,
    scaffold_item,
    scaffold_session,
    scaffold_unit,
    undeclared_class_tools,
)
from .validate import Validator
from .write import append, diff, write


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="classkit",
        description="Tooling for the class-framework. Run inside a course repo.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    check = subcommands.add_parser(
        "validate", help="check a course against its methodology and schemas"
    )
    check.add_argument("path", nargs="?", help="course directory (default: search upward)")
    check.add_argument(
        "--strict",
        action="store_true",
        help="fail on alerts and warnings too, not only on errors",
    )

    scaffold = subcommands.add_parser(
        "scaffold", help="create content skeletons (never overwrites)"
    )
    kinds = scaffold.add_subparsers(dest="kind", required=True)

    new_course = kinds.add_parser("course", help="create the course tree")
    new_course.add_argument("--code", default="", help="institutional course code (optional: /class-kit:build-syllabus asks for it)")
    new_course.add_argument("--title", required=True)
    new_course.add_argument("--institution", default="Ben-Gurion University of the Negev")
    new_course.add_argument("--instructor", default="")
    new_course.add_argument("--units", type=int, default=13)
    new_course.add_argument("--methodology", default="question-driven-25")
    new_course.add_argument("--path", help="where to create it (default: ./course)")

    new_unit = kinds.add_parser("unit", help="create a unit with its sessions and lesson plan")
    new_unit.add_argument("number", type=int)
    new_unit.add_argument("--title")

    new_session = kinds.add_parser("session", help="create one extra study session")
    new_session.add_argument("unit", help="unit id, e.g. U05")
    new_session.add_argument("number", type=int)
    new_session.add_argument("--title")

    new_item = kinds.add_parser("item", help="create an assessment item")
    new_item.add_argument("unit", help="unit id, e.g. U05")
    new_item.add_argument("--format", default="multiple-choice", choices=list(ITEM_FORMATS))
    new_item.add_argument(
        "--class", dest="item_class",
        help="a homework item of this item class (item-classes.yaml), e.g. Coding: sets item_class "
             "and usage: [homework], and creates the homework's configuration files if missing",
    )

    new_homework = kinds.add_parser(
        "homework",
        help="create a homework placeholder for /class-kit:plan-homework, with the next free number "
             "(and the homework's configuration files, if missing)",
    )
    new_homework.add_argument("--units", nargs="+", required=True, help="the units it covers, e.g. U03 U04")
    new_homework.add_argument("--number", type=int, help="its number (default: the next free one)")

    # The overwrite-safe write path (D-031b), for agents and commands. Refuses to
    # replace a file that already has content unless --overwrite says so explicitly.
    put = subcommands.add_parser(
        "write",
        help="write a file, refusing to overwrite existing content without --overwrite",
    )
    put.add_argument("path", help="file to write")
    put.add_argument(
        "--from",
        dest="source",
        help="read the content from this file (default: standard input)",
    )
    put.add_argument(
        "--overwrite",
        action="store_true",
        help="explicit confirmation that replacing the existing content is intended",
    )
    put.add_argument(
        "--append",
        action="store_true",
        help="add the content to the end of the file; existing content is never rewritten",
    )
    put.add_argument(
        "--dry-run",
        action="store_true",
        help="report what would happen without writing anything",
    )
    put.add_argument(
        "--diff",
        action="store_true",
        help="print a unified diff of exactly what --overwrite would change, writing nothing",
    )

    # The course log (D-036): what changed in the course and why. Append-only.
    log_cmd = subcommands.add_parser(
        "log",
        help="append an entry to the course log, LOG.md (what changed, and why)",
    )
    log_cmd.add_argument(
        "title",
        help="who or which command, and what happened, e.g. '/class-kit:build-unit 3, step 1 approved'",
    )
    log_cmd.add_argument(
        "--changed", required=True, help="what changed, by ID, e.g. 'U03-S01..S04 created'"
    )
    log_cmd.add_argument("--why", required=True, help="why it changed")
    log_cmd.add_argument(
        "--file",
        dest="files",
        action="append",
        default=[],
        help="a file the change touched, relative to the course (repeatable)",
    )
    log_cmd.add_argument("--date", help="YYYY-MM-DD (default: today)")
    log_cmd.add_argument("--course", help="course directory (default: search upward)")

    # Ingest (D-035): turn materials/source/ into materials/ingested/ + manifest.yaml.
    ingest_cmd = subcommands.add_parser(
        "ingest",
        help="convert new or changed course materials into citable Markdown (never touches source/)",
    )
    ingest_cmd.add_argument(
        "--preflight",
        action="store_true",
        help="report what is there and what would be converted, without converting or writing",
    )
    ingest_cmd.add_argument(
        "--overwrite",
        action="append",
        default=[],
        metavar="ID",
        help="the teacher confirmed: replace this material's hand-edited ingested file (repeatable)",
    )
    ingest_cmd.add_argument(
        "--keep",
        action="append",
        default=[],
        metavar="ID",
        help="the teacher confirmed: keep this material's hand edit despite a changed source (repeatable)",
    )
    ingest_cmd.add_argument(
        "--no-fetch",
        action="store_true",
        help="do not fetch link titles from the network",
    )
    ingest_cmd.add_argument(
        "--why",
        help="why you ran it, for the course log (default: 'run by hand')",
    )
    ingest_cmd.add_argument(
        "--no-log",
        action="store_true",
        help="do not write a course-log entry — /class-kit:ingest passes this and writes its own",
    )
    ingest_cmd.add_argument("--course", help="course directory (default: search upward)")

    add_url = subcommands.add_parser(
        "add-url", help="add a link to materials/source/links.md"
    )
    add_url.add_argument("url")
    add_url.add_argument("--note", default="", help="what it is, e.g. 'heaps explained, 12 min'")
    add_url.add_argument("--course", help="course directory (default: search upward)")

    # How the classifying agent and the teacher record decisions about materials, without
    # editing the manifest by hand.
    material = subcommands.add_parser(
        "material",
        help="record a material's kind, units, title or audience; merge; remove a private one",
    )
    actions = material.add_subparsers(dest="action", required=True)
    set_cmd = actions.add_parser("set", help="set kind, units, title or audience of a material")
    set_cmd.add_argument("id", help="material id, e.g. M0007")
    set_cmd.add_argument("--kind", choices=KINDS)
    set_cmd.add_argument(
        "--unit", dest="units", action="append", metavar="UNN",
        help="a unit this material supports, e.g. U03 (repeatable; replaces the list), or `all` "
             "for a course-wide material",
    )
    set_cmd.add_argument("--no-units", action="store_true", help="clear the units list")
    set_cmd.add_argument("--title")
    set_cmd.add_argument(
        "--audience", choices=AUDIENCES,
        help="who may be pointed at it: student (the default) or instructor (never cited to students)",
    )
    set_cmd.add_argument(
        "--role", dest="roles", action="append", choices=ROLES,
        help="what it is for in planning: scope (sets what is taught and how deep) and/or reference "
             "(the fuller source); repeatable, replaces the list",
    )
    set_cmd.add_argument("--no-roles", action="store_true", help="clear the roles (neither)")
    set_cmd.add_argument("--course", help="course directory (default: search upward)")
    merge_cmd = actions.add_parser(
        "merge", help="optional: merge one material into another the teacher says is the same "
                      "(never prompted; exact copies are merged by ingest already)"
    )
    merge_cmd.add_argument("id", help="the duplicate, e.g. the PDF export")
    merge_cmd.add_argument("--into", required=True, help="the material to keep, e.g. the deck")
    merge_cmd.add_argument("--course", help="course directory (default: search upward)")
    apply_cmd = actions.add_parser(
        "apply",
        help="record a batch of classifications (YAML list of {id, kind, units, title, audience, roles}); "
             "all or nothing",
    )
    apply_cmd.add_argument(
        "--from", dest="source", help="read the YAML from this file (default: standard input)"
    )
    apply_cmd.add_argument("--course", help="course directory (default: search upward)")
    remove_cmd = actions.add_parser(
        "remove",
        help="mark a private material removed — ingest never does (a missing private source may "
             "just not be on this machine)",
    )
    remove_cmd.add_argument("id", help="material id, e.g. M0005")
    remove_cmd.add_argument("--course", help="course directory (default: search upward)")

    # This machine's copy of the course (D-040): `validate` judges the course, `doctor` the
    # machine — private files present or stale, the .gitignore, dependencies, converters, the plugin's version.
    doctor_cmd = subcommands.add_parser(
        "doctor",
        help="check this machine's copy of the course: private files, .gitignore, dependencies "
             "(read-only; exit 1 if something needs action)",
    )
    doctor_cmd.add_argument("--course", help="course directory (default: search upward)")

    # The teacher's approval, recorded in the approved file itself (D-043, spec §8.9).
    approve_cmd = subcommands.add_parser(
        "approve",
        help="record the teacher's approval in the file itself (date, a unit's stage, hash), and log it",
    )
    approve_cmd.add_argument("what", choices=["syllabus", "unit", "homework", "companion"],
                             help="what is approved")
    approve_cmd.add_argument("number", nargs="?", type=int,
                             help="the unit's or the homework's number, for `approve unit N` / "
                                  "`approve homework N` / `approve companion N` (the unit's Home Session "
                                  "Companion)")
    approve_cmd.add_argument(
        "--stage", choices=[*approve.STAGES, "designed"],
        help="the milestone, required for a unit or a homework: planned (a unit's objectives — "
             "/class-kit:plan-unit; a homework's plan — /class-kit:plan-homework) or built (the whole unit — "
             "/class-kit:build-unit; the whole homework — /class-kit:build-homework). `designed`, a unit's "
             "`built` before 0.3.0, still works. No default (D-047)",
    )
    approve_cmd.add_argument(
        "--diff", action="store_true",
        help="show the change to the file without writing or logging anything",
    )
    approve_cmd.add_argument("--why", help="for the course log (default: 'the teacher approved it')")
    approve_cmd.add_argument("--date", help="YYYY-MM-DD (default: today)")
    approve_cmd.add_argument("--course", help="course directory (default: search upward)")

    # Where the course stands (D-043, spec §8.9) — every command shows it first.
    status_cmd = subcommands.add_parser(
        "status",
        help="where the course stands: the syllabus (approved / edited since / draft), the unit "
             "map, any homework, the materials (read-only)",
    )
    status_cmd.add_argument("--course", help="course directory (default: search upward)")

    # The entry quiz, exported (D-056): its forms script and its slides, one per version.
    export_quiz = subcommands.add_parser(
        "export-quiz",
        help="a unit's entry quiz: the Apps Script that creates one Google Form per version, and "
             "per version the slides — the form's QR code, then its items (never the key)",
    )
    export_quiz.add_argument("unit", type=int, help="the unit's number")
    export_quiz.add_argument("--script", action="store_true",
                             help="write the Apps Script the teacher runs once to create the forms")
    export_quiz.add_argument("--slides", choices=quiz_export.SLIDE_FORMATS,
                             help="write each version's slides in this format (needs --link per version)")
    export_quiz.add_argument("--link", action="append", default=[], metavar="V=URL",
                             help="version V's form link, for its QR code — once per version")
    export_quiz.add_argument("--out", help="the folder to write into (default: exports/quizzes/ "
                                           "in the repository, beside course/)")
    export_quiz.add_argument("--overwrite", action="store_true",
                             help="replace files already there — only if the teacher agrees")
    export_quiz.add_argument("--course", help="course directory (default: search upward)")

    # The Home Session Companion (D-057): its page, and the video files it shows.
    export_companion = subcommands.add_parser(
        "export-companion",
        help="a unit's Home Session Companion as a web page (index.html and its video files), and, "
             "asked, the sources to make its videos in NotebookLM",
    )
    export_companion.add_argument("unit", type=int, help="the unit's number")
    export_companion.add_argument("--notebooklm", action="store_true",
                                  help="also write, for each video with a `brief`, its source for NotebookLM "
                                       "(Markdown, and PDF when Edge or Chrome is here)")
    export_companion.add_argument("--out", help="the folder to write into (default: exports/companion/UNN/ "
                                                "in the repository, beside course/)")
    export_companion.add_argument("--overwrite", action="store_true",
                                  help="replace files already there — only if the teacher agrees")
    export_companion.add_argument("--course", help="course directory (default: search upward)")

    add_media = subcommands.add_parser(
        "add-media",
        help="copy a video or picture file into the course's companion/media/ (kept out of git), for a companion "
             "to show as media/NAME",
    )
    add_media.add_argument("file", help="the video or picture file")
    add_media.add_argument("--as", dest="name", help="its name in companion/media/ (default: its own)")
    add_media.add_argument("--overwrite", action="store_true",
                           help="replace a file of that name — only if the teacher agrees")
    add_media.add_argument("--course", help="course directory (default: search upward)")

    # The companion's server and publishing (D-057, stage 3). The command asks before each.
    server_cmd = subcommands.add_parser(
        "server",
        help="the Home Session Companion's server: deploy the plugin's own on the teacher's Cloudflare "
             "account, or check any server against the feedback contract",
    )
    server_actions = server_cmd.add_subparsers(dest="action", required=True)
    deploy_cmd = server_actions.add_parser(
        "deploy", help="deploy (or update) the plugin's Cloudflare server — Node.js and a signed-in "
                       "`npx --yes wrangler@4 login` needed; only if the teacher agrees")
    deploy_cmd.add_argument("--name", help="the Worker's and database's name (default: course.yaml's, "
                                           "else companion-<course code>)")
    deploy_cmd.add_argument("--origin", action="append", dest="origins",
                            help="a site whose pages may send, e.g. https://bgu-cse.github.io (repeatable; "
                                 "default: course.yaml's, else the students' repository's Pages site)")
    deploy_cmd.add_argument("--any-origin", action="store_true", help="let pages on any site send")
    deploy_cmd.add_argument("--account-id", help="the Cloudflare account, when the sign-in has several")
    deploy_cmd.add_argument("--course", help="course directory (default: search upward)")
    check_cmd = server_actions.add_parser(
        "check", help="test a server against the feedback contract (it sends test likes, course "
                      "'classkit-check')")
    check_cmd.add_argument("url", nargs="?", help="the server's address (default: course.yaml "
                                                  "companion.api_url)")
    check_cmd.add_argument("--origin", help="the site the pages are served from (default: from the course)")
    check_cmd.add_argument("--course", help="course directory (default: search upward)")

    feedback_cmd = subcommands.add_parser(
        "feedback",
        help="what students sent on a unit's companion page — likes and comments, question by "
             "question — read from the plugin's server with the teacher's Cloudflare sign-in",
    )
    feedback_cmd.add_argument("unit", type=int, help="the unit's number")
    feedback_cmd.add_argument("--course", help="course directory (default: search upward)")

    publish_cmd = subcommands.add_parser(
        "publish-companion",
        help="publish a unit's exported companion page to the students' GitHub repository, served by "
             "GitHub Pages — `gh auth login` needed; only if the teacher agrees",
    )
    publish_cmd.add_argument("unit", type=int, help="the unit's number")
    publish_cmd.add_argument("--repo", help="owner/name (default: course.yaml companion.repo)")
    publish_cmd.add_argument("--create", action="store_true",
                             help="create the repository, public, when it is not there — only if the "
                                  "teacher agrees")
    publish_cmd.add_argument("--course", help="course directory (default: search upward)")

    # The students' repository (D-058): the AI Mentor and everything published for students.
    students_cmd = subcommands.add_parser(
        "students", help="the students' GitHub repository: list what is new for it, and push what the teacher approved")
    students_actions = students_cmd.add_subparsers(dest="action", required=True)
    students_list = students_actions.add_parser(
        "list", help="compare the mentor, the companions and the units' documents with the repository; "
                     "pushes nothing")
    students_push = students_actions.add_parser(
        "push", help="push the list the teacher approved, by its plan number — `gh auth login` needed")
    students_push.add_argument("--plan", required=True, help="the number `classkit students list` gave")
    students_push.add_argument("--create", action="store_true",
                               help="create the repository, public, when it is not there — only if the teacher agrees")
    for command in (students_list, students_push):
        command.add_argument("--only", nargs="+", metavar="ID", help="only these of the list, e.g. mentor unit2/companion")
        command.add_argument("--replace", nargs="+", metavar="ID",
                             help="replace the repository's own files that are in the way of these — only on the "
                                  "teacher's word")
        command.add_argument("--repo", help="owner/name (default: course.yaml companion.repo)")
        command.add_argument("--course", help="course directory (default: search upward)")
    students_preview = students_actions.add_parser(
        "preview", help="write the repository as it would be into a folder on this computer: no GitHub, nothing public")
    students_preview.add_argument("--out", help="the folder (default: exports/students-preview/, beside course/)")
    students_preview.add_argument("--repo", help="owner/name (default: course.yaml companion.repo)")
    students_preview.add_argument("--course", help="course directory (default: search upward)")

    return parser


def report_scaffold(result: Result, root: Path) -> None:
    def display(path: Path) -> str:
        try:
            return path.relative_to(root).as_posix()
        except ValueError:
            return str(path)

    for path in result.created:
        print(f"  created  {display(path)}")
    for path in result.skipped:
        print(f"  exists   {display(path)}  (left untouched)")

    print(f"\n{len(result.created)} created, {len(result.skipped)} left untouched.")


def run_validate(args, framework_root: Path) -> int:
    course_root = find_course_root(Path(args.path) if args.path else None)
    course = load_course(course_root, framework_root)
    validator = Validator(course, framework_root)
    validator.run()

    # Alerts are printed first (spec §8.4): they are what the teacher should look at soonest,
    # even though only errors — broken data — fail the run.
    for finding in validator.ordered():
        print(finding)
        print()

    findings = validator.findings
    errors = [f for f in findings if f.level == "error"]
    alerts = [f for f in findings if f.level == "alert"]
    warnings = [f for f in findings if f.level == "warn"]

    units = len(course.units)
    goals = sum(len(session.data.get("goals") or []) for u in course.units for session in u.sessions)
    print(
        f"{course.config.get('title', 'course')} — {plural(units, 'unit')}, "
        f"{plural(goals, 'guiding question')}, {plural(len(course.items), 'assessment item')}"
        + (f", {len(course.homework)} homework" if course.homework else "")
    )
    print(f"{plural(len(alerts), 'alert')}, {plural(len(errors), 'error')}, "
          f"{plural(len(warnings), 'warning')}")

    # Accepted exceptions stop nagging, but are never invisible (spec §8.4).
    acceptances = validator.acceptances
    if acceptances:
        files = {a.path for a in acceptances}
        unused = sum(1 for a in acceptances if not a.suppressed)
        line = (
            f"{plural(len(validator.suppressed), 'finding')} suppressed by "
            f"{plural(len(acceptances), 'accepted exception')} in {plural(len(files), 'file')}"
        )
        if unused:
            line += f" ({unused} no longer {'matches' if unused == 1 else 'match'} anything)"
        print(line)

    if errors:
        return 1
    return 1 if (args.strict and (alerts or warnings)) else 0


def run_scaffold(args, framework_root: Path) -> int:
    if args.kind == "course":
        root = Path(args.path) if args.path else Path.cwd() / "course"
        result = scaffold_course(
            root,
            framework_root,
            code=args.code,
            title=args.title,
            institution=args.institution,
            instructor=args.instructor,
            units=args.units,
            methodology=args.methodology,
        )
        report_scaffold(result, root.parent)
        print("\nPut material that must not be committed (a published book, a solutions manual) "
              "in materials/source/private/ — it is gitignored.")
        if result.created:
            # The plugin loads the course rules when a session starts in a folder that holds a
            # course; a course created mid-session has none until the next start (C1, finding 12).
            print("\nNext: start a new Claude Code session (or type /clear) so the course rules load "
                  "— they are read only when a session starts.")
        # The rules protect every clone only if course/.gitignore is itself committed; a global
        # excludes file that ignores `.gitignore` is not rare (teacher test). Said now, not only
        # by `classkit doctor` later.
        ignored = doctor.gitignore_ignored(root)
        if ignored is not None:
            print(f"\nWARNING: {ignored.what}.\n  fix: {ignored.fix}")
        return 0

    course_root = find_course_root()

    if args.kind == "unit":
        result = scaffold_unit(course_root, framework_root, args.number, args.title)
    elif args.kind == "session":
        result = scaffold_session(
            course_root, framework_root, args.unit.upper(), args.number, args.title
        )
    elif args.kind == "homework":
        try:
            result = scaffold_homework(course_root, framework_root, args.units, args.number)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        report_scaffold(result, course_root.parent)
        missing = undeclared_class_tools(course_root)
        if missing:
            # An older course's course.yaml declares no tools: the starter classes name some
            # (`class_tools_declared` reports each until they are declared).
            print(f"\nNote: the item classes name tools course.yaml does not declare: {', '.join(missing)}. "
                  "Declare them under `tools:` in course.yaml (/class-kit:plan-homework offers to), or "
                  "take them out of the classes.")
        return 0
    else:
        result = scaffold_item(course_root, framework_root, args.unit.upper(), args.format,
                               args.item_class)

    report_scaffold(result, course_root.parent)
    return 0


def run_write(args) -> int:
    """`classkit write` — the one way agents and commands put content on disk.

    Exit codes: 0 written (or already identical), 3 refused because the target already
    has content. 3 is distinct from the generic failure code so a caller can tell
    "you must ask the teacher first" apart from "something broke".
    """
    content = (
        Path(args.source).read_text(encoding="utf-8")
        if args.source
        else sys.stdin.read()
    )

    if args.append and args.overwrite:
        print("error: --append and --overwrite are mutually exclusive", file=sys.stderr)
        return 2
    if args.diff:
        # Show the teacher a partial change before it is made (spec §8.6): nothing is written.
        changes = diff(Path(args.path), content)
        if changes:
            sys.stdout.write(changes if changes.endswith("\n") else changes + "\n")
        else:
            print(f"unchanged  {args.path}  (already holds exactly this content)")
        return 0
    if args.append:
        outcome = append(Path(args.path), content, dry_run=args.dry_run)
    else:
        outcome = write(
            Path(args.path), content, overwrite=args.overwrite, dry_run=args.dry_run
        )

    if outcome.refused:
        print(f"refused: {outcome.path}", file=sys.stderr)
        print(f"  {outcome.message}", file=sys.stderr)
        if outcome.preview:
            print("\n  what is there now:", file=sys.stderr)
            for line in outcome.preview.splitlines():
                print(f"    | {line}", file=sys.stderr)
        return 3

    print(f"{outcome.status}  {outcome.path}")
    return 0


def run_log(args) -> int:
    if args.date:
        try:
            datetime.date.fromisoformat(args.date)
        except ValueError:
            print(f"error: --date must be YYYY-MM-DD, not {args.date!r}", file=sys.stderr)
            return 2
    course_root = find_course_root(Path(args.course) if args.course else None)
    entry = log.Entry(
        title=args.title,
        changed=args.changed,
        why=args.why,
        files=args.files,
        date=args.date or "",
    )
    try:
        path = log.append(course_root, entry)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"logged  {path}")
    return 0


def run_ingest(args) -> int:
    course_root = find_course_root(Path(args.course) if args.course else None)
    if args.preflight:
        print(preflight_text(ingest.preflight(course_root, fetch=not args.no_fetch)))
        return 0
    report = ingest.run(
        course_root,
        overwrite=[i.upper() for i in args.overwrite],
        keep=[i.upper() for i in args.keep],
        fetch=not args.no_fetch,
    )
    print(run_text(report))
    # Every run that changes the course is a log entry (§8.8, D-039). /class-kit:ingest passes --no-log
    # and writes its own entry, which knows the why.
    summary = log_summary(report)
    if summary and not args.no_log:
        path = log.append(course_root, log.Entry(
            title="classkit ingest",
            changed=summary,
            why=args.why or "run by hand",
            files=["materials/manifest.yaml"],
        ))
        print(f"logged  {path}")
    # 3, like `classkit write`: "ask the teacher first", not "something broke".
    return 3 if report.refused else 0


def run_add_url(args) -> int:
    course_root = find_course_root(Path(args.course) if args.course else None)
    try:
        path = linkfile.add_url(course_root / SOURCE_DIR, args.url, args.note)
    except linkfile.BadURL as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"added  {args.url.strip()}  → {path.relative_to(course_root.parent).as_posix()}")
    print("  Run /class-kit:ingest (or `classkit ingest`) to record it as a material.")
    return 0


def run_material(args) -> int:
    course_root = find_course_root(Path(args.course) if args.course else None)
    try:
        if args.action == "set":
            units = [] if args.no_units else (list(args.units) if args.units else None)
            roles = [] if args.no_roles else (list(args.roles) if args.roles else None)
            record = ingest.set_fields(course_root, args.id.upper(), kind=args.kind, units=units,
                                       title=args.title, audience=args.audience, roles=roles)
            shown_units = record.get("units") or []
            shown_units = shown_units if isinstance(shown_units, str) else ",".join(shown_units) or "-"
            print(f"{record['id']}  kind={record.get('kind')}  units={shown_units}"
                  f"  audience={record.get('audience') or 'student'}"
                  f"  roles={','.join(record.get('roles') or []) or '-'}  title={record.get('title')!r}")
        elif args.action == "merge":
            record = ingest.merge(course_root, args.id.upper(), args.into.upper())
            print(f"merged {args.id.upper()} into {record['id']}: sources {', '.join(record['sources'])}")
            print(f"  {args.id.upper()} is retired; anchors stay those of {record['canonical']}.")
        elif args.action == "remove":
            record = ingest.remove(course_root, args.id.upper())
            print(f"removed {record['id']} ({record.get('title')}): marked removed_at {record['removed_at']}; "
                  "its record and index are kept, so anything citing it is reported.")
        elif args.action == "apply":
            text = (Path(args.source).read_text(encoding="utf-8") if args.source
                    else sys.stdin.read())
            try:
                entries = yaml.safe_load(text)
            except yaml.YAMLError as exc:
                raise ingest.MaterialError(f"not valid YAML: {exc}") from exc
            results = ingest.apply_all(course_root, entries or [])
            # Every field set is echoed, unchanged ones marked, so the teacher sees what was
            # confirmed as well as what changed (teacher test: `kind` was silent when already so).
            for material_id, fields, changed in results:
                shown = "  ".join(
                    f"{k}={','.join(v) if isinstance(v, list) else v}"
                    + ("" if k in changed else " (unchanged)") for k, v in fields.items()
                )
                print(f"{material_id}  {shown}")
            changes = sum(1 for _id, _fields, changed in results if changed)
            rest = len(results) - changes
            print(f"{changes} material{'' if changes == 1 else 's'} changed, {rest} already so.")
    except ingest.MaterialError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


def run_doctor(args) -> int:
    course_root = find_course_root(Path(args.course) if args.course else None)
    try:
        framework_root = find_framework_root(course_root)
    except LayoutError:
        framework_root = None
    lines = doctor.diagnose(course_root, framework_root)
    print(doctor.report(lines))
    return 1 if any(line.status == doctor.ACTION for line in lines) else 0


def run_approve(args) -> int:
    if args.date:
        try:
            datetime.date.fromisoformat(args.date)
        except ValueError:
            print(f"error: --date must be YYYY-MM-DD, not {args.date!r}", file=sys.stderr)
            return 2
    if args.what in ("unit", "homework") and args.number is None:
        print(f"error: which {args.what}? `classkit approve {args.what} N --stage planned|built`",
              file=sys.stderr)
        return 2
    if args.what == "companion" and (args.number is None or args.stage):
        print("error: `classkit approve companion N` — the unit's number, and no stage", file=sys.stderr)
        return 2
    if args.what == "homework" and args.stage == "designed":
        print("error: a homework's stages are planned and built", file=sys.stderr)
        return 2
    if args.what == "syllabus" and (args.number is not None or args.stage):
        print("error: the syllabus has no number and no stage — `classkit approve syllabus`", file=sys.stderr)
        return 2
    course_root = find_course_root(Path(args.course) if args.course else None)
    try:
        if args.what == "unit":
            approval = approve.approve_unit(course_root, args.number, stage=args.stage, on=args.date,
                                            dry_run=args.diff, why=args.why or "")
        elif args.what == "companion":
            approval = approve.approve_companion(course_root, args.number, on=args.date, dry_run=args.diff,
                                                 why=args.why or "")
        elif args.what == "homework":
            approval = approve.approve_homework(course_root, args.number, stage=args.stage, on=args.date,
                                                dry_run=args.diff, why=args.why or "")
        else:
            approval = approve.approve_syllabus(course_root, on=args.date, dry_run=args.diff,
                                                why=args.why or "")
    except approve.ApproveError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    shown = approval.path.relative_to(course_root).as_posix()
    stage = f" as {approval.stage}" if approval.stage else ""
    if approval.already:
        print(f"unchanged  {shown}  (already approved{stage} {approval.on}; "
              "not edited since — nothing to record)")
        return 0
    sys.stdout.write(approval.changes if approval.changes.endswith("\n") else approval.changes + "\n")
    if args.diff:
        print(f"(nothing written — run without --diff to record the approval{stage})")
        return 0
    print(f"approved   {shown}{stage}  on {approval.on}, {approval.hash[:15]}…")
    print(f"logged     {course_root / log.LOG_FILE}")
    return 0


def run_status(args) -> int:
    course_root = find_course_root(Path(args.course) if args.course else None)
    try:
        framework_root = find_framework_root(course_root)
    except LayoutError:
        framework_root = None
    print(status.report(status.status(course_root, framework_root)))
    return 0


def run_export_quiz(args) -> int:
    course_root = find_course_root(Path(args.course) if args.course else None)
    framework_root = find_framework_root(course_root)
    course = load_course(course_root, framework_root)
    out = Path(args.out) if args.out else course_root.parent / "exports" / "quizzes"
    try:
        outcomes = quiz_export.export(course, args.unit, out, script=args.script, slides=args.slides,
                                      links=args.link, overwrite=args.overwrite)
    except quiz_export.ExportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    refused = [o for o in outcomes if o.refused]
    for outcome in outcomes:
        if outcome.refused:
            print(f"refused: {outcome.path}\n  {outcome.message}", file=sys.stderr)
        else:
            print(f"{outcome.status}  {outcome.path}")
    if args.script and not any(o.refused for o in outcomes if o.path.suffix == ".gs"):
        print("\nThe script holds the answer key: share the forms, never the script. Run it once at "
              "https://script.google.com (instructions at its top); it prints each version's link.")
    return 3 if refused else 0


def run_export_companion(args) -> int:
    course_root = find_course_root(Path(args.course) if args.course else None)
    framework_root = find_framework_root(course_root)
    course = load_course(course_root, framework_root)
    out = Path(args.out) if args.out else course_root.parent / "exports" / "companion" / f"U{args.unit:02d}"
    try:
        page, outcomes = companion_export.export(course, args.unit, out, notebooklm=args.notebooklm,
                                                 overwrite=args.overwrite)
    except companion_export.ExportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    refused = [o for o in outcomes if o.refused]
    for outcome in outcomes:
        if outcome.refused:
            print(f"refused: {outcome.path}\n  {outcome.message}", file=sys.stderr)
        else:
            print(f"{outcome.status}  {outcome.path}")
    print("\nTime, as a student following the page spends it:")
    for line in companion_export.time_report(page):
        print(f"  {line}")
    if page.pending:
        print("\nLeft out until they are there (pending):")
        for line in page.pending:
            print(f"  {line}")
    if page.notes:
        print("\nNotes:")
        for line in page.notes:
            print(f"  {line}")
    feedback = "shown, sent to " + page.settings["api_url"] if page.settings.get("api_url") else \
        "hidden — course.yaml names no server (companion.api_url)"
    print(f"\nLikes, ratings and comments: {feedback}.")
    return 3 if refused else 0


def run_add_media(args) -> int:
    course_root = find_course_root(Path(args.course) if args.course else None)
    framework_root = find_framework_root(course_root)
    course = load_course(course_root, framework_root)
    try:
        src, outcome, seconds = companion_export.add_media(course, Path(args.file), args.name,
                                                           overwrite=args.overwrite)
    except companion_export.ExportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if outcome.refused:
        print(f"refused: {outcome.path}\n  {outcome.message}", file=sys.stderr)
        return 3
    length = f", {seconds / 60:.1f} min long" if seconds is not None else ""
    print(f"{outcome.status}  {outcome.path}\nsrc: {src}{length}")
    return 0


def _course(args):
    course_root = find_course_root(Path(args.course) if args.course else None)
    return load_course(course_root, find_framework_root(course_root))


def _server_origin(course, given: str | None) -> str | None:
    """The site a check sends from: the one given, else the first allowed, else the repository's."""
    if given:
        return given
    allowed = course.companion_server.get("allowed_origins") or []
    if allowed:
        return str(allowed[0])
    repo = course.companion_settings.get("repo")
    return companion_server.pages_origin(repo) if repo else None


def _report_findings(findings) -> bool:
    mark = {True: "ok  ", False: "FAIL", None: "note"}
    for finding in findings:
        print(f"  {mark[finding.ok]}  {finding.text}")
    return all(finding.ok is not False for finding in findings)


def run_server(args) -> int:
    if args.action == "check" and args.url and args.origin:
        course = None             # a server and its site given: no course needed
    else:
        course = _course(args)
    try:
        if args.action == "check":
            url = args.url or course.companion_settings.get("api_url")
            if not url:
                print("error: no server to check — give its address, or set course.yaml companion.api_url",
                      file=sys.stderr)
                return 2
            print(f"Checking {url} against the feedback contract:")
            origin = args.origin if course is None else _server_origin(course, args.origin)
            good = _report_findings(companion_server.check(url, origin=origin))
            print("\nIt accepts what the page sends." if good else
                  "\nThe page could not use it as it is: see FAIL above.")
            return 0 if good else 3
        if args.any_origin:
            origins = []
        elif args.origins:
            origins = args.origins
        elif "allowed_origins" in course.companion_server:
            origins = None
        elif course.companion_settings.get("repo"):
            origins = [companion_server.pages_origin(course.companion_settings["repo"])]
        else:
            origins = []
        deployment = companion_server.deploy(course, name=args.name, origins=origins,
                                             account_id=args.account_id)
    except companion_server.ServerError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for step in deployment.steps:
        print(f"  {step}")
    allowed = ", ".join(deployment.origins) or "any site"
    print(f"\nPages may send from: {allowed}.")
    print(f"Checking {deployment.url} against the feedback contract:")
    good = _report_findings(companion_server.check(deployment.url, origin=(deployment.origins or [None])[0],
                                                   attempts=6, wait=5))
    print("\nRecord in course.yaml, under `companion:` (with the teacher's OK, through `classkit write`):")
    block = yaml.safe_dump(deployment.settings(), sort_keys=False, allow_unicode=True)
    print("".join(f"  {line}\n" for line in block.splitlines()), end="")
    return 0 if good else 3


def _short(text: str, width: int = 96) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[:width - 1].rstrip() + "…"


def run_feedback(args) -> int:
    course = _course(args)
    try:
        page = companion_export.load_page(course, args.unit)
        unit_id, title, sessions = page.unit_id, page.title, page.sessions
    except companion_export.ExportError:
        unit_id, title, sessions = f"U{args.unit:02d}", "", []
    try:
        feedback = companion_server.read_feedback(course, unit_id)
    except companion_server.ServerError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Feedback on unit {args.unit}{', ' + title if title else ''} — from {feedback.browsers} "
          f"browser{'' if feedback.browsers == 1 else 's'} (each rates a block once):")

    def blocks_of(part) -> dict[str, str]:
        """item key → what the student saw: "Read: Cost times count" — as the page numbers them."""
        names = {}
        for prefix, items, extra in (("", part.items, ""), ("m", part.more, "Go further, ")):
            for n, item in enumerate(items, 1):
                kind = companion_export.KIND_LABEL.get(item.get("kind"), "Block")
                title = item.get("title") or (item.get("text") or item.get("body") or "")
                names[f"{part.goal_id}-{prefix}{n}"] = f"{extra}{kind}: {_short(title, 60)}"
        return names

    def show(goal_id: str, label: str, part=None) -> None:
        got = feedback.goals.get(goal_id)
        print(f"\n  {label}  ({goal_id})")
        if not got:
            print("     nothing yet")
            return
        names = blocks_of(part) if part else {}
        for item in sorted(got.blocks, key=lambda k: list(names).index(k) if k in names else 999):
            ratings = got.blocks[item]
            print(f"     {names.get(item, item)} — rated {sum(ratings) / len(ratings):.1f} of 5 by {len(ratings)}")
        line = []
        if got.helpful or got.not_helpful:
            line.append(f"helpful {got.helpful} · not helpful {got.not_helpful}")
        if got.ratings:
            line.append(f"the whole part rated {got.average:.1f} of 5 by {len(got.ratings)}")
        if line:
            print("     " + " · ".join(line) + " (an earlier page)")
        for when, text in got.comments:
            print(f"     “{_short(text, 400)}” ({when})")

    seen = set()
    for session in sessions:
        if not session.parts:
            continue
        print(f"\nSession {session.number} · {session.title}")
        for number, part in enumerate(session.parts, 1):
            show(part.goal_id, f"Q{number} {_short(part.prompt)}", part)
            seen.add(part.goal_id)
    others = sorted(set(feedback.goals) - seen)
    if others:
        print("\nOn questions no longer on the page:")
        for goal_id in others:
            show(goal_id, goal_id)
    if not feedback.goals:
        print("\nNo likes, ratings or comments yet.")
    return 0


def run_publish_companion(args) -> int:
    course = _course(args)
    try:
        publication = companion_publish.publish(course, args.unit, repo=args.repo, create=args.create)
    except companion_publish.PublishError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for step in publication.steps:
        print(f"  {step}")
    print(f"\nThe page: {publication.page_url}")
    if publication.notes:
        print("\nNotes:")
        for note in publication.notes:
            print(f"  {note}")
    settings = course.companion_settings
    wanted = {"repo": publication.repo, "site_url": publication.site_url}
    if any(settings.get(key) != value for key, value in wanted.items()):
        print("\nRecord in course.yaml, under `companion:` (with the teacher's OK, through `classkit write`):")
        for key, value in wanted.items():
            print(f"  {key}: {value}")
    return 0


def run_students(args) -> int:
    course = _course(args)
    try:
        if args.action == "list":
            print(students_repo.dump(students_repo.listing(course, repo=args.repo, only=args.only, replace=args.replace)))
            return 0
        if args.action == "preview":
            out = Path(args.out) if args.out else course.root.parent / students_repo.PREVIEW
            plan = students_repo.preview(course, out, repo=args.repo)
            print(f"{len([p for p in out.rglob('*') if p.is_file()])} file(s) in {out} — on this computer only.")
            for line in [*(f"refused: {x}" for x in plan.refused), *(f"note: {x}" for x in plan.notes)]:
                print(f"  {line}")
            return 0
        _, publication = students_repo.push(course, args.plan, repo=args.repo, only=args.only, replace=args.replace,
                                            create=args.create)
    except companion_publish.PublishError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for step in publication.steps:
        print(f"  {step}")
    print(f"\nFor students: https://github.com/{publication.repo}\nThe site: {publication.site_url}")
    for note in publication.notes:
        print(f"  {note}")
    settings = course.companion_settings
    wanted = {"repo": publication.repo, "site_url": publication.site_url}
    if (course.root / students_repo.MENTOR).is_file():
        wanted["agent_repo_url"] = f"https://github.com/{publication.repo}"
    if any(settings.get(key) != value for key, value in wanted.items()):
        print("\nRecord in course.yaml, under `companion:` (with the teacher's OK, through `classkit write`):")
        for key, value in wanted.items():
            print(f"  {key}: {value}")
    return 0


def use_utf8() -> None:
    """Read and write UTF-8 whatever the console's code page. On Windows a piped stream — the way
    Claude Code runs `classkit` — is otherwise in the code page (cp1252, cp1256, …): printing `→`
    crashes, em dashes arrive garbled, and text piped into `classkit write` is decoded wrongly."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass


def main(argv: list[str] | None = None) -> int:
    use_utf8()
    args = build_parser().parse_args(argv)

    try:
        if args.command == "write":
            return run_write(args)
        if args.command == "log":
            return run_log(args)
        if args.command == "ingest":
            return run_ingest(args)
        if args.command == "add-url":
            return run_add_url(args)
        if args.command == "material":
            return run_material(args)
        if args.command == "doctor":
            return run_doctor(args)
        if args.command == "approve":
            return run_approve(args)
        if args.command == "status":
            return run_status(args)
        if args.command == "export-quiz":
            return run_export_quiz(args)
        if args.command == "export-companion":
            return run_export_companion(args)
        if args.command == "add-media":
            return run_add_media(args)
        if args.command == "server":
            return run_server(args)
        if args.command == "students":
            return run_students(args)
        if args.command == "publish-companion":
            return run_publish_companion(args)
        if args.command == "feedback":
            return run_feedback(args)
        framework_root = find_framework_root()
        if args.command == "validate":
            return run_validate(args, framework_root)
        return run_scaffold(args, framework_root)
    except (LayoutError, FrontMatterError, FileNotFoundError, ManifestError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
