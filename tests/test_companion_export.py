"""`classkit export-companion` and `classkit add-media` (D-057, spec §8.11): a unit's Home Session
Companion as a web page.

The page is checked for what it carries — each part under its Guiding Question, the videos, texts,
prompts and questions, the book references, the theme switch, and feedback only when the course
names a server — and for what it refuses (D-040). Its script is checked by hand in a browser; here
only its presence and its configuration.
"""

from __future__ import annotations

import html
import json
import re
import struct
from pathlib import Path

import pytest

from classkit import approve, companion_export
from classkit.cli import main
from classkit.model import load_course
from classkit.scaffold import scaffold_course, scaffold_unit

FRAMEWORK_ROOT = Path(__file__).resolve().parents[1] / "plugin"

PARTS = """\
  - goal: U01-S01-G1
    items:
      - kind: video
        title: Why tests are not proof
        src: https://www.youtube.com/watch?v=dQw4w9WgXcQ
        language: en
        minutes: 6
        questions:
          - format: multiple-choice
            prompt: What breaks a maximum that starts at 0?
            choices:
              - {label: A, text: an empty list}
              - {label: B, text: all negative numbers, correct: true}
            explanation: Its start value is bigger than every element.
          - format: numeric
            prompt: Roughly, lg 1,000,000?
            answer: 20
            tolerance: 1
      - kind: text
        title: In short
        body: |
          A test checks **one** input. A proof covers *all* of them.

          - a loop invariant
          - <script>alert(1)</script>
        minutes: 3
    see_also:
      - ref: M0005#page-11
        note: "CLRS §1.1, p. 5"
  - goal: U01-S01-G2
    items:
      - kind: prompt
        text: "Teach me what an instance of a problem is, with an example from sorting."
        minutes: 5
      - kind: video
        title: Recorded by the teacher
        source: teacher
        pending: true
        minutes: 4
  - goal: U01-S02-G1
    items:
      - kind: video
        title: The race
        src: media/race.mp4
        language: he
        minutes: 2
"""


def mp4(seconds: int, scale: int = 1000) -> bytes:
    """A minimal MP4: an ftyp box and a moov box holding an mvhd (version 0) of that length."""
    def box(kind: bytes, payload: bytes) -> bytes:
        return struct.pack(">I4s", 8 + len(payload), kind) + payload
    mvhd = box(b"mvhd", bytes(4) + bytes(8) + struct.pack(">II", scale, seconds * scale) + bytes(80))
    return box(b"ftyp", b"isom" + bytes(4)) + box(b"moov", mvhd)


@pytest.fixture
def course_root(tmp_path: Path) -> Path:
    root = tmp_path / "course"
    scaffold_course(root, FRAMEWORK_ROOT, code="TEST-101", title="Test Course", institution="Test University",
                    instructor="Test Instructor", units=13, methodology="question-driven-25")
    scaffold_unit(root, FRAMEWORK_ROOT, 1, "First Unit")
    (next(root.glob("units/01-*")) / "companion.md").write_text(
        f"---\nunit: U01\ntitle: Growth beats speed\nparts:\n{PARTS}---\n", encoding="utf-8")
    media = root / "companion" / "media"
    media.mkdir(parents=True)
    (media / "race.mp4").write_bytes(mp4(95))
    return root


def course(root: Path):
    return load_course(root, FRAMEWORK_ROOT)


def export(root: Path, **kwargs):
    out = root.parent / "exports" / "companion" / "U01"
    page, outcomes = companion_export.export(course(root), 1, out, **kwargs)
    return page, outcomes, out


def test_the_page_carries_every_part_under_its_guiding_question(course_root):
    page, outcomes, out = export(course_root)
    assert not [o for o in outcomes if o.refused]
    text = (out / "index.html").read_text(encoding="utf-8")
    assert "<title>Growth beats speed — Home Session Companion</title>" in text
    assert text.count('class="part"') == 3
    assert 'id="U01-S01-G1"' in text and 'id="U01-S02-G1"' in text
    assert "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ" in text
    assert '<video src="media/race.mp4#t=0.1" controls preload="metadata" playsinline>' in text
    assert (out / "media" / "race.mp4").read_bytes() == (course_root / "companion" / "media" / "race.mp4").read_bytes()
    assert "<strong>one</strong>" in text and "<em>all</em>" in text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in text and "<script>alert(1)" not in text
    assert "Teach me what an instance of a problem is" in text and "Copy the prompt" in text
    assert "Copy this suggested prompt into an AI assistant" in text and "AI Mentor" not in text
    # A bare book reference is no longer shown: what goes further is a text or a prompt (`more`)
    assert "CLRS §1.1, p. 5" not in text and "Read more" not in text
    # No minutes for the student: the time is the teacher's to check
    assert " min<" not in text and "minutes each" not in text


def test_questions_are_checked_on_the_page(course_root):
    _, _, out = export(course_root)
    text = (out / "index.html").read_text(encoding="utf-8")
    assert text.count('data-kind="mc"') == 1 and text.count('data-kind="num"') == 1
    assert text.count('" data-correct>') == 1
    assert 'data-answer="20" data-tolerance="1"' in text


def test_a_pending_video_is_left_out_and_reported(course_root):
    page, _, out = export(course_root)
    assert "Recorded by the teacher" not in (out / "index.html").read_text(encoding="utf-8")
    assert page.pending == ["U01-S01-G2: Recorded by the teacher (teacher)"]


def test_the_time_report_counts_the_items_and_the_other_questions(course_root):
    page, _, _ = export(course_root)
    s1 = page.sessions[0]
    # 6 + 3 (G1) + 5 + 4 (G2, the pending video's minutes too) + 7 (G3, its estimate) + the overhead
    overhead = course(course_root).time_constants.get("session_overhead_minutes", 0)
    assert s1.minutes == 25 + overhead
    assert companion_export.time_report(page)[0].startswith("U01-S01")


def test_a_video_file_s_length_is_read_and_compared(course_root):
    page, _, _ = export(course_root)
    assert page.notes == ["U01-S02-G1: media/race.mp4 is 1.6 min long"]
    assert companion_export.media_seconds(course_root / "companion" / "media" / "race.mp4") == 95


def test_feedback_is_hidden_without_a_server(course_root):
    _, _, out = export(course_root)
    text = (out / "index.html").read_text(encoding="utf-8")
    config = json.loads(re.search(r'id="companion-config">(.*?)</script>', text).group(1))
    assert config["api_url"] == ""
    assert text.count('class="feedback"') == 3 and text.count("hidden>") >= 3


def test_feedback_is_shown_with_a_server(course_root):
    yaml_file = course_root / "course.yaml"
    yaml_file.write_text(yaml_file.read_text(encoding="utf-8")
                         + "companion:\n  api_url: https://companion.example.workers.dev\n", encoding="utf-8")
    _, _, out = export(course_root)
    text = (out / "index.html").read_text(encoding="utf-8")
    config = json.loads(re.search(r'id="companion-config">(.*?)</script>', text).group(1))
    assert config["api_url"] == "https://companion.example.workers.dev"
    assert '"/v1/feedback"' in text


def test_prompts_link_to_the_companion_agent_once_there_is_one(course_root):
    yaml_file = course_root / "course.yaml"
    yaml_file.write_text(yaml_file.read_text(encoding="utf-8")
                         + "companion:\n  agent_repo_url: https://github.com/example/companion-agent\n",
                         encoding="utf-8")
    _, _, out = export(course_root)
    text = (out / "index.html").read_text(encoding="utf-8")
    assert '<a href="https://github.com/example/companion-agent" target="_blank" rel="noopener">the course\'s AI Mentor</a>' in text
    assert "into an AI assistant" not in text
    assert "Feel free to edit it before sending" in text
    # The page says the place and the question itself, in the form the mentor's rules know (D-060).
    prompts = [html.unescape(p) for p in re.findall(r'<div class="copybox"><pre[^>]*>(.*?)</pre>', text, re.S)]
    assert prompts and all(re.match(r"Home session U01-S0\d-G\d\n\nMy question: \S", p) for p in prompts)
    assert any("Teach me what an instance of a problem is" in p for p in prompts)


def test_a_long_prompt_is_named_where_the_course_has_a_mentor(course_root):
    companion = next((course_root / "units").glob("01-*")) / "companion.md"
    companion.write_text(companion.read_text(encoding="utf-8").replace("Teach me what an instance", "You are a patient tutor. " * 20 + "Teach me what an instance"),
                         encoding="utf-8")
    assert not any("words long" in n for n in export(course_root)[0].notes)      # on its own, it needs them
    yaml_file = course_root / "course.yaml"
    yaml_file.write_text(yaml_file.read_text(encoding="utf-8") + "companion:\n  agent_repo_url: https://github.com/a/b\n",
                         encoding="utf-8")
    assert any("words long" in n for n in export(course_root, overwrite=True)[0].notes)


def test_a_prompt_says_the_place_and_the_question_once():
    prompt = companion_export.home_session_prompt("U02-S01-G2", "Why is it   correct?",
                                                  "Home session 1, Unit 2.\n\nMy question: \"Why is it correct?\"\n\nCheck me.")
    assert prompt.startswith("Home session U02-S01-G2\n\n") and prompt.count("Home session") == 1
    assert prompt.count("correct?") == 1 and prompt.endswith("Check me.")


def test_a_page_says_when_its_source_has_changed_and_whether_it_is_approved(course_root):
    from classkit.approve import approve_companion

    _, _, out = export(course_root)
    page = out / "index.html"
    state = lambda: companion_export.source_state(course(course_root), 1, page)  # noqa: E731
    assert state() == "the companion is not approved"
    approve_companion(course_root, 1)
    assert state() == ""                                   # approving changes nothing the page says
    companion = next((course_root / "units").glob("01-*")) / "companion.md"
    companion.write_text(companion.read_text(encoding="utf-8").replace("an instance", "one instance"), encoding="utf-8")
    assert "the page is OLD" in state() and "edited after it was approved" in state()


def test_the_page_has_a_light_and_dark_switch(course_root):
    _, _, out = export(course_root)
    text = (out / "index.html").read_text(encoding="utf-8")
    assert 'id="theme"' in text and ':root[data-palette="ocean"][data-theme=dark]' in text
    assert "prefers-color-scheme:dark" in text and "companion-theme" in text


def test_two_video_languages_give_the_student_a_choice(course_root):
    _, _, out = export(course_root)
    text = (out / "index.html").read_text(encoding="utf-8")
    assert 'class="lang" data-lang="en"' in text and 'class="lang" data-lang="he"' in text


def test_instructor_material_is_refused(course_root):
    materials = {"M0009": {"id": "M0009", "title": "Solutions manual", "audience": "instructor"}}
    with pytest.raises(companion_export.ExportError, match="instructor-only"):
        companion_export.reference_text(course(course_root), materials, {"ref": "M0009#page-3", "note": "p. 3"})


def test_a_video_outside_the_media_folder_is_refused(course_root):
    path = next(course_root.glob("units/01-*")) / "companion.md"
    path.write_text(path.read_text(encoding="utf-8").replace("media/race.mp4", "media/../course.yaml"),
                    encoding="utf-8")
    with pytest.raises(companion_export.ExportError, match="media/NAME"):
        export(course_root)


def test_a_missing_video_file_is_named(course_root):
    (course_root / "companion" / "media" / "race.mp4").unlink()
    with pytest.raises(companion_export.ExportError, match="not on this machine"):
        export(course_root)


def test_nothing_is_replaced_without_overwrite(course_root):
    export(course_root)
    _, outcomes, _ = export(course_root)
    assert {o.status for o in outcomes} == {"unchanged"}
    path = next(course_root.glob("units/01-*")) / "companion.md"
    path.write_text(path.read_text(encoding="utf-8").replace("Growth beats speed", "Growth wins"), encoding="utf-8")
    _, outcomes, _ = export(course_root)
    assert [o.path.name for o in outcomes if o.refused] == ["index.html"]
    _, outcomes, _ = export(course_root, overwrite=True)
    assert not any(o.refused for o in outcomes)


def test_a_unit_without_a_companion_says_how_to_build_one(course_root):
    (next(course_root.glob("units/01-*")) / "companion.md").unlink()
    with pytest.raises(companion_export.ExportError, match="/class-kit:build-companion 1"):
        export(course_root)


def test_notebooklm_sources_are_written_for_videos_with_a_brief(course_root):
    path = next(course_root.glob("units/01-*")) / "companion.md"
    path.write_text(path.read_text(encoding="utf-8").replace(
        "        pending: true\n", "        pending: true\n        brief: |\n          Explain an instance.\n"),
        encoding="utf-8")
    _, outcomes, out = export(course_root, notebooklm=True)
    source = (out / "notebooklm" / "U01-S01-G2-2.md").read_text(encoding="utf-8")
    assert source.startswith("# Recorded by the teacher") and "Explain an instance." in source


def test_add_media_copies_a_file_into_the_course(course_root, tmp_path):
    video = tmp_path / "My Lecture 1.mp4"
    video.write_bytes(mp4(60))
    src, outcome, seconds = companion_export.add_media(course(course_root), video)
    assert src == "media/My-Lecture-1.mp4" and outcome.wrote and seconds == 60
    assert (course_root / "companion" / "media" / "My-Lecture-1.mp4").is_file()
    video.write_bytes(mp4(61))
    _, again, _ = companion_export.add_media(course(course_root), video)
    assert again.refused


def test_markdown_keeps_to_what_a_short_text_needs():
    html = companion_export.markdown("One **two** and `x<y`.\n\n1. first\n2. [link](https://example.com)")
    assert html == ('<p>One <strong>two</strong> and <code>x&lt;y</code>.</p>\n<ol><li>first</li>'
                    '<li><a href="https://example.com" target="_blank" rel="noopener">link</a></li></ol>')


def test_youtube_links_in_every_form_embed(course_root):
    for link in ("https://www.youtube.com/watch?v=abcdef123", "https://youtu.be/abcdef123",
                 "https://www.youtube.com/shorts/abcdef123", "https://m.youtube.com/watch?t=3&v=abcdef123"):
        assert companion_export.youtube_id(link) == "abcdef123"
    assert companion_export.youtube_id("https://example.com/video.mp4") is None


def test_the_cli_exports_and_reports(course_root, capsys):
    assert main(["export-companion", "1", "--course", str(course_root)]) == 0
    out = capsys.readouterr().out
    assert "index.html" in out and "Time, as a student following the page spends it:" in out
    assert "Left out until they are there (pending):" in out
    assert "hidden — course.yaml names no server" in out


def test_the_cli_adds_media(course_root, tmp_path, capsys):
    video = tmp_path / "clip.mp4"
    video.write_bytes(mp4(30))
    assert main(["add-media", str(video), "--course", str(course_root)]) == 0
    assert "src: media/clip.mp4, 0.5 min long" in capsys.readouterr().out


def test_the_teacher_approves_a_companion(course_root):
    approval = approve.approve_companion(course_root, 1)
    text = approval.path.read_text(encoding="utf-8")
    assert "approved:" in text and "classkit approve companion 1" in text
    assert "Home Session Companion approved" in (course_root / "LOG.md").read_text(encoding="utf-8")
    assert approve.approve_companion(course_root, 1).already
    assert main(["approve", "companion", "--course", str(course_root)]) == 2


def test_each_part_opens_with_its_guiding_question_rates_each_block_and_takes_a_comment(course_root):
    set_server = course_root / "course.yaml"
    set_server.write_text(set_server.read_text(encoding="utf-8")
                          + "companion:\n  api_url: https://feedback.example.org\n", encoding="utf-8")
    html = companion_export.page_html(companion_export.load_page(course(course_root), 1))
    parts, blocks = html.count('class="part"'), html.count('<section class="block"')
    assert html.count('<header class="gq"><span class="label">Guiding question ') == parts
    assert "Guiding question 1" in html and "Guiding question 2" in html
    assert html.count('<div class="rate" data-item=') == blocks and html.count('class="feedback"') == parts
    assert 'class="vote"' not in html and "Was this part helpful" not in html
    assert 'data-item="U01-S01-G1-1"' in html and "item, kind, value" in html


def test_go_further_is_a_text_or_a_prompt_and_the_theme_is_the_courses(course_root):
    path = next(course_root.glob("units/01-*")) / "companion.md"
    path.write_text(path.read_text(encoding="utf-8").replace(
        "    see_also:\n      - ref: M0005#page-11\n        note: \"CLRS §1.1, p. 5\"\n",
        "    more:\n      - kind: prompt\n        text: Ask me why a loop invariant needs all three steps.\n"
        "      - kind: text\n        title: Beyond the book\n        body: A proof by **induction** is the same idea.\n"), encoding="utf-8")
    yaml_path = course_root / "course.yaml"
    yaml_path.write_text(yaml_path.read_text(encoding="utf-8") + "companion:\n  theme: forest\n", encoding="utf-8")
    html = companion_export.page_html(companion_export.load_page(course(course_root), 1))
    assert "Go further · optional" in html and "Ask me why a loop invariant needs all three steps." in html
    assert "<strong>induction</strong>" in html and 'data-item="U01-S01-G1-m2"' in html
    assert '<html lang="en" data-palette="forest">' in html


def test_the_student_marks_each_question_and_one_question_shows_at_a_time(course_root):
    html = companion_export.page_html(companion_export.load_page(course(course_root), 1))
    parts = html.count('<article class="part"')
    assert parts and html.count('class="can"') == parts and html.count('class="can pinned"') == parts
    assert html.count('<li data-goal=') == parts and 'By the end, answer these' not in html
    assert '[hidden]{display:none!important}' in html     # a hidden session or rating stays hidden
    assert 'data-palette="terracotta"' in html                   # the default theme


def with_picture(root: Path, src: str) -> None:
    path = next(root.glob("units/01-*")) / "companion.md"
    path.write_text(path.read_text(encoding="utf-8").replace(
        '        note: "CLRS §1.1, p. 5"\n',
        '        note: "CLRS §1.1, p. 5"\n        picture:\n'
        f'          src: {src}\n          title: One input, all inputs\n          alt: A dot & a full square\n'), encoding="utf-8")


def test_a_book_reference_is_shown_under_its_picture(course_root):
    (course_root / "companion" / "media" / "proof.svg").write_text("<svg/>", encoding="utf-8")
    with_picture(course_root, "media/proof.svg")
    _, _, out = export(course_root)
    text = (out / "index.html").read_text(encoding="utf-8")
    assert text.count('<figure class="picture">') == 1
    assert '<img src="media/proof.svg" alt="A dot &amp; a full square"' in text
    assert "One input, all inputs" in text and "In the book: CLRS §1.1, p. 5" in text and "Read more" not in text
    assert (out / "media" / "proof.svg").is_file()


@pytest.mark.parametrize("src", ["media/absent.png", "media/race.mp4", "https://example.org/a.png"])
def test_a_picture_that_is_not_a_picture_in_the_course_is_refused(course_root, src):
    with_picture(course_root, src)
    with pytest.raises(companion_export.ExportError, match="picture"):
        companion_export.load_page(course(course_root), 1)


def test_a_long_formula_may_break_and_a_short_one_may_not():
    text = companion_export.inline("`A[1:i-1]` and `T(n) = a·n + b·(n - 1) + c·(t_2 + … + t_n)`")
    assert "<code>A[1:i-1]</code>" in text and '<code class="long">T(n) = ' in text
    assert "code.long{white-space:normal}" in companion_export.STYLE
