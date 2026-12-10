"""The entry quiz's export (D-056): `classkit export-quiz`.

Two outputs, for each version of a unit's quiz (one version per group that meets separately):

* **the forms script** — a Google Apps Script the teacher runs once, with the account that should
  own the forms. It creates one Google Form per version, in quiz mode, and prints each form's link.
  A form is an **answer sheet**: the questions are on the board, so it asks "Question 1", "Question
  2" … with the choices' letters only, keyed from the item files (`correct: true`) — so the script
  holds the key, but no stem and no choice's text.
* **the slides** — per version, slide 1 the form's QR code and link, then the version's items with
  their choices, two to a slide. A slide never shows which choice is correct. PPTX or HTML, its
  pages slide-shaped (16:9); PDF is the HTML printed by Edge or Chrome, or failing both, the PPTX
  converted by LibreOffice.

When the quiz settings ask for it (`dont_know_choice`), every choice item gets an extra
"I don't know" choice, in the forms and on the slides; it is never in the item file, and never
correct. Every file is written through the write path (invariant 5): an existing one is replaced
only with `overwrite`.
"""

from __future__ import annotations

import base64
import datetime
import html
import io
import json
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .model import Course, Doc
from .write import WriteOutcome, write

DONT_KNOW = "I don't know"
SLIDE_FORMATS = ("pptx", "pdf", "html")
#: The formats the forms script turns into a question: a choice item, its key from `correct`.
CHOICE_FORMATS = ("multiple-choice", "multiple-select", "true-false")


class ExportError(Exception):
    """The quiz cannot be exported as asked; the message says why and what to do."""


@dataclass
class Quiz:
    unit_id: str
    course_title: str
    settings: dict
    #: version number → its items, in id order
    versions: dict[int, list[Doc]] = field(default_factory=dict)

    @property
    def dont_know(self) -> bool:
        return bool(self.settings.get("dont_know_choice"))

    def title(self, version: int) -> str:
        return f"{self.course_title} — {self.unit_id} entry quiz — version {version}"


def load_quiz(course: Course, unit_number: int) -> Quiz:
    """The unit's entry-quiz items (`usage: [in-class-quiz]`), by version (`quiz_group`; none: 1)."""
    unit_id = f"U{unit_number:02d}"
    if not any(unit.id == unit_id for unit in course.units):
        raise ExportError(f"{unit_id} is not a unit of this course.")
    items = sorted((i for i in course.items if i.data.get("unit") == unit_id
                    and "in-class-quiz" in (i.data.get("usage") or [])), key=lambda i: i.id)
    if not items:
        raise ExportError(f"{unit_id} has no entry-quiz item to export — "
                          f"/class-kit:build-unit {unit_number} quiz writes them.")
    versions: dict[int, list[Doc]] = {}
    for item in items:
        version = item.data.get("quiz_group") or 1
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            raise ExportError(f"{item.id}: `quiz_group` must be a version number from 1, "
                              f"not {version!r}.")
        versions.setdefault(version, []).append(item)
    return Quiz(unit_id, str(course.config.get("title") or "Course"), course.quiz_settings,
                dict(sorted(versions.items())))


def choices_of(quiz: Quiz, item: Doc) -> list[dict]:
    """An item's choices as shown and asked: label, text, correct — plus "I don't know" when the
    settings ask for it. An item without choices has none."""
    raw = item.data.get("choices")
    if not isinstance(raw, list) or not raw:
        return []
    choices = [{"label": str(c.get("label", "")), "text": str(c.get("text", "")),
                "correct": bool(c.get("correct"))} for c in raw if isinstance(c, dict)]
    if quiz.dont_know:
        used = {c["label"].upper() for c in choices}
        label = next((chr(code) for code in range(ord("A"), ord("Z") + 1) if chr(code) not in used), "?")
        choices.append({"label": label, "text": DONT_KNOW, "correct": False})
    return choices


# -- the forms script ----------------------------------------------------------------------

def check_keys(quiz: Quiz) -> None:
    """The forms are graded by their keys: every item needs choices, and a key that says one
    thing — one correct choice (several only for multiple-select)."""
    problems = []
    for items in quiz.versions.values():
        for item in items:
            fmt = item.data.get("format")
            if fmt not in CHOICE_FORMATS or not item.data.get("choices"):
                problems.append(f"{item.id} is {fmt!r}: the forms script makes choice items only "
                                f"({', '.join(CHOICE_FORMATS)}).")
                continue
            correct = [c for c in item.data["choices"] if isinstance(c, dict) and c.get("correct")]
            if not correct:
                problems.append(f"{item.id} has no choice marked correct.")
            elif len(correct) > 1 and fmt != "multiple-select":
                problems.append(f"{item.id} is {fmt} but marks {len(correct)} choices correct.")
    if problems:
        raise ExportError("the forms cannot be keyed:\n  " + "\n  ".join(problems))


def answer_sheet_choice(choice: dict) -> str:
    """A choice as the form shows it: its letter only — the slide on the board has its text. The
    "I don't know" choice keeps its words, as it is the same in every item."""
    return f"{choice['label']} — {DONT_KNOW}" if choice["text"] == DONT_KNOW else choice["label"]


def apps_script(quiz: Quiz, unit_number: int, today: datetime.date | None = None) -> str:
    """The Apps Script that creates one Google Form per version — an answer sheet, the questions
    being on the board — and logs each form's link."""
    check_keys(quiz)
    today = today or datetime.date.today()
    data = {
        "versions": [
            {
                "number": version,
                "title": quiz.title(version),
                "items": [
                    # Numbered as on the slide; the item's id is for the teacher reading the script.
                    {"id": item.id, "title": f"Question {number}",
                     "checkbox": item.data.get("format") == "multiple-select",
                     "choices": [{"text": answer_sheet_choice(c), "correct": c["correct"]}
                                 for c in choices_of(quiz, item)]}
                    for number, item in enumerate(items, start=1)
                ],
            }
            for version, items in quiz.versions.items()
        ]
    }
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    # U+2028/2029 are valid in JSON but end a line in older JavaScript; escape them.
    payload = payload.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    links = " ".join(f"--link {v}=<link>" for v in quiz.versions)
    return f"""/**
 * {quiz.course_title} — {quiz.unit_id} entry quiz: one Google Form per version.
 * Written by `classkit export-quiz {unit_number} --script` on {today.isoformat()}.
 * It holds the answer key: share the forms, never this script.
 *
 * Run it once, signed in with the account that should own the forms (best: the course's or the
 * university's account):
 *   1. Open https://script.google.com and choose "New project".
 *   2. Replace everything in the editor with this file, and save.
 *   3. Choose the function makeForms and press Run; allow access when Google asks.
 *   4. The execution log lists each version's link. Give them back to Claude, or run
 *        classkit export-quiz {unit_number} --slides pptx {links}
 *
 * Each form is an answer sheet: the questions are on the board, and the form asks "Question 1",
 * "Question 2" … with the choices' letters only. It is a quiz: every answer is required and worth
 * one point, its key set, so Google Forms marks each response. Running it again creates new forms;
 * it never changes the old ones.
 */

// Students type their email, so the responses show who answered (no Google sign-in needed).
// Set it to false for an anonymous quiz.
const COLLECT_EMAIL = true;

const QUIZ = {payload};

function makeForms() {{
  QUIZ.versions.forEach(function (version) {{
    const form = FormApp.create(version.title);
    form.setIsQuiz(true);
    form.setCollectEmail(COLLECT_EMAIL);
    form.setDescription('Answer the questions shown on the board.');
    version.items.forEach(function (item) {{
      const question = item.checkbox ? form.addCheckboxItem() : form.addMultipleChoiceItem();
      question.setTitle(item.title).setRequired(true).setPoints(1);
      question.setChoices(item.choices.map(function (choice) {{
        return question.createChoice(choice.text, choice.correct);
      }}));
    }});
    // Newer forms start unpublished: publish this one so students can open it.
    if (typeof form.setPublished === 'function') {{
      form.setPublished(true);
    }}
    let link = form.getPublishedUrl();
    try {{
      link = form.shortenFormUrl(link);
    }} catch (error) {{
      // the long link works as well
    }}
    Logger.log('version ' + version.number + ': ' + link + '   (edit: ' + form.getEditUrl() + ')');
  }});
}}
"""


# -- the slides ----------------------------------------------------------------------------

LINK = re.compile(r"^https?://\S+$")


def parse_links(quiz: Quiz, given: list[str]) -> dict[int, str]:
    """`V=URL` pairs → {version: url}; every version of the quiz needs one."""
    links: dict[int, str] = {}
    for pair in given:
        number, _, url = pair.partition("=")
        if not number.strip().isdigit() or not LINK.match(url.strip()):
            raise ExportError(f"--link {pair!r}: give a version and the form's link, "
                              "e.g. --link 1=https://forms.gle/…")
        links[int(number)] = url.strip()
    missing = [str(v) for v in quiz.versions if v not in links]
    extra = [str(v) for v in links if v not in quiz.versions]
    if missing:
        raise ExportError(f"no form link for version {', '.join(missing)} — each version's slides "
                          f"open with its form's QR code (--link {missing[0]}=<link>).")
    if extra:
        raise ExportError(f"version {', '.join(extra)} has no item in {quiz.unit_id}'s quiz.")
    return links


def qr_png(url: str) -> bytes:
    import qrcode

    image = qrcode.make(url, border=4, box_size=12)  # four modules of margin, as scanners expect
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def slides_pptx(quiz: Quiz, version: int, url: str) -> bytes:
    from pptx import Presentation
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Emu, Inches, Pt

    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    blank = deck.slide_layouts[6]
    width = deck.slide_width

    def text_box(slide, left, top, box_width, height, lines, size, bold_first=False, center=False):
        frame = slide.shapes.add_textbox(left, top, box_width, height).text_frame
        frame.word_wrap = True
        for index, line in enumerate(lines):
            paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            paragraph.text = line
            paragraph.font.size = Pt(size)
            paragraph.font.bold = bold_first and index == 0
            if center:
                paragraph.alignment = PP_ALIGN.CENTER
        return frame

    # Slide 1: the form's QR code and link.
    slide = deck.slides.add_slide(blank)
    text_box(slide, Inches(0.6), Inches(0.3), width - Inches(1.2), Inches(0.9),
             [quiz.title(version)], 28, bold_first=True, center=True)
    side = Inches(5.2)
    slide.shapes.add_picture(io.BytesIO(qr_png(url)), Emu((width - side) // 2), Inches(1.3), side, side)
    minutes = quiz.settings.get("minutes")
    footer = [url] + ([f"{minutes} minutes"] if minutes else [])
    text_box(slide, Inches(0.6), Inches(6.6), width - Inches(1.2), Inches(0.8), footer, 18, center=True)

    # Then the items, two to a slide — never which choice is correct.
    items = quiz.versions[version]
    for start in range(0, len(items), 2):
        slide = deck.slides.add_slide(blank)
        lines: list[str] = []
        for number, item in enumerate(items[start:start + 2], start=start + 1):
            if lines:
                lines.append("")
            lines.append(f"{number}. {item.data.get('stem', '')}")
            lines.extend(f"     {c['label']}. {c['text']}" for c in choices_of(quiz, item))
        text_box(slide, Inches(0.6), Inches(0.4), width - Inches(1.2), Inches(6.7), lines,
                 20 if len(lines) <= 14 else 16)

    buffer = io.BytesIO()
    deck.save(buffer)
    return buffer.getvalue()


def slides_html(quiz: Quiz, version: int, url: str) -> str:
    qr = base64.b64encode(qr_png(url)).decode("ascii")
    esc = html.escape
    minutes = quiz.settings.get("minutes")
    items = []
    for number, item in enumerate(quiz.versions[version], start=1):
        choices = "".join(f"<li><b>{esc(c['label'])}.</b> {esc(c['text'])}</li>"
                          for c in choices_of(quiz, item))
        items.append(f"<div class=\"item\"><p>{number}. {esc(str(item.data.get('stem', '')))}</p>"
                     f"<ul>{choices}</ul></div>")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{esc(quiz.title(version))}</title>
<style>
  @page {{ size: 13.333in 7.5in; margin: 0; }}  /* printed, a page is a 16:9 slide */
  body {{ margin: 0; font-family: system-ui, sans-serif; }}
  section {{ box-sizing: border-box; width: 100vw; min-height: 100vh; padding: 4vh 6vw;
            display: flex; flex-direction: column; justify-content: center; page-break-after: always; }}
  section:last-child {{ page-break-after: auto; }}
  h1 {{ font-size: 2.2rem; margin: 0 0 2vh; text-align: center; }}
  .qr {{ display: block; margin: 0 auto; width: min(60vh, 80vw); image-rendering: pixelated; }}
  .link {{ text-align: center; font-size: 1.3rem; word-break: break-all; }}
  .item p {{ font-size: 1.6rem; margin: 3vh 0 1vh; }}
  .item ul {{ list-style: none; font-size: 1.4rem; line-height: 1.6; }}
</style>
</head>
<body>
<section>
  <h1>{esc(quiz.title(version))}</h1>
  <img class="qr" alt="QR code of the form" src="data:image/png;base64,{qr}">
  <p class="link">{esc(url)}{f" · {minutes} minutes" if minutes else ""}</p>
</section>
<section>
  {"".join(items)}
</section>
</body>
</html>
"""


#: Where Edge and Chrome are installed when they are not on the PATH — on Windows, Edge always is.
BROWSER_PATHS = (
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)


def find_browser() -> str | None:
    for name in ("msedge", "google-chrome", "chrome", "chromium", "chromium-browser",
                 "microsoft-edge"):
        found = shutil.which(name)
        if found:
            return found
    return next((path for path in BROWSER_PATHS if Path(path).is_file()), None)


def pdf_from_html(page: str, name: str, browser: str) -> bytes:
    """The HTML slides printed to PDF by a browser without a window, one 16:9 page a slide."""
    import os

    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / f"{name}.html"
        source.write_text(page, encoding="utf-8")
        target = Path(folder) / f"{name}.pdf"
        command = [browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                   "--print-to-pdf-no-header", f"--user-data-dir={Path(folder) / 'profile'}",
                   f"--print-to-pdf={target}", source.resolve().as_uri()]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            command.insert(1, "--no-sandbox")  # a browser refuses to run as root with it
        done = subprocess.run(command, capture_output=True, text=True, timeout=120)
        if not target.is_file():
            raise ExportError(f"the browser could not print the slides: "
                              f"{done.stderr.strip()[-500:] or done.stdout.strip()[-500:]}")
        return target.read_bytes()


def pdf_from_pptx(pptx: bytes, name: str) -> bytes:
    """The PPTX converted by LibreOffice, as homework documents are (HW-Q10)."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice is None:
        # On Windows LibreOffice is rarely on the PATH; look where its installer puts it.
        for folder in ("C:/Program Files/LibreOffice/program", "C:/Program Files (x86)/LibreOffice/program"):
            candidate = Path(folder) / "soffice.exe"
            if candidate.is_file():
                soffice = str(candidate)
                break
    if soffice is None:
        raise ExportError("a PDF is printed by Edge or Chrome, or made by LibreOffice, and none of "
                          "them was found here. Export --slides pptx and save it as PDF from "
                          "PowerPoint, or use html and print it from a browser.")
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / f"{name}.pptx"
        source.write_bytes(pptx)
        done = subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", folder,
                               str(source)], capture_output=True, text=True, timeout=180)
        target = source.with_suffix(".pdf")
        if done.returncode != 0 or not target.is_file():
            raise ExportError(f"LibreOffice could not convert the slides: {done.stderr.strip() or done.stdout.strip()}")
        return target.read_bytes()


# -- writing -------------------------------------------------------------------------------

def export(course: Course, unit_number: int, out: Path, *, script: bool, slides: str | None,
           links: list[str], overwrite: bool = False,
           today: datetime.date | None = None) -> list[WriteOutcome]:
    """Write the forms script and/or the slides into `out`, through the write path."""
    if not script and not slides:
        raise ExportError("nothing to export: give --script, --slides FORMAT, or both.")
    if slides and slides not in SLIDE_FORMATS:
        raise ExportError(f"--slides is one of {', '.join(SLIDE_FORMATS)}, not {slides!r}.")
    quiz = load_quiz(course, unit_number)
    planned: list[tuple[Path, str | bytes]] = []
    if script:
        planned.append((out / f"{quiz.unit_id}-quiz-forms.gs", apps_script(quiz, unit_number, today)))
    if slides:
        urls = parse_links(quiz, links)
        for version, url in urls.items():
            name = f"{quiz.unit_id}-quiz-v{version}"
            if slides == "html":
                planned.append((out / f"{name}.html", slides_html(quiz, version, url)))
            elif slides == "pptx":
                planned.append((out / f"{name}.pptx", slides_pptx(quiz, version, url)))
            else:
                browser = find_browser()
                pdf = (pdf_from_html(slides_html(quiz, version, url), name, browser) if browser
                       else pdf_from_pptx(slides_pptx(quiz, version, url), name))
                planned.append((out / f"{name}.pdf", pdf))
    return [write(path, content, overwrite=overwrite) for path, content in planned]
