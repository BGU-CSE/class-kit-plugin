"""`classkit export-quiz` (D-056): the forms script and the slides of a unit's entry quiz.

The Apps Script is checked for what it carries — every item, its key, the "I don't know" choice —
and not run: it needs a Google account. Its logic is plain enough to read; it was run against a
stub of FormApp by hand.
"""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from classkit import quiz_export
from classkit.cli import main
from classkit.model import load_course
from classkit.scaffold import scaffold_course, scaffold_item, scaffold_unit
from classkit.write import write

FRAMEWORK_ROOT = Path(__file__).resolve().parents[1] / "plugin"

QUIZ = [
    (1, "easy", "U01-S01-G1"), (1, "hard", "U01-S02-G1"),
    (2, "easy", "U01-S01-G2"), (2, "hard", "U01-S02-G2"),
    (3, "easy", "U01-S03-G1"), (3, "hard", "U01-S04-G1"),
]
LINKS = ["1=https://forms.gle/one", "2=https://forms.gle/two", "3=https://forms.gle/three"]


def item_path(root: Path, number: int) -> Path:
    return root / "assessments" / "items" / f"U01-I{number:02d}.md"


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, f"fixture drifted: {old!r} not found in {path.name}"
    path.write_text(text.replace(old, new), encoding="utf-8")


@pytest.fixture
def course_root(tmp_path: Path) -> Path:
    root = tmp_path / "repo" / "course"
    scaffold_course(root, FRAMEWORK_ROOT, code="T-1", title="Test Course", institution="U",
                    instructor="", units=3, methodology="question-driven-25")
    scaffold_unit(root, FRAMEWORK_ROOT, 1, "First Unit")
    for number, (version, difficulty, goal) in enumerate(QUIZ, start=1):
        scaffold_item(root, FRAMEWORK_ROOT, "U01")
        path = item_path(root, number)
        edit(path, "quiz_group: 1", f"quiz_group: {version}")
        edit(path, "difficulty: medium", f"difficulty: {difficulty}")
        edit(path, "guiding_questions: [U01-S01-G1]", f"guiding_questions: [{goal}]")
        edit(path, 'stem: "TODO"', f'stem: "Stem of item {number}?"')
        text = path.read_text(encoding="utf-8")
        for label in "ABCD":
            text = text.replace('    text: "TODO"', f'    text: "Choice {label} of item {number}"', 1)
        path.write_text(text, encoding="utf-8")
    return root


def quiz(course_root: Path) -> quiz_export.Quiz:
    return quiz_export.load_quiz(load_course(course_root, FRAMEWORK_ROOT), 1)


def course(course_root: Path):
    return load_course(course_root, FRAMEWORK_ROOT)


# -- the quiz, by version ----------------------------------------------------------------

def test_the_quiz_is_read_by_version(course_root: Path):
    found = quiz(course_root)
    assert {v: [i.id for i in items] for v, items in found.versions.items()} == {
        1: ["U01-I01", "U01-I02"], 2: ["U01-I03", "U01-I04"], 3: ["U01-I05", "U01-I06"]}


def test_a_unit_without_quiz_items_cannot_be_exported(course_root: Path):
    for path in (course_root / "assessments" / "items").glob("*.md"):
        path.unlink()
    with pytest.raises(quiz_export.ExportError, match="no entry-quiz item"):
        quiz(course_root)


# -- the forms script --------------------------------------------------------------------

def test_the_script_makes_an_answer_sheet_with_every_key_and_i_dont_know(course_root: Path):
    script = quiz_export.apps_script(quiz(course_root), 1)
    # The questions are on the board: no stem, no choice's text — letters only.
    assert "Stem of item" not in script and "Choice A of item" not in script
    assert script.count('"title": "Question 1"') == 3 and script.count('"title": "Question 2"') == 3
    assert script.count('"text": "A"') == 6 and script.count('"text": "D"') == 6
    assert script.count('"text": "E — I don\'t know"') == 6
    assert script.count('"correct": true') == 6  # one key per item; "I don't know" never correct
    assert "function makeForms()" in script and "setIsQuiz(true)" in script


def test_without_the_dont_know_setting_there_is_no_such_choice(course_root: Path):
    with (course_root / "course.yaml").open("a", encoding="utf-8") as handle:
        handle.write("\nin_class:\n  quiz:\n    dont_know_choice: false\n")
    script = quiz_export.apps_script(quiz(course_root), 1)
    assert "I don't know" not in script and '"text": "D"' in script


def test_the_script_refuses_an_item_without_a_key(course_root: Path):
    edit(item_path(course_root, 2), "correct: true", "correct: false")
    with pytest.raises(quiz_export.ExportError, match="U01-I02 has no choice marked correct"):
        quiz_export.apps_script(quiz(course_root), 1)


def test_the_script_refuses_a_multiple_choice_item_with_two_keys(course_root: Path):
    text = item_path(course_root, 3).read_text(encoding="utf-8")
    item_path(course_root, 3).write_text(text.replace("correct: false", "correct: true", 1), encoding="utf-8")
    with pytest.raises(quiz_export.ExportError, match="U01-I03 is multiple-choice but marks 2"):
        quiz_export.apps_script(quiz(course_root), 1)


# -- the slides --------------------------------------------------------------------------

def test_each_versions_pptx_opens_with_the_qr_code_then_its_items_without_the_key(course_root: Path):
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    found = quiz(course_root)
    deck = Presentation(io.BytesIO(quiz_export.slides_pptx(found, 2, "https://forms.gle/two")))
    slides = list(deck.slides)
    assert len(slides) == 2
    assert any(shape.shape_type == MSO_SHAPE_TYPE.PICTURE for shape in slides[0].shapes)
    first = " ".join(s.text_frame.text for s in slides[0].shapes if s.has_text_frame)
    assert "version 2" in first and "https://forms.gle/two" in first and "5 minutes" in first
    second = " ".join(s.text_frame.text for s in slides[1].shapes if s.has_text_frame)
    assert "Stem of item 3?" in second and "Stem of item 4?" in second and "Stem of item 1?" not in second
    assert "Choice A of item 3" in second and "E. I don't know" in second
    assert "correct" not in second.lower() and "misconception" not in second.lower()


def test_the_html_slides_hold_the_qr_code_and_items_without_the_key(course_root: Path):
    page = quiz_export.slides_html(quiz(course_root), 1, "https://forms.gle/one")
    assert "data:image/png;base64," in page and "https://forms.gle/one" in page
    assert "Stem of item 1?" in page and "I don&#x27;t know" in page
    assert "correct" not in page.lower() and "misconception" not in page.lower()


def test_the_html_slides_print_as_16_9_pages(course_root: Path):
    page = quiz_export.slides_html(quiz(course_root), 1, "https://forms.gle/one")
    assert "@page { size: 13.333in 7.5in; margin: 0; }" in page


@pytest.mark.skipif(quiz_export.find_browser() is None, reason="needs Edge or Chrome")
def test_a_pdf_is_printed_by_a_browser_one_slide_a_page(course_root: Path):
    from pypdf import PdfReader

    out = course_root.parent / "pdf"
    quiz_export.export(course(course_root), 1, out, script=False, slides="pdf", links=LINKS)
    reader = PdfReader(out / "U01-quiz-v2.pdf")
    assert len(reader.pages) == 2  # the QR code, then the version's two items
    box = reader.pages[0].mediabox
    assert abs(float(box.width) / float(box.height) - 16 / 9) < 0.01
    assert "Stem of item 3?" in reader.pages[1].extract_text()


def test_every_version_needs_its_link(course_root: Path):
    with pytest.raises(quiz_export.ExportError, match="no form link for version 2, 3"):
        quiz_export.parse_links(quiz(course_root), ["1=https://forms.gle/one"])


def test_a_link_that_is_not_one_is_refused(course_root: Path):
    with pytest.raises(quiz_export.ExportError, match="give a version and the form's link"):
        quiz_export.parse_links(quiz(course_root), ["1=forms.gle/one"])


def test_a_pdf_without_a_browser_or_libreoffice_says_what_to_do_instead(course_root: Path, monkeypatch):
    monkeypatch.setattr(quiz_export.shutil, "which", lambda name: None)
    monkeypatch.setattr(quiz_export, "BROWSER_PATHS", ())
    with pytest.raises(quiz_export.ExportError, match="Edge or Chrome.*LibreOffice.*PowerPoint"):
        quiz_export.export(course(course_root), 1, course_root.parent / "out", script=False,
                           slides="pdf", links=LINKS)


# -- writing: through the write path -------------------------------------------------------

def test_the_export_writes_its_files_and_refuses_to_replace_them(course_root: Path):
    out = course_root.parent / "exports" / "quizzes"
    first = quiz_export.export(course(course_root), 1, out, script=True, slides="pptx", links=LINKS)
    assert [o.status for o in first] == ["created"] * 4
    assert sorted(p.name for p in out.iterdir()) == [
        "U01-quiz-forms.gs", "U01-quiz-v1.pptx", "U01-quiz-v2.pptx", "U01-quiz-v3.pptx"]
    before = (out / "U01-quiz-forms.gs").read_text(encoding="utf-8")
    # A new key changes the answer sheet (a new stem would not: the stem is on the board).
    path = item_path(course_root, 1)
    text = path.read_text(encoding="utf-8").replace("correct: true", "correct: KEY", 1)
    text = text.replace("correct: false", "correct: true", 1).replace("correct: KEY", "correct: false", 1)
    path.write_text(text, encoding="utf-8")
    again = quiz_export.export(course(course_root), 1, out, script=True, slides=None, links=[])
    assert [o.status for o in again] == ["refused"]
    assert (out / "U01-quiz-forms.gs").read_text(encoding="utf-8") == before
    replaced = quiz_export.export(course(course_root), 1, out, script=True, slides=None, links=[],
                                  overwrite=True)
    assert [o.status for o in replaced] == ["replaced"]


def test_nothing_is_written_when_a_link_is_missing(course_root: Path):
    out = course_root.parent / "exports" / "quizzes"
    with pytest.raises(quiz_export.ExportError):
        quiz_export.export(course(course_root), 1, out, script=True, slides="html", links=LINKS[:1])
    assert not out.exists()


def test_the_write_path_takes_bytes_with_the_same_guarantee(tmp_path: Path):
    path = tmp_path / "deck.pptx"
    assert write(path, b"\x00one").status == "created"
    assert write(path, b"\x00one").status == "unchanged"
    assert write(path, b"\x00two").status == "refused"
    assert path.read_bytes() == b"\x00one"
    assert write(path, b"\x00two", overwrite=True).status == "replaced"


# -- the command line ----------------------------------------------------------------------

def test_the_command_line_exports_and_exits_by_what_happened(course_root: Path, monkeypatch, capsys):
    monkeypatch.chdir(course_root)
    links = [arg for pair in LINKS for arg in ("--link", pair)]
    assert main(["export-quiz", "1", "--script", "--slides", "html", *links]) == 0
    assert "share the forms, never the script" in capsys.readouterr().out
    assert (course_root.parent / "exports" / "quizzes" / "U01-quiz-v3.html").is_file()
    edit(item_path(course_root, 6), "Stem of item 6?", "Changed?")
    assert main(["export-quiz", "1", "--slides", "html", *links]) == 3      # refused: ask first
    assert main(["export-quiz", "1", "--slides", "html", "--link", LINKS[0]]) == 2  # a link missing
    assert main(["export-quiz", "1"]) == 2                                  # nothing asked for
