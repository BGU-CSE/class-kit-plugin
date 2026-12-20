"""The Home Session Companion's page (D-057, spec §8.11): `classkit export-companion` and
`classkit add-media`.

A unit's `companion.md` says, for each Guiding Question it teaches, what teaches it — videos (with
questions on them), short texts, prompts the student copies to the Companion Agent — and where in the
book to read more. This module turns it into one web page, `exports/companion/UNN/index.html`, with
the unit's video files beside it in `media/`: a page that runs anywhere, offline included, with no
server and nothing loaded from elsewhere except the videos it links to.

* **One session at a time**, in the order of the unit's study sessions, each part under its Guiding
  Question. A pending video (`pending: true`) is left out and reported.
* **Each part opens with its Guiding Question**, labelled, so the student knows what it is for.
* **Feedback** — helpful or not, and a comment, at the end of each part — only when `course.yaml`
  names a server (`companion.api_url`); otherwise the page has none of it. What is sent is the contract
  in spec §8.11, so any server that implements it will do.
* **Light and dark**, switchable; it starts from the student's system setting and remembers the choice.
* **Refusals, in code** (D-040): a book reference to instructor-only material, a video file that is not
  in the course's `companion/media/`, a reference the page cannot name.

Every file is written through the write path (invariant 5): an existing one is replaced only with
`overwrite`.
"""

from __future__ import annotations

import html
import json
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

from .model import COMPANION_MEDIA, Course, Unit
from .write import WriteOutcome, write

#: Languages written right to left: a text in one of them is shown so.
RTL = {"he", "ar", "fa", "ur", "yi"}


class ExportError(Exception):
    """The companion cannot be exported as asked; the message says why and what to do."""


@dataclass
class Part:
    goal_id: str
    prompt: str
    est_minutes: float | None
    items: list[dict]
    see_also: list[str]  # what the student reads: "CLRS §1.2, p. 11"


@dataclass
class Session:
    session_id: str
    number: int
    title: str
    budget: float | None
    parts: list[Part] = field(default_factory=list)
    #: minutes as a student following the page will spend them: the parts' items, the other
    #: questions' estimates, the overhead — None when an item has no minutes
    minutes: float | None = None


@dataclass
class Page:
    unit_id: str
    unit_number: int
    title: str
    course_title: str
    course_code: str
    language: str
    settings: dict
    sessions: list[Session]
    #: local video files to copy: src ("media/x.mp4") → the file in the course
    media: dict[str, Path] = field(default_factory=dict)
    pending: list[str] = field(default_factory=list)
    #: what the export report says beside the files: lengths, mismatches
    notes: list[str] = field(default_factory=list)


# -- reading the companion ----------------------------------------------------------------------

def find_unit(course: Course, unit_number: int) -> Unit:
    unit_id = f"U{unit_number:02d}"
    unit = next((u for u in course.units if u.id == unit_id), None)
    if unit is None:
        raise ExportError(f"{unit_id} is not a unit of this course.")
    return unit


def media_file(course: Course, src: str) -> Path | None:
    """The course's file for a `media/NAME` source — None when `src` is not one."""
    if not src.startswith("media/"):
        return None
    name = src[len("media/"):]
    if not name or "/" in name or "\\" in name or name in (".", ".."):
        raise ExportError(f"{src!r}: a video file is named media/NAME — one file in the course's "
                          f"{COMPANION_MEDIA.as_posix()}/, added with `classkit add-media`.")
    return course.root / COMPANION_MEDIA / name


def is_link(src: str) -> bool:
    return bool(re.match(r"^https?://\S+$", src))


def youtube_id(src: str) -> str | None:
    match = re.match(r"^https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/)|"
                     r"youtu\.be/)([\w-]{6,})", src)
    return match.group(1) if match else None


def reference_text(course: Course, materials: dict, ref: dict) -> str:
    """What the student reads for a `see_also` entry: its note, else the material's title and the
    place. Refused for instructor-only material (D-040) and for one the page cannot name."""
    locator = str(ref.get("ref") or "").strip()
    material_id, _, anchor = locator.partition("#")
    record = materials.get(material_id)
    if record is not None and record.get("audience") == "instructor":
        raise ExportError(f"{locator} is instructor-only material (audience: instructor): a page for "
                          "students never points to it (D-040). Take it out of `see_also`, or — if "
                          f"students may see it — `classkit material set {material_id} --audience student`.")
    note = str(ref.get("note") or "").strip()
    if note:
        return note
    if record is None:
        raise ExportError(f"{locator}: not a material of this course, and it has no `note` to show "
                          "instead. Run `classkit validate`.")
    place = anchor.replace("-", " ") if anchor else ""
    return f"{record.get('title') or material_id}" + (f", {place}" if place else "")


def load_page(course: Course, unit_number: int) -> Page:
    unit = find_unit(course, unit_number)
    doc = unit.companion
    if doc is None:
        raise ExportError(f"{unit.id} has no Home Session Companion yet (companion.md) — "
                          f"/class-kit:build-companion {unit_number} builds it.")
    from .ingest.manifest import ManifestError, load as load_manifest  # noqa: PLC0415
    try:
        manifest = load_manifest(course.root) if (course.root / "materials" / "manifest.yaml").is_file() else []
    except ManifestError as exc:
        raise ExportError(f"materials/manifest.yaml cannot be read: {exc}") from exc
    materials = {str(r.get("id")): r for r in manifest or [] if isinstance(r, dict)}

    home = course.methodology.get("home_study", {})
    overhead = course.time_constants.get("session_overhead_minutes", 0)
    overhead = overhead if isinstance(overhead, (int, float)) and not isinstance(overhead, bool) else 0
    parts_by_goal: dict[str, list[dict]] = {}
    for raw in doc.data.get("parts") or []:
        if isinstance(raw, dict):
            parts_by_goal.setdefault(str(raw.get("goal")), []).append(raw)

    page = Page(unit.id, unit_number, str(doc.data.get("title") or unit.doc.data.get("title") or unit.id),
                str(course.config.get("title") or "Course"), str(course.config.get("code") or ""),
                str(course.config.get("language") or "en"), course.companion_settings, [])
    known = {str(g.get("id")) for g in unit.goals() if isinstance(g, dict)}
    unknown = sorted(set(parts_by_goal) - known)
    if unknown:
        raise ExportError(f"the companion teaches {', '.join(unknown)}, which {unit.id} does not have. "
                          "Run `classkit validate`.")

    for session_doc in unit.sessions:
        data = session_doc.data
        budget = data.get("duration_minutes") or home.get("session_minutes")
        session = Session(str(data.get("id")), int(data.get("number") or 0), str(data.get("title") or ""),
                          budget if isinstance(budget, (int, float)) else None)
        total: float | None = float(overhead)
        for goal in data.get("goals") or []:
            if not isinstance(goal, dict):
                continue
            goal_id = str(goal.get("id"))
            est = goal.get("est_minutes") if isinstance(goal.get("est_minutes"), (int, float)) else None
            raws = parts_by_goal.get(goal_id)
            if not raws:
                total = None if total is None or est is None else total + est
                continue
            items, see_also = [], []
            for raw in raws:
                for item in raw.get("items") or []:
                    if not isinstance(item, dict):
                        continue
                    minutes = item.get("minutes")
                    total = None if total is None or not isinstance(minutes, (int, float)) else total + minutes
                    if item.get("kind") == "video":
                        src = str(item.get("src") or "")
                        if item.get("pending") is True or not src:
                            page.pending.append(f"{goal_id}: {item.get('title') or 'a video'} "
                                                f"({item.get('source') or 'pending'})")
                            continue
                        local = media_file(course, src)
                        if local is not None:
                            if not local.is_file():
                                raise ExportError(f"{goal_id}: the video {src} is not on this machine "
                                                  f"({COMPANION_MEDIA.as_posix()}/ is kept out of git). "
                                                  "Add it with `classkit add-media FILE`.")
                            page.media[src] = local
                            seconds = media_seconds(local)
                            if seconds is not None:
                                length = seconds / 60
                                page.notes.append(f"{goal_id}: {src} is {length:.1f} min long"
                                                  + (f" — but its item says {minutes:g} min, questions included"
                                                     if isinstance(minutes, (int, float)) and minutes + 0.05 < length
                                                     else ""))
                        elif not is_link(src):
                            raise ExportError(f"{goal_id}: the video's src {src!r} is neither a link nor "
                                              "media/NAME.")
                    items.append(item)
                see_also += [reference_text(course, materials, r) for r in raw.get("see_also") or []
                             if isinstance(r, dict)]
            session.parts.append(Part(goal_id, str(goal.get("prompt") or ""), est, items, see_also))
        session.minutes = total
        page.sessions.append(session)
    if not any(s.parts for s in page.sessions):
        raise ExportError(f"{unit.id}'s companion teaches none of its Guiding Questions yet.")
    return page


# -- a video file's length ----------------------------------------------------------------------

def media_seconds(path: Path) -> float | None:
    """An MP4 or MOV file's length, from its `mvhd` box — None for another format or a file it
    cannot read."""
    try:
        with path.open("rb") as stream:
            return _mvhd_seconds(stream, path.stat().st_size)
    except (OSError, struct.error, ValueError):
        return None


def _mvhd_seconds(stream, end: int, depth: int = 0) -> float | None:
    position = stream.tell()
    while position + 8 <= end:
        stream.seek(position)
        size, kind = struct.unpack(">I4s", stream.read(8))
        header = 8
        if size == 1:
            size = struct.unpack(">Q", stream.read(8))[0]
            header = 16
        elif size == 0:
            size = end - position
        if size < header:
            return None
        if kind == b"moov" and depth == 0:
            stream.seek(position + header)
            return _mvhd_seconds(stream, position + size, depth + 1)
        if kind == b"mvhd":
            version = stream.read(1)[0]
            stream.read(3)
            if version == 1:
                stream.read(16)
                scale, duration = struct.unpack(">IQ", stream.read(12))
            else:
                stream.read(8)
                scale, duration = struct.unpack(">II", stream.read(8))
            return duration / scale if scale else None
        position += size
    return None


# -- Markdown, the little a short text needs ---------------------------------------------------

def markdown(text: str) -> str:
    """Paragraphs, lists, **bold**, *italic*, `code` and [links](https://…) — everything escaped
    first, so a text can never carry markup of its own."""
    blocks, current, kind = [], [], None

    def flush():
        nonlocal current, kind
        if current:
            if kind == "p":
                blocks.append("<p>" + "<br>".join(inline(line) for line in current) + "</p>")
            else:
                tag = "ol" if kind == "ol" else "ul"
                blocks.append(f"<{tag}>" + "".join(f"<li>{inline(line)}</li>" for line in current) + f"</{tag}>")
        current, kind = [], None

    for line in text.splitlines():
        stripped = line.strip()
        bullet = re.match(r"^[-*]\s+(.*)$", stripped)
        number = re.match(r"^\d+[.)]\s+(.*)$", stripped)
        if not stripped:
            flush()
        elif bullet or number:
            want = "ul" if bullet else "ol"
            if kind != want:
                flush()
                kind = want
            current.append((bullet or number).group(1))
        else:
            if kind not in (None, "p"):
                flush()
            kind = "p"
            current.append(stripped)
    flush()
    return "\n".join(blocks)


def inline(text: str) -> str:
    out = html.escape(text, quote=True)
    codes: list[str] = []

    def keep_code(match):
        codes.append(f"<code>{match.group(1)}</code>")
        return f"\x00{len(codes) - 1}\x00"

    out = re.sub(r"`([^`]+)`", keep_code, out)
    out = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)",
                 lambda m: f'<a href="{m.group(2)}" target="_blank" rel="noopener">{m.group(1)}</a>', out)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", out)
    return re.sub("\x00(\\d+)\x00", lambda m: codes[int(m.group(1))], out)


# -- the page -----------------------------------------------------------------------------------

def esc(value) -> str:
    return html.escape(str(value), quote=True)


def minutes_label(value) -> str:
    return f"{value:g} min" if isinstance(value, (int, float)) and not isinstance(value, bool) else ""


def direction(language: str) -> str:
    return ' dir="rtl"' if language.split("-")[0] in RTL else ""


def render_video(item: dict, key: str) -> str:
    src = str(item["src"])
    language = str(item.get("language") or "")
    title = esc(item.get("title") or "Video")
    tube = youtube_id(src)
    if tube:
        player = (f'<iframe src="https://www.youtube-nocookie.com/embed/{esc(tube)}" title="{title}" '
                  'loading="lazy" allow="encrypted-media; picture-in-picture; fullscreen" '
                  'referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>')
    else:
        player = f'<video src="{esc(src)}" controls preload="none" playsinline></video>'
    questions = "".join(render_question(q, f"{key}-q{n}") for n, q in enumerate(item.get("questions") or [], 1)
                        if isinstance(q, dict))
    return (f'<figure class="video" data-lang="{esc(language)}"><figcaption><b>{title}</b>'
            f'<span>{esc(minutes_label(item.get("minutes")))}'
            f'{" · " + esc(language.upper()) if language else ""}</span></figcaption>'
            f'<div class="player">{player}</div>{questions}</figure>')


def render_question(question: dict, key: str) -> str:
    prompt = inline(str(question.get("prompt") or ""))
    explanation = esc(question.get("explanation") or "")
    if question.get("format") == "multiple-choice":
        choices = [c for c in question.get("choices") or [] if isinstance(c, dict)]
        options = "".join(
            f'<label><input type="radio" name="{key}" value="{n}"'
            f'{" data-correct" if c.get("correct") is True else ""}> '
            f'<b>{esc(c.get("label") or "")}</b> {inline(str(c.get("text") or ""))}</label>'
            for n, c in enumerate(choices))
        body = f'<div class="choices">{options}</div>'
        kind = "mc"
    else:
        tolerance = question.get("tolerance") or 0
        body = (f'<input type="number" step="any" inputmode="decimal" aria-label="Your answer" '
                f'data-answer="{esc(question.get("answer"))}" data-tolerance="{esc(tolerance)}">')
        kind = "num"
    return (f'<div class="question" data-kind="{kind}" data-explain="{explanation}">'
            f'<p class="q">{prompt}</p>{body}'
            f'<button type="button" class="check">Check</button><p class="result" aria-live="polite"></p></div>')


def render_item(item: dict, key: str, settings: dict) -> str:
    kind = item.get("kind")
    language = str(item.get("language") or "")
    if kind == "video":
        return render_video(item, key)
    if kind == "text":
        title = f"<h4>{esc(item['title'])}</h4>" if item.get("title") else ""
        return (f'<section class="text"{direction(language)}>{title}{markdown(str(item.get("body") or ""))}'
                f'<p class="meta">{esc(minutes_label(item.get("minutes")))}</p></section>')
    if kind == "prompt":
        agent = settings.get("agent_repo_url")
        # No Companion Agent yet: the prompt stands on its own, so any AI assistant can take it (D-057)
        lead = (f'Ask <a href="{esc(agent)}" target="_blank" rel="noopener">your Companion Agent</a> to '
                'teach you — copy this prompt and paste it there:' if agent else
                'Ask an AI assistant to teach you — Claude, ChatGPT or Gemini: copy this prompt and '
                'paste it there:')
        return (f'<section class="prompt"><p class="lead">{lead}</p>'
                f'<pre{direction(language)}>{esc(item.get("text") or "")}</pre>'
                f'<button type="button" class="copy">Copy the prompt</button>'
                f'<span class="meta">{esc(minutes_label(item.get("minutes")))}</span></section>')
    return ""


def render_part(page: Page, session: Session, part: Part, number: int = 1) -> str:
    key = part.goal_id
    items = "".join(render_item(item, f"{key}-{n}", page.settings) for n, item in enumerate(part.items, 1))
    more = ("<div class=\"more\"><b>Read more</b><ul>" + "".join(f"<li>{esc(s)}</li>" for s in part.see_also)
            + "</ul></div>") if part.see_also else ""
    feedback = (f'<div class="feedback" data-goal="{esc(key)}" data-session="{esc(session.session_id)}" hidden>'
                '<div class="row"><span>Was this part helpful?</span>'
                '<button type="button" class="vote" data-value="1" aria-label="Helpful">Helpful</button>'
                '<button type="button" class="vote" data-value="-1" aria-label="Not helpful">Not helpful</button>'
                '</div><label class="comment">A comment for your teacher (only they read it)'
                '<textarea rows="2"></textarea></label><button type="button" class="send">Send</button>'
                '<p class="sent" aria-live="polite"></p></div>')
    question = (f'<header class="gq"><span class="label">Guiding question {number}</span>'
                f'<h3>{esc(part.prompt)}</h3></header>')
    return f'<article class="part" id="{esc(key)}">{question}{items}{more}{feedback}</article>'


def page_html(page: Page) -> str:
    sessions = [s for s in page.sessions if s.parts]
    tabs = "".join(f'<button type="button" class="tab" data-target="{esc(s.session_id)}">'
                   f'Session {s.number}<small>{esc(s.title)}</small></button>' for s in sessions)
    panels = []
    for index, session in enumerate(sessions):
        time = (f"about {session.minutes:g} of {session.budget:g} minutes"
                if session.minutes is not None and session.budget else "")
        prev = sessions[index - 1] if index > 0 else None
        nxt = sessions[index + 1] if index + 1 < len(sessions) else None
        nav = ('<nav class="steps">'
               + (f'<button type="button" class="go" data-target="{esc(prev.session_id)}">← Session {prev.number}</button>'
                  if prev else "<span></span>")
               + (f'<button type="button" class="go next" data-target="{esc(nxt.session_id)}">Next: session {nxt.number} →</button>'
                  if nxt else "")
               + "</nav>")
        panels.append(f'<section class="session" id="{esc(session.session_id)}" data-number="{session.number}" hidden>'
                      f'<header><p class="eyebrow">Session {session.number} of {len(page.sessions)}'
                      f'{" · " + esc(time) if time else ""}</p><h2>{esc(session.title)}</h2></header>'
                      + "".join(render_part(page, session, p, n) for n, p in enumerate(session.parts, 1)) + nav + "</section>")
    languages = sorted({str(i.get("language")) for s in sessions for p in s.parts for i in p.items
                        if i.get("kind") == "video" and i.get("language")})
    language_switch = ""
    if len(languages) > 1:
        language_switch = ('<div class="langs" role="group" aria-label="Video language"><span>Videos in</span>'
                           + "".join(f'<button type="button" class="lang" data-lang="{esc(code)}">{esc(code.upper())}</button>'
                                     for code in languages) + "</div>")
    config = {"api_url": page.settings.get("api_url", ""), "course": page.course_code or page.course_title,
              "unit": page.unit_id, "languages": languages, "lang": page.language.split("-")[0]}
    config_json = json.dumps(config, ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!DOCTYPE html>
<html lang="{esc(page.language)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(page.title)} — Home Session Companion</title>
<script>try{{var t=localStorage.getItem("companion-theme");if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
<style>{STYLE}</style>
</head>
<body>
<header class="top">
  <div class="wrap">
    <p class="course">{esc(page.course_title)} · Unit {page.unit_number}</p>
    <div class="tools">{language_switch}<button type="button" id="theme" aria-label="Switch light or dark">Dark</button></div>
  </div>
</header>
<main class="wrap">
  <h1>{esc(page.title)}</h1>
  <p class="intro">Your home study, session by session. Each part teaches one guiding question: watch,
  read, or ask {"your Companion Agent" if page.settings.get("agent_repo_url") else "an AI assistant"} — then check yourself.</p>
  <nav class="tabs" aria-label="Sessions">{tabs}</nav>
  {"".join(panels)}
</main>
<footer class="wrap">Home Session Companion · {esc(page.course_title)}</footer>
<script type="application/json" id="companion-config">{config_json}</script>
<script>{SCRIPT}</script>
</body>
</html>
"""


STYLE = """
:root{color-scheme:light;--bg:#ffffff;--ink:#14181f;--muted:#5b6472;--line:#dfe3e9;--soft:#f3f5f8;
--accent:#2457d6;--accent-ink:#ffffff;--good:#1d7a3a;--bad:#b3261e;--warm:#fff4ec}
:root[data-theme=dark]{color-scheme:dark;--bg:#12151b;--ink:#e8ecf2;--muted:#a3acba;--line:#2c323c;
--soft:#1b1f27;--accent:#7aa2ff;--accent-ink:#0d1117;--good:#5fd38a;--bad:#ff8a80;--warm:#2a211b}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){color-scheme:dark;--bg:#12151b;--ink:#e8ecf2;
--muted:#a3acba;--line:#2c323c;--soft:#1b1f27;--accent:#7aa2ff;--accent-ink:#0d1117;--good:#5fd38a;
--bad:#ff8a80;--warm:#2a211b}}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}
.wrap{max-width:900px;margin:0 auto;padding:0 20px}
.top{border-bottom:1px solid var(--line)}
.top .wrap{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;padding-top:12px;padding-bottom:12px}
.course{margin:0;font-weight:600}
.tools{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
button{font:inherit;color:inherit;min-height:44px;padding:0 16px;border-radius:10px;border:1px solid var(--line);
background:var(--bg);cursor:pointer}
button:focus-visible,a:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
a{color:var(--accent)}
h1{font-size:40px;line-height:1.1;margin:28px 0 8px}
.intro{color:var(--muted);margin:0 0 20px}
.tabs{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 24px}
.tab{display:flex;flex-direction:column;align-items:flex-start;justify-content:center;padding:8px 14px;text-align:left}
.tab small{color:var(--muted);font-size:13px}
.tab[aria-current=true]{background:var(--accent);color:var(--accent-ink);border-color:var(--accent)}
.tab[aria-current=true] small{color:inherit}
.eyebrow{margin:0;color:var(--accent);font-weight:600;font-size:15px}
h2{font-size:30px;line-height:1.15;margin:4px 0 16px}
.part{border:1px solid var(--line);border-radius:16px;padding:22px;margin:0 0 20px;display:flex;flex-direction:column;gap:16px}
.gq{background:var(--soft);border-left:4px solid var(--accent);border-radius:10px;padding:14px 18px}
.gq .label{display:block;font-size:13px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--accent);margin-bottom:4px}
.part h3{margin:0;font-size:21px;line-height:1.3}
.video figcaption{display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between;margin-bottom:8px}
.video figcaption span,.meta{color:var(--muted);font-size:14px}
figure{margin:0}
.player{position:relative;aspect-ratio:16/9;background:#000;border-radius:12px;overflow:hidden}
.player iframe,.player video{position:absolute;inset:0;width:100%;height:100%;border:0}
.player .offline{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding:20px;
text-align:center;color:#fff;font-weight:600}
.question{background:var(--soft);border-radius:12px;padding:14px 16px;margin-top:12px}
.question .q{margin:0 0 8px;font-weight:600}
.choices{display:flex;flex-direction:column;gap:6px;margin-bottom:10px}
.choices label{display:flex;gap:8px;align-items:baseline}
.question input[type=number]{font:inherit;padding:8px 10px;border-radius:8px;border:1px solid var(--line);
background:var(--bg);color:var(--ink);margin:0 10px 10px 0;width:12em}
.result{margin:8px 0 0}.result.good{color:var(--good)}.result.bad{color:var(--bad)}
.text h4{margin:0 0 6px}.text p{margin:0 0 10px}
.prompt{background:var(--soft);border-radius:12px;padding:14px 16px}
.prompt pre{white-space:pre-wrap;font:15px/1.5 ui-monospace,Consolas,monospace;background:var(--bg);
border:1px solid var(--line);border-radius:8px;padding:12px;margin:8px 0}
.prompt .lead{margin:0}.prompt .meta{margin-left:12px}
.more{background:var(--warm);border-radius:12px;padding:12px 16px}.more ul{margin:4px 0 0;padding-left:20px}
.feedback{border-top:1px solid var(--line);padding-top:14px;display:flex;flex-direction:column;gap:10px}
.feedback .row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.feedback [aria-pressed=true]{background:var(--accent);color:var(--accent-ink);border-color:var(--accent)}
.comment{display:flex;flex-direction:column;gap:6px;font-size:15px;color:var(--muted)}
.comment textarea{font:inherit;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:8px}
.send{align-self:flex-start}.sent{margin:0;color:var(--muted);font-size:14px}
.steps{display:flex;justify-content:space-between;gap:12px;margin:8px 0 28px}
.next{background:var(--accent);color:var(--accent-ink);border-color:var(--accent)}
.langs{display:flex;gap:6px;align-items:center}.lang[aria-pressed=true]{background:var(--ink);color:var(--bg)}
footer{color:var(--muted);font-size:14px;padding-top:12px;padding-bottom:28px}
"""

SCRIPT = r"""
{
const C = JSON.parse(document.getElementById("companion-config").textContent);
const root = document.documentElement;
const store = {get(k){try{return localStorage.getItem(k)}catch(e){return null}},
               set(k,v){try{localStorage.setItem(k,v)}catch(e){}}};

// light and dark: the student's system setting first, then their choice, remembered
const themeButton = document.getElementById("theme");
const dark = () => root.dataset.theme ? root.dataset.theme === "dark"
  : matchMedia("(prefers-color-scheme: dark)").matches;
const showTheme = () => { themeButton.textContent = dark() ? "Light" : "Dark"; };
themeButton.addEventListener("click", () => {
  root.dataset.theme = dark() ? "light" : "dark"; store.set("companion-theme", root.dataset.theme); showTheme();
});
showTheme();

// one session at a time
const sessions = [...document.querySelectorAll(".session")];
const tabs = [...document.querySelectorAll(".tab")];
// the address says which session (#session-2) — not an element's id, so changing it never scrolls
function show(id, how) {
  if (!sessions.some(s => s.id === id)) id = sessions[0] && sessions[0].id;
  const session = sessions.find(s => s.id === id);
  sessions.forEach(s => { s.hidden = s !== session; });
  tabs.forEach(t => t.setAttribute("aria-current", String(t.dataset.target === id)));
  if (how === "go") document.querySelector(".tabs").scrollIntoView({behavior: "smooth"});
  if (how !== "load" && session) history.replaceState(null, "", "#session-" + session.dataset.number);
}
document.querySelectorAll(".tab, .go").forEach(b => b.addEventListener("click",
  () => show(b.dataset.target, b.classList.contains("go") ? "go" : "tab")));
const hash = decodeURIComponent(location.hash.slice(1));
const byNumber = sessions.find(s => "session-" + s.dataset.number === hash);
const target = !byNumber && hash && document.getElementById(hash);
show(byNumber ? byNumber.id : target ? (target.closest(".session") || {}).id : "", "load");
if (target) target.scrollIntoView();

// A YouTube video does not play in a page opened from a file (YouTube's error 153): there, it
// becomes a link. Published on the web, it plays in the page.
if (location.protocol === "file:") document.querySelectorAll(".player iframe").forEach(frame => {
  const id = frame.src.split("/embed/")[1];
  const link = document.createElement("a");
  link.href = "https://www.youtube.com/watch?v=" + id; link.target = "_blank"; link.rel = "noopener";
  link.className = "offline"; link.textContent = "Watch on YouTube — it plays here once the page is on the web";
  frame.replaceWith(link);
});

// videos in the student's language, where a part has one in it
const langButtons = [...document.querySelectorAll(".lang")];
function language(code) {
  langButtons.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.lang === code)));
  document.querySelectorAll(".part").forEach(part => {
    const videos = [...part.querySelectorAll(".video")];
    const any = videos.some(v => v.dataset.lang === code);
    videos.forEach(v => { v.hidden = any && v.dataset.lang && v.dataset.lang !== code; });
  });
  store.set("companion-lang", code);
}
if (langButtons.length) {
  langButtons.forEach(b => b.addEventListener("click", () => language(b.dataset.lang)));
  const saved = store.get("companion-lang");
  language(C.languages.includes(saved) ? saved : C.languages.includes(C.lang) ? C.lang : C.languages[0]);
}

// questions on the videos, checked here
document.querySelectorAll(".question").forEach(q => {
  const result = q.querySelector(".result");
  q.querySelector(".check").addEventListener("click", () => {
    let right;
    if (q.dataset.kind === "mc") {
      const picked = q.querySelector("input:checked");
      if (!picked) { result.textContent = "Pick an answer first."; result.className = "result"; return; }
      right = picked.hasAttribute("data-correct");
    } else {
      const input = q.querySelector("input");
      const value = parseFloat(input.value.replace(",", "."));
      if (Number.isNaN(value)) { result.textContent = "Type a number first."; result.className = "result"; return; }
      right = Math.abs(value - parseFloat(input.dataset.answer)) <= parseFloat(input.dataset.tolerance || "0");
    }
    result.textContent = (right ? "Right. " : "Not quite. ") + (q.dataset.explain || "");
    result.className = "result " + (right ? "good" : "bad");
  });
});

// prompts for the Companion Agent
document.querySelectorAll(".prompt .copy").forEach(b => b.addEventListener("click", async () => {
  const text = b.parentElement.querySelector("pre").textContent;
  try { await navigator.clipboard.writeText(text); b.textContent = "Copied"; }
  catch (e) { const r = document.createRange(); r.selectNodeContents(b.parentElement.querySelector("pre"));
              const s = getSelection(); s.removeAllRanges(); s.addRange(r); b.textContent = "Selected — press Ctrl+C"; }
  setTimeout(() => { b.textContent = "Copy the prompt"; }, 2500);
}));

// feedback: only when the course names a server (course.yaml companion.api_url)
if (C.api_url) {
  let client = store.get("companion-client");
  if (!client) { client = Math.random().toString(36).slice(2) + Date.now().toString(36); store.set("companion-client", client); }
  const endpoint = C.api_url.replace(/\/+$/, "") + "/v1/feedback";
  const send = (box, kind, value, text) => fetch(endpoint, {method: "POST", headers: {"Content-Type": "text/plain"},
    body: JSON.stringify({v: 1, course: C.course, unit: C.unit, session: box.dataset.session, goal: box.dataset.goal,
                          kind, value, text, client, at: new Date().toISOString()})});
  document.querySelectorAll(".feedback").forEach(box => {
    box.hidden = false;
    const note = box.querySelector(".sent");
    const said = (ok) => { note.textContent = ok ? "Sent — thank you." : "Could not send it; try again later."; };
    const pick = (selector, value) => box.querySelectorAll(selector).forEach(b => b.setAttribute("aria-pressed", String(b.dataset.value === value)));
    const keyOf = kind => "companion-" + kind + "-" + box.dataset.goal;
    const votes = [["vote", ".vote"]];
    votes.forEach(([kind, selector]) => {
      const saved = store.get(keyOf(kind));
      if (saved) pick(selector, saved);
      box.querySelectorAll(selector).forEach(b => b.addEventListener("click", () => {
        pick(selector, b.dataset.value); store.set(keyOf(kind), b.dataset.value);
        send(box, kind, Number(b.dataset.value), "").then(r => said(r.ok || r.type === "opaque"), () => said(false));
      }));
    });
    box.querySelector(".send").addEventListener("click", () => {
      const area = box.querySelector("textarea"); const text = area.value.trim();
      if (!text) { note.textContent = "Write something first."; return; }
      send(box, "comment", null, text).then(r => { const ok = r.ok || r.type === "opaque"; said(ok); if (ok) area.value = ""; }, () => said(false));
    });
  });
}
}
"""


# -- NotebookLM sources -------------------------------------------------------------------------

def notebooklm_sources(page: Page, course: Course) -> list[tuple[str, str]]:
    """(name, Markdown) for every video item with a `brief` — the source the teacher gives
    NotebookLM to make that video."""
    unit = find_unit(course, page.unit_number)
    out = []
    goals = {str(g.get("id")): g for g in unit.goals() if isinstance(g, dict)}
    for raw in (unit.companion.data.get("parts") or []) if unit.companion else []:
        if not isinstance(raw, dict):
            continue
        goal = goals.get(str(raw.get("goal")), {})
        for n, item in enumerate(raw.get("items") or [], start=1):
            if isinstance(item, dict) and item.get("kind") == "video" and str(item.get("brief") or "").strip():
                name = f"{raw.get('goal')}-{n}"
                heading = item.get("title") or goal.get("prompt") or name
                out.append((name, f"# {heading}\n\n*{page.course_title}, unit {page.unit_number} — "
                                  f"for the Guiding Question: {goal.get('prompt', '')}*\n\n"
                                  f"{str(item['brief']).strip()}\n"))
    return out


def brief_html(title: str, text: str) -> str:
    return (f"<!DOCTYPE html><html><head><meta charset=\"utf-8\"><title>{esc(title)}</title><style>"
            "body{font:12pt/1.55 system-ui,sans-serif;margin:2cm;color:#111}h1{font-size:18pt}"
            "</style></head><body>" + markdown(text.replace("# ", "", 1) if text.startswith("# ") else text)
            .replace("<p>", "<h1>", 1).replace("</p>", "</h1>", 1) + "</body></html>")


# -- writing ------------------------------------------------------------------------------------

def time_report(page: Page) -> list[str]:
    lines = []
    for session in page.sessions:
        if not session.parts:
            lines.append(f"{session.session_id} {session.title}: not in the companion")
            continue
        minutes = "unknown (an item has no minutes)" if session.minutes is None else f"~{session.minutes:g} min"
        budget = f" of {session.budget:g}" if session.budget else ""
        lines.append(f"{session.session_id} {session.title}: {minutes}{budget}, overhead included — "
                     f"{len(session.parts)} part{'s' if len(session.parts) != 1 else ''}")
    return lines


def export(course: Course, unit_number: int, out: Path, *, notebooklm: bool = False,
           overwrite: bool = False) -> tuple[Page, list[WriteOutcome]]:
    """Write the page and its video files into `out`, and — asked — the NotebookLM sources."""
    page = load_page(course, unit_number)
    planned: list[tuple[Path, str | bytes]] = [(out / "index.html", page_html(page))]
    for src, local in sorted(page.media.items()):
        planned.append((out / src, local.read_bytes()))
    if notebooklm:
        from .quiz_export import ExportError as SlidesError, find_browser, pdf_from_html  # noqa: PLC0415
        browser = find_browser()
        sources = notebooklm_sources(page, course)
        if not sources:
            raise ExportError("no video in the companion has a `brief` — the source text for NotebookLM.")
        for name, text in sources:
            planned.append((out / "notebooklm" / f"{name}.md", text))
            if browser:
                try:
                    planned.append((out / "notebooklm" / f"{name}.pdf",
                                    pdf_from_html(brief_html(name, text), name, browser)))
                except SlidesError as exc:
                    page.notes.append(f"{name}: no PDF ({exc}); give NotebookLM the .md, or paste its text")
            else:
                page.notes.append(f"{name}: no PDF — neither Edge nor Chrome was found; give NotebookLM the "
                                  ".md file, or paste its text")
    return page, [write(path, content, overwrite=overwrite) for path, content in planned]


def add_media(course: Course, source: Path, name: str | None = None, *, overwrite: bool = False) -> tuple[str, WriteOutcome, float | None]:
    """Copy a video file into the course's `companion/media/`, through the write path. Returns its
    `src` for companion.md, the outcome and its length in seconds (MP4 and MOV)."""
    if not source.is_file():
        raise ExportError(f"{source}: no such file.")
    chosen = name or source.name
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", chosen).strip("-.") or "video"
    if Path(safe).suffix.lower() != source.suffix.lower():
        safe += source.suffix.lower()
    target = course.root / COMPANION_MEDIA / safe
    outcome = write(target, source.read_bytes(), overwrite=overwrite)
    return f"media/{safe}", outcome, media_seconds(source)
