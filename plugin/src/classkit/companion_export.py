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
* **Feedback** — a rating (1–5) under each block, and a comment at the end of each part — only when `course.yaml`
  names a server (`companion.api_url`); otherwise the page has none of it. What is sent is the contract
  in spec §8.11, so any server that implements it will do.
* **Light and dark**, switchable; it starts from the student's system setting and remembers the choice.
* **A book reference is shown only under its picture**; a bare one is left out.
* **Refusals, in code** (D-040): a book reference to instructor-only material, a video or picture that is not
  in the course's `companion/media/`, a reference the page cannot name.

Every file is written through the write path (invariant 5): an existing one is replaced only with
`overwrite`.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

from .approve import content_hash
from .model import COMPANION_MEDIA, Course, Unit
from .write import WriteOutcome, write

#: Languages written right to left: a text in one of them is shown so.
RTL = {"he", "ar", "fa", "ur", "yi"}
#: What a part's picture may be: a file a browser shows.
PICTURES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
#: How a prompt from the page begins, before the Guiding Question's ID: the mentor's rules know it (D-060).
HOME_SESSION = "Home session"
#: A place named by hand at a prompt's start ("Home session 1, Unit 2."): the ID says it.
OWN_PLACE = re.compile(r"^Home session (?:U\d+-S\d+(?:-G\d+)?|\d+,\s*Unit\s*\d+)[.:]?\s*", re.I)
#: Words: a longer prompt repeats what the AI Mentor knows already.
LONG_PROMPT = 60
#: Code longer than this may break at its spaces; a shorter piece stays on one line.
LONG_CODE = 24


class ExportError(Exception):
    """The companion cannot be exported as asked; the message says why and what to do."""


@dataclass
class Part:
    goal_id: str
    prompt: str
    est_minutes: float | None
    items: list[dict]
    see_also: list[str]  # the book references as a student reads them; a bare one is not shown
    #: "Go further": optional texts and prompts beyond what the part needs (D-057)
    more: list[dict] = field(default_factory=list)
    #: the references that have a picture: src, title, alt, and `ref` — the reference's own words
    pictures: list[dict] = field(default_factory=list)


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
    #: the digest of what the page is made from (`source_digest`), kept in the page
    source: str = ""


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
        raise ExportError(f"{src!r}: a video or picture file is named media/NAME — one file in the course's "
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


def picture_of(course: Course, page: Page, goal_id: str, ref: dict, words: str) -> dict | None:
    """A book reference's picture, its file noted for copying — None for a bare reference, which the
    page does not show."""
    picture = ref.get("picture")
    if not isinstance(picture, dict):
        return None
    src = str(picture.get("src") or "")
    local = media_file(course, src)
    if local is None or local.suffix.lower() not in PICTURES:
        raise ExportError(f"{goal_id}: the picture's src {src!r} is not a picture in "
                          f"{COMPANION_MEDIA.as_posix()}/ ({', '.join(sorted(PICTURES))}), as media/NAME.")
    if not local.is_file():
        raise ExportError(f"{goal_id}: the picture {src} is not on this machine ({COMPANION_MEDIA.as_posix()}/ "
                          "is kept out of git). Add it with `classkit add-media FILE`.")
    page.media[src] = local
    return {"src": src, "title": str(picture.get("title") or ""), "alt": str(picture.get("alt") or ""), "ref": words}


def source_digest(course: Course, unit_number: int) -> str:
    """What a page is made from: the unit's `companion.md` and its sessions, without their approval records."""
    unit = find_unit(course, unit_number)
    parts = [content_hash(doc.data, doc.body) for doc in [unit.companion, *unit.sessions] if doc is not None]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:16]


def source_state(course: Course, unit_number: int, page: Path) -> str:
    """What is wrong between an exported page and its source, in a sentence — or "" when it is current (D-060).
    The page carries its source's digest; the source is `companion.md`, never the page."""
    try:
        unit = find_unit(course, unit_number)
    except ExportError:
        return ""
    if unit.companion is None:
        return ""
    found = re.search(r'<meta name="class-kit-source" content="([0-9a-f]+)">', page.read_text(encoding="utf-8"))
    problems = []
    if not found:
        problems.append(f"the page does not say what it was made from (an earlier version of the plugin) — run "
                        f"`classkit export-companion {unit_number} --overwrite` to be sure it is current")
    elif found.group(1) != source_digest(course, unit_number):
        problems.append(f"the page is OLD: companion.md or a session changed after it was exported — run `classkit "
                        f"export-companion {unit_number} --overwrite` first")
    record = unit.companion.data.get("approved")
    if not isinstance(record, dict):
        problems.append("the companion is not approved")
    elif record.get("hash") != content_hash(unit.companion.data, unit.companion.body):
        problems.append("the companion was edited after it was approved")
    return "; ".join(problems)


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
    page.source = source_digest(course, unit_number)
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
            items, see_also, more, pictures = [], [], [], []
            for raw in raws:
                more += [m for m in raw.get("more") or [] if isinstance(m, dict) and m.get("kind") in ("text", "prompt")]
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
                for ref in raw.get("see_also") or []:
                    if isinstance(ref, dict):
                        words = reference_text(course, materials, ref)
                        see_also.append(words)
                        picture = picture_of(course, page, goal_id, ref, words)
                        if picture:
                            pictures.append(picture)
            if page.settings.get("agent_repo_url"):
                long = [i for i in [*items, *more] if i.get("kind") == "prompt" and len(str(i.get("text") or "").split()) > LONG_PROMPT]
                page.notes += [f"{goal_id}: the prompt is {len(str(i['text']).split())} words long — the AI Mentor already knows "
                               "the course and how to teach, and the page adds the place and the question: keep only what "
                               "the student wants to do" for i in long]
            session.parts.append(Part(goal_id, str(goal.get("prompt") or ""), est, items, see_also, more, pictures))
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
        long = ' class="long"' if len(html.unescape(match.group(1))) > LONG_CODE else ""
        codes.append(f"<code{long}>{match.group(1)}</code>")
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


def direction(language: str) -> str:
    return ' dir="rtl"' if language.split("-")[0] in RTL else ""


def sign(path: str) -> str:
    return ('<svg class="sign" width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.6" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{path}</svg>')


KIND_SIGN = {"video": sign('<path d="M6 4.2v9.6l7.6-4.8z"/>'),
             "text": sign('<path d="M3.5 5h11M3.5 9h11M3.5 13h6.5"/>'),
             "picture": sign('<rect x="2.5" y="3.5" width="13" height="11" rx="1.5"/><path d="M3 12.5L6.5 9l3 3 2-2 3.5 3"/>'),
             "prompt": sign('<path d="M3 4.5h12v8H8.5L5.5 15v-2.500H3z"/>')}
KIND_LABEL = {"video": "Watch", "text": "Read", "prompt": "Ask an AI"}


def rating(item: dict, key: str) -> str:
    """One block's stars, by its kind and title — in the feedback section, shown only when the course
    names a server (D-057)."""
    kind = KIND_LABEL.get(item.get("kind"))
    if not kind:
        return ""
    title = f' <span>{esc(item["title"])}</span>' if item.get("title") else ""
    return (f'<div class="rate" data-item="{esc(key)}" hidden><p>{kind}{title}</p><div class="stars">'
            + "".join(f'<button type="button" class="star" data-value="{n}" aria-label="{n} of 5">★</button>'
                      for n in range(1, 6))
            + '</div><span class="sent" aria-live="polite"></span></div>')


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
        player = f'<video src="{esc(src)}#t=0.1" controls preload="metadata" playsinline></video>'
    questions = "".join(render_question(q, f"{key}-q{n}") for n, q in enumerate(item.get("questions") or [], 1)
                        if isinstance(q, dict))
    return (f'<figure class="video" data-lang="{esc(language)}"><figcaption><b>{title}</b>'
            f'{"<span>" + esc(language.upper()) + "</span>" if language else ""}</figcaption>'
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


def home_session_prompt(goal_id: str, goal: str, text: str) -> str:
    """The prompt a student copies to the AI Mentor (D-060): the place's ID, the Guiding Question, and what the
    student wants to do. `templates/mentor/` tells the mentor how to read the first line; the question is there
    for a chat that cannot open the unit's list. Whatever `companion.md` says of the place is not said twice."""
    text = OWN_PLACE.sub("", text.strip()).strip()
    question = "" if " ".join(goal.split()) in " ".join(text.split()) else f"My question: {goal.strip()}\n\n"
    return f"{HOME_SESSION} {goal_id}\n\n{question}{text}".strip()


def render_item(item: dict, key: str, settings: dict, part: Part | None = None) -> str:
    """One block of a part — a video, a text or a prompt — under its kind, with its rating. No
    minutes: the time is the teacher's to check, not the student's to watch."""
    kind = item.get("kind")
    language = str(item.get("language") or "")
    if kind == "video":
        body = render_video(item, key)
    elif kind == "text":
        title = f"<h4>{esc(item['title'])}</h4>" if item.get("title") else ""
        body = f'<div class="text"{direction(language)}>{title}{markdown(str(item.get("body") or ""))}</div>'
    elif kind == "prompt":
        agent = settings.get("agent_repo_url")
        # No Companion Agent yet: the prompt stands on its own, so any AI assistant can take it (D-057)
        text = str(item.get("text") or "")
        if agent and part:
            text = home_session_prompt(part.goal_id, part.prompt, text)
        lead = (f'Copy this suggested prompt into <a href="{esc(agent)}" target="_blank" rel="noopener">the course\'s '
                'AI Mentor</a>.' if agent else
                'Copy this suggested prompt into an AI assistant: Claude, ChatGPT or Gemini.')
        lead += " Feel free to edit it before sending."
        body = (f'<div class="prompt"><p class="lead">{lead}</p>'
                f'<div class="copybox"><pre{direction(language)}>{esc(text)}</pre>'
                '<button type="button" class="copy" aria-label="Copy the prompt" title="Copy the prompt">'
                '<svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.5" '
                'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><g class="sheets"><rect x="6.5" y="6.5" '
                'width="9" height="9" rx="2"/><path d="M11.5 3.8A1.8 1.8 0 0 0 9.7 2.5H4.5a2 2 0 0 0-2 2v5.2a1.8 1.8 0 0 0 1.3 1.8"/></g>'
                '<path class="tick" d="M3.5 9.5l3.7 3.7 7.3-8"/></svg></button><span class="copied" aria-live="polite"></span>'
                '<button type="button" class="more" aria-expanded="false">Show the whole prompt</button></div></div>')
    else:
        return ""
    return (f'<section class="block" data-kind="{esc(kind)}"><p class="kind">{KIND_SIGN[kind]}{KIND_LABEL[kind]}</p>'
            f'{body}</section>')


def render_picture(picture: dict) -> str:
    """A picture, and under it where the book treats it — never the reference alone (D-057)."""
    title = f'<figcaption>{esc(picture["title"])}</figcaption>' if picture["title"] else ""
    return (f'<figure class="picture"><p class="kind">{KIND_SIGN["picture"]}Picture</p>{title}'
            f'<img src="{esc(picture["src"])}" alt="{esc(picture["alt"] or picture["title"])}" loading="lazy">'
            f'<p class="ref">In the book: {esc(picture["ref"])}</p></figure>')


def whole_slices(text: str) -> str:
    """Keep `A[1:i-1]` on one line: a browser would break it at its hyphen."""
    return re.sub(r"\w+\[[^\]\s]*\]", r'<span class="whole">\g<0></span>', text)


def render_part(page: Page, session: Session, part: Part, number: int = 1) -> str:
    """One guiding question, alone on the page: its card, and beside it what the card holds."""
    key = part.goal_id
    blocks = "".join(render_item(item, f"{key}-{n}", page.settings, part) for n, item in enumerate(part.items, 1))
    blocks += "".join(render_picture(picture) for picture in part.pictures)
    further = ""
    if part.more:
        further = ('<div class="further"><p class="kind">Go further · optional</p>'
                   + "".join(render_item(item, f"{key}-m{n}", page.settings, part) for n, item in enumerate(part.more, 1))
                   + "</div>")
    ratings = ("".join(rating(item, f"{key}-{n}") for n, item in enumerate(part.items, 1))
               + "".join(rating(item, f"{key}-m{n}") for n, item in enumerate(part.more, 1)))
    comment = ('<div class="feedback" hidden><h3>Tell your teacher: help us improve</h3><p class="why">Which parts helped you? Your answers '
               f'are anonymous, and only your teacher sees them.</p>{ratings}'
               '<div class="comment"><textarea rows="1" aria-label="What should we change or explain better?" '
               'placeholder="What should we change or explain better?"></textarea>'
               '<button type="button" class="send">Send</button></div><p class="sent" aria-live="polite"></p></div>')
    # the student's own check, kept in their browser: it moves the line on (no server, no mark)
    can = '<button type="button" class="{}" aria-pressed="false">I can answer this question</button>'
    ask = (f'<div class="ask"><header class="gq"><span class="label">Guiding question {number}</span>'
           f'<span class="where"> of {len(session.parts)}</span>'
           f'<h2 tabindex="-1">{whole_slices(esc(part.prompt))}</h2></header>'
           f'<div class="mark">{can.format("can main")}</div></div>')
    # on a small screen, a bar at the foot: Back and Next always, the question once it has scrolled away,
    # and its button when the student opens the question there
    pin = (f'<div class="pin"><button type="button" class="go-back" aria-label="Back"></button><p>{whole_slices(esc(part.prompt))}</p>'
           '<button type="button" class="lift" aria-expanded="false" aria-label="Show the whole question"></button>'
           f'{can.format("can pinned")}<button type="button" class="go-next" aria-label="Next question"></button></div>')
    return (f'<article class="part" id="{esc(key)}" data-goal="{esc(key)}" data-session="{esc(session.session_id)}" hidden>'
            f'{ask}<div class="read"><div class="track">{blocks}{further}</div>'
            f'<div class="turn">{can.format("can")}</div>{comment}</div>{pin}</article>')


def page_html(page: Page) -> str:
    sessions = [s for s in page.sessions if s.parts]
    total = sum(len(s.parts) for s in sessions)
    side, panels = [], []
    for index, session in enumerate(sessions):
        nxt = sessions[index + 1] if index + 1 < len(sessions) else None
        questions = "".join(
            f'<li data-goal="{esc(p.goal_id)}"><a href="#{esc(p.goal_id)}" title="{esc(p.prompt)}"><span class="node" aria-hidden="true">{n}</span>'
            f'<span class="q">{esc(p.prompt)}</span></a></li>' for n, p in enumerate(session.parts, 1))
        side.append(f'<div class="group" data-session="{esc(session.session_id)}">'
                    f'<button type="button" class="sess" aria-expanded="false" title="{esc(session.title)}"><span class="dot" data-n="{session.number}">'
                    f'{session.number}</span><span class="name">{esc(session.title)}</span>'
                    f'<span class="tally">0/{len(session.parts)}</span><span class="chev" aria-hidden="true"></span></button><ol>{questions}</ol></div>')
        finish = (f'<div class="finish" hidden><span class="seal" aria-hidden="true">✓</span><div><b>Session {session.number} '
                  f'done</b><p>You can answer all {len(session.parts)} of its guiding questions.'
                  + (f' Next: session {nxt.number}, {esc(nxt.title)}.' if nxt else
                     ' That was the last session — you are ready for the class meeting.') + '</p></div></div>')
        strip = "".join(f'<a href="#{esc(p.goal_id)}" data-go="{esc(p.goal_id)}" data-n="{n}" aria-label="Question {n}"></a>'
                        for n, p in enumerate(session.parts, 1))
        parts = "".join(render_part(page, session, p, n) for n, p in enumerate(session.parts, 1))
        panels.append(f'<section class="session" id="{esc(session.session_id)}" data-number="{session.number}" hidden>'
                      f'<nav class="strip" aria-label="This session\'s questions">{strip}</nav>{parts}{finish}</section>')
    languages = sorted({str(i.get("language")) for s in sessions for p in s.parts for i in p.items
                        if i.get("kind") == "video" and i.get("language")})
    language_switch = ""
    if len(languages) > 1:
        language_switch = ('<div class="langs" role="group" aria-label="Video language"><span>Videos in</span>'
                           + "".join(f'<button type="button" class="lang" data-lang="{esc(code)}">{esc(code.upper())}</button>'
                                     for code in languages) + "</div>")
    hues = "".join(f'<button type="button" data-hue="{name}" aria-label="{name.capitalize()}" title="{name.capitalize()}">'
                   f'<span style="background:{light["accent"]};background:light-dark({light["accent"]},{dark["accent"]})"></span></button>'
                   for name, (light, dark) in PALETTES.items())
    config = {"api_url": page.settings.get("api_url", ""), "course": page.course_code or page.course_title,
              "unit": page.unit_id, "languages": languages, "lang": page.language.split("-")[0]}
    config_json = json.dumps(config, ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!DOCTYPE html>
<html lang="{esc(page.language)}" data-palette="{esc(palette_of(page))}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="class-kit-source" content="{esc(page.source)}">
<title>{esc(page.title)} — Home Session Companion</title>
<script>try{{var t=localStorage.getItem("companion-theme");if(t)document.documentElement.dataset.theme=t;var h=localStorage.getItem("companion-hue");if(h)document.documentElement.dataset.palette=h}}catch(e){{}}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,500;8..60,600&family=JetBrains+Mono:wght@400;600&display=swap">
<style>{STYLE}</style>
</head>
<body>
<header class="top">
  <p class="course"><button type="button" id="menu" aria-label="Sessions" title="Sessions" aria-controls="side" aria-expanded="false"><span class="lines" aria-hidden="true"></span></button><b>{esc(page.course_title)}</b>
  <span>/ Unit {page.unit_number}</span></p>
  <div class="tools">{language_switch}<span class="count" id="count">0 of {total}<span class="word"> questions</span></span>
  <div class="hue"><button type="button" id="hue" aria-label="Colour" title="Colour" aria-expanded="false" aria-controls="hues"><span></span></button>
  <div id="hues" role="group" aria-label="Colour" hidden>{hues}</div></div>
  <button type="button" id="theme" aria-label="Switch light or dark" title="Light or dark"><svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><circle cx="9" cy="9" r="7" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M9 2a7 7 0 0 1 0 14z" fill="currentColor"/></svg></button></div>
  <span class="bar" aria-hidden="true"><span id="bar"></span></span>
</header>
<div class="shell" id="shell">
<nav class="side" id="side" aria-label="Sessions and guiding questions">
  <h1>{esc(page.title)}</h1>
  <p class="intro">Home study before the class meeting</p>
  {"".join(side)}
</nav>
<div class="veil" id="veil"></div>
<div class="work">
  <main>
    {"".join(panels)}
    <nav class="steps" aria-label="Previous and next question"><button type="button" id="back" title="Back">Back</button>
    <button type="button" id="next">Next question</button></nav>
  </main>
<footer>Home Session Companion for {esc(page.course_title)}</footer>
</div>
</div>
<script type="application/json" id="companion-config">{config_json}</script>
<script>{SCRIPT}</script>
</body>
</html>
"""


#: The page's colour themes, chosen per course (`course.yaml` `companion.theme`), each light and dark.
PALETTES = {
    "terracotta": (
        dict(bg="#faf6f2", card="#ffffff", ink="#1c1b1a", muted="#5f5d59", line="#e6e3de",
             edge="#cbc7c0", accent="#b4431f", accent_ink="#ffffff", deep="#8a3215", accent_soft="#fbe7de",
             note="#fff6df", note_line="#f0dca4", good="#1d7a3a", bad="#b3261e", star="#b87a00"),
        dict(bg="#14100e", card="#1e1916", ink="#f3f2f0", muted="#b3b1ad", line="#3a302a",
             edge="#625f5b", accent="#ff9068", accent_ink="#12100e", deep="#ffc2ab", accent_soft="#40261b",
             note="#291e18", note_line="#5e4030", good="#86efac", bad="#ff9b8f", star="#fbbf24")),
    "indigo": (
        dict(bg="#f5f6fa", card="#ffffff", ink="#1c1b1a", muted="#5f5d59", line="#e6e3de",
             edge="#cbc7c0", accent="#3538cd", accent_ink="#ffffff", deep="#2a2da4", accent_soft="#e8e9fc",
             note="#fff6df", note_line="#f0dca4", good="#1d7a3a", bad="#b3261e", star="#b87a00"),
        dict(bg="#0e0e12", card="#18181e", ink="#f3f2f0", muted="#b3b1ad", line="#303038",
             edge="#625f5b", accent="#8f9dff", accent_ink="#12100e", deep="#c3cbff", accent_soft="#262a45",
             note="#1d1e2a", note_line="#434a78", good="#86efac", bad="#ff9b8f", star="#fbbf24")),
    "teal": (
        dict(bg="#f3f8f7", card="#ffffff", ink="#1c1b1a", muted="#5f5d59", line="#e6e3de",
             edge="#cbc7c0", accent="#0f766e", accent_ink="#ffffff", deep="#0b5a54", accent_soft="#dcf1ee",
             note="#fff6df", note_line="#f0dca4", good="#1d7a3a", bad="#b3261e", star="#b87a00"),
        dict(bg="#0d1010", card="#171b1b", ink="#f3f2f0", muted="#b3b1ad", line="#2e3535",
             edge="#625f5b", accent="#2dd4bf", accent_ink="#12100e", deep="#99f0e4", accent_soft="#173733",
             note="#182422", note_line="#2b5a53", good="#86efac", bad="#ff9b8f", star="#fbbf24")),
    "violet": (
        dict(bg="#f8f6fc", card="#ffffff", ink="#1c1b1a", muted="#5f5d59", line="#e6e3de",
             edge="#cbc7c0", accent="#6d28d9", accent_ink="#ffffff", deep="#4c1d95", accent_soft="#ede7fb",
             note="#fff6df", note_line="#f0dca4", good="#1d7a3a", bad="#b3261e", star="#b87a00"),
        dict(bg="#100e13", card="#1a181f", ink="#f3f2f0", muted="#b3b1ad", line="#33303a",
             edge="#625f5b", accent="#b194ff", accent_ink="#12100e", deep="#d9caff", accent_soft="#332a4a",
             note="#221d2c", note_line="#55467d", good="#86efac", bad="#ff9b8f", star="#fbbf24")),
    "forest": (
        dict(bg="#f4f8f5", card="#ffffff", ink="#1c1b1a", muted="#5f5d59", line="#e6e3de",
             edge="#cbc7c0", accent="#1f5c3d", accent_ink="#ffffff", deep="#123a26", accent_soft="#e0eee5",
             note="#fff6df", note_line="#f0dca4", good="#1d7a3a", bad="#b3261e", star="#b87a00"),
        dict(bg="#0e100e", card="#181b18", ink="#f3f2f0", muted="#b3b1ad", line="#303530",
             edge="#625f5b", accent="#5ddb86", accent_ink="#12100e", deep="#b4f3c8", accent_soft="#1d3a27",
             note="#1a241c", note_line="#325c3f", good="#86efac", bad="#ff9b8f", star="#fbbf24")),
    "burgundy": (
        dict(bg="#fbf6f7", card="#ffffff", ink="#1c1b1a", muted="#5f5d59", line="#e6e3de",
             edge="#cbc7c0", accent="#8a1f3c", accent_ink="#ffffff", deep="#5c1327", accent_soft="#f7e3e8",
             note="#fff6df", note_line="#f0dca4", good="#1d7a3a", bad="#b3261e", star="#b87a00"),
        dict(bg="#130f10", card="#1d1819", ink="#f3f2f0", muted="#b3b1ad", line="#393032",
             edge="#625f5b", accent="#ff7d96", accent_ink="#12100e", deep="#ffc0cc", accent_soft="#45222b",
             note="#2a1c1f", note_line="#693742", good="#86efac", bad="#ff9b8f", star="#fbbf24")),
    "ocean": (
        dict(bg="#f3f8fa", card="#ffffff", ink="#1c1b1a", muted="#5f5d59", line="#e6e3de",
             edge="#cbc7c0", accent="#0d5c75", accent_ink="#ffffff", deep="#083c4d", accent_soft="#ddeef4",
             note="#fff6df", note_line="#f0dca4", good="#1d7a3a", bad="#b3261e", star="#b87a00"),
        dict(bg="#0d0f12", card="#171a1e", ink="#f3f2f0", muted="#b3b1ad", line="#2f343a",
             edge="#625f5b", accent="#45bdf5", accent_ink="#12100e", deep="#b0e2fb", accent_soft="#1a3547",
             note="#18222a", note_line="#2c546b", good="#86efac", bad="#ff9b8f", star="#fbbf24")),
    "amber": (
        dict(bg="#faf8f2", card="#ffffff", ink="#1c1b1a", muted="#5f5d59", line="#e6e3de",
             edge="#cbc7c0", accent="#8a5a00", accent_ink="#ffffff", deep="#6b4500", accent_soft="#fbefd2",
             note="#fff6df", note_line="#f0dca4", good="#1d7a3a", bad="#b3261e", star="#b87a00"),
        dict(bg="#16130f", card="#201c16", ink="#f3f2f0", muted="#b3b1ad", line="#3a3327",
             edge="#625f5b", accent="#fbbf24", accent_ink="#12100e", deep="#fde68a", accent_soft="#42340f",
             note="#2a2413", note_line="#6b5a22", good="#86efac", bad="#ff9b8f", star="#fbbf24")),
}

DEFAULT_PALETTE = "terracotta"


def palette_of(page: Page) -> str:
    theme = str(page.settings.get("theme") or "")
    return theme if theme in PALETTES else DEFAULT_PALETTE


def _palette_css() -> str:
    def values(colours: dict) -> str:
        return ";".join(f"--{key.replace('_', '-')}:{value}" for key, value in colours.items())
    rules = []
    for name, (light, dark) in PALETTES.items():
        root = f':root[data-palette="{name}"]'
        rules += [f"{root}{{color-scheme:light;{values(light)}}}",
                  f"{root}[data-theme=dark]{{color-scheme:dark;{values(dark)}}}",
                  f"@media (prefers-color-scheme:dark){{{root}:not([data-theme=light]){{color-scheme:dark;{values(dark)}}}}}"]
    return "\n".join(rules)


LAYOUT = """
:root{--sans:"Source Sans 3",system-ui,-apple-system,"Segoe UI",sans-serif;--serif:"Source Serif 4",Georgia,serif;
--mono:"JetBrains Mono",ui-monospace,Consolas,monospace;--top:60px;--rail:76px;--ask:350px}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important;scroll-behavior:auto!important}}
*,*::before,*::after{box-sizing:border-box;min-width:0}
[hidden]{display:none!important}
html{scrollbar-color:var(--edge) transparent}
body{margin:0;background:var(--bg);color:var(--ink);font:18px/1.65 var(--sans)}
a{color:var(--accent)}
code{font-family:var(--mono);font-size:.86em;color:var(--deep);white-space:nowrap}
code.long{white-space:normal}   /* a whole formula: it breaks at its spaces, never out of its column */
.whole{white-space:nowrap}
button{font:500 16px/1.2 var(--sans);color:var(--ink);min-height:44px;padding:0 20px;border-radius:8px;border:1px solid var(--edge);
background:transparent;cursor:pointer;transition:background .15s,border-color .15s,color .15s}
button:hover{border-color:var(--ink)}
button:disabled{opacity:.45;cursor:default;border-color:var(--edge)}
:is(button,a,input,textarea):focus-visible{outline:3px solid var(--accent);outline-offset:2px}
input{accent-color:var(--accent)}
figure{margin:0}

/* header: the unit's progress is the line it stands on */
.top{position:sticky;top:0;z-index:5;height:var(--top);display:flex;align-items:center;justify-content:space-between;gap:16px;
padding:0 24px 0 16px;background:var(--bg)}
.course{margin:0;display:flex;align-items:center;gap:8px;font-size:16px}
.course b{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.course > span{flex:none;color:var(--muted)}
.tools{flex:none;display:flex;gap:4px;align-items:center}
.count{margin-right:8px;font-size:15px;color:var(--muted);font-variant-numeric:tabular-nums}
.top .bar{position:absolute;inset:auto 0 0 0;height:2px;background:var(--line)}
.bar span{display:block;height:100%;width:0;background:var(--accent);transition:width .5s ease}
#menu,#theme{flex:none;width:44px;padding:0;border-color:transparent;display:flex;align-items:center;justify-content:center}
:is(#menu,#theme):hover{background:var(--accent-soft)}
/* the colour: a circle of it, and the others behind it */
.hue{position:relative;display:flex}
#hue{width:44px;padding:0;border-color:transparent;display:flex;align-items:center;justify-content:center}
#hue:hover{background:var(--accent-soft)}
:is(#hue,#theme,#menu,#hues button,.copy){border-radius:50%}
#hue span{width:18px;height:18px;border-radius:50%;background:var(--accent)}
#hues{position:absolute;top:50px;right:-44px;display:grid;grid-template-columns:repeat(4,44px);padding:8px;border-radius:12px;background:var(--card);
border:1px solid var(--line);box-shadow:0 16px 44px rgba(0,0,0,.16)}
#hues button{width:44px;padding:0;border:0;display:flex;align-items:center;justify-content:center}
#hues span{width:24px;height:24px;border-radius:50%;transition:transform .15s}#hues button:hover span{transform:scale(1.15)}
#hues [aria-pressed=true] span{box-shadow:0 0 0 3px var(--card),0 0 0 5px var(--ink)}
.lines{position:relative;width:18px;height:12px;border:solid currentColor;border-width:1.6px 0}
.lines::after{content:"";position:absolute;inset:3.6px 0 auto;height:1.6px;background:currentColor}
.langs{display:flex;gap:6px;align-items:center;font-size:15px;color:var(--muted)}
.lang{padding:0 12px}.lang[aria-pressed=true]{background:var(--accent-soft);color:var(--deep);border-color:transparent}

/* the sessions: a rail of numbers, or wide with the titles */
.shell{display:grid;grid-template-columns:var(--rail) minmax(0,1fr);align-items:start}
.shell.wide{--rail:310px}
.side{position:sticky;top:var(--top);z-index:3;height:calc(100vh - var(--top));overflow:hidden auto;scrollbar-width:none;padding:22px 12px;
transition:width .2s ease}
:is(.wide,.peek) .side{background:var(--card);box-shadow:1px 0 0 var(--line)}
.peek:not(.wide) .side{box-shadow:24px 0 60px rgba(0,0,0,.14)}
.veil{display:none}
h1{margin:0 12px;font:600 23px/1.25 var(--serif)}
.intro{margin:4px 12px 16px;font-size:15px;line-height:1.45;color:var(--muted)}
.sess{width:100%;display:flex;gap:12px;align-items:center;text-align:left;border:0;padding:8px 12px;line-height:1.3}
.sess:hover,.side li a:hover{background:var(--accent-soft)}
.sess .name{flex:1}.group:not(.current) .sess{color:var(--muted)}
.dot,.node{flex:none;width:26px;height:26px;display:flex;align-items:center;justify-content:center;font-size:14px;line-height:1;font-weight:600;
border:1.5px solid var(--edge);color:var(--muted)}
.dot{border-radius:6px}
.group.current .dot{border-color:var(--ink);color:var(--ink)}
.group.complete .dot{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.tally{font-size:14px;font-weight:400;color:var(--muted);font-variant-numeric:tabular-nums}
.chev{flex:none;width:7px;height:7px;border:solid var(--muted);border-width:0 1.6px 1.6px 0;transform:rotate(-45deg);transition:transform .2s}
.group.open .chev{transform:translateY(-2px) rotate(45deg)}
.side ol{list-style:none;margin:2px 0 12px;padding:0}
.group:not(.open) ol{display:none}
.side li{position:relative}
.side li:not(:last-child)::after{content:"";position:absolute;left:24px;top:35px;bottom:-9px;width:2px;background:var(--line)}
.side li.done:not(:last-child)::after{background:var(--accent)}
.side li a{display:flex;gap:12px;padding:9px 12px;border-radius:8px;color:var(--muted);text-decoration:none;font-size:15px;line-height:1.4}
.side li.here a{color:var(--ink);font-weight:600}
.node{border-radius:50%;background:var(--bg);position:relative;z-index:1}
.side li.here .node{border-color:var(--accent);color:var(--accent);box-shadow:0 0 0 4px var(--accent-soft)}
.side li.done .node{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.side .q{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}

/* two panes: the question holds still, what teaches it goes by */
.work{min-height:calc(100vh - var(--top));background:linear-gradient(90deg,var(--bg) var(--ask),var(--card) var(--ask))}
.part{display:grid;grid-template-columns:var(--ask) minmax(0,1fr);align-items:start}
.ask{position:sticky;top:var(--top);max-height:calc(100vh - var(--top));overflow:auto;scrollbar-width:none;padding:60px 36px 40px 24px}
.gq .label{font-weight:600;font-size:15px}.gq .where{font-size:15px;color:var(--muted)}
.gq h2{margin:10px 0 0;font:500 20px/1.5 var(--serif);text-wrap:pretty;outline:0}
.mark{margin-top:26px;display:flex;flex-wrap:wrap;gap:10px}.mark .can{min-height:44px}
.go-next,.go-back{display:none}
.can{min-height:48px;background:var(--accent);border-color:var(--accent);color:var(--accent-ink);font-weight:600}
.can:hover{border-color:var(--accent);filter:brightness(1.08)}
.can[aria-pressed=true]{background:transparent;border-color:var(--accent);color:var(--deep)}
/* marked: a tick alone; its words stay for screen readers, and a press takes the mark back */
.part.done :is(.main,.turn .can){width:44px;height:44px;min-height:44px;padding:0;font-size:0;display:flex;align-items:center;justify-content:center;border-radius:50%}
.part.done :is(.main,.turn .can)::before{content:"";width:8px;height:15px;border:solid currentColor;border-width:0 2.4px 2.4px 0;transform:translateY(-2px) rotate(45deg)}
.read,.finish,.steps{max-width:764px;padding-left:64px;padding-right:36px}
.read{padding-top:60px}
.finish,.steps,footer{margin-left:var(--ask)}
.turn,.pin,.strip{display:none}

/* what teaches it, down a line; each block's sign stands on the line */
.track{position:relative;display:flex;flex-direction:column;gap:76px;padding-left:44px}
.track::before{content:"";position:absolute;left:15px;top:16px;bottom:0;width:1px;background:var(--line)}
.block,.further,.picture{position:relative}
.kind{margin:0 0 10px;font-size:16px;line-height:32px;color:var(--muted)}
.sign{position:absolute;left:-44px;top:0;width:32px;height:32px;padding:7px;border-radius:50%;background:var(--accent-soft);color:var(--deep)}
.further{display:flex;flex-direction:column;gap:56px}.further > .kind{margin-bottom:-36px;font-weight:600;color:var(--ink)}
.text{max-width:35em;text-wrap:pretty}
.text h4,.video figcaption b{font:600 21px/1.4 var(--sans)}
.text h4{margin:0 0 14px}.text p{margin:0 0 20px}
.text ul,.text ol{margin:0 0 24px;padding-left:20px}.text li{margin:0 0 12px;padding-left:6px}.text li::marker{color:var(--muted)}
.text strong{font-weight:600}.text > :last-child{margin-bottom:0}
.video figcaption{display:flex;gap:12px;justify-content:space-between;align-items:baseline;margin-bottom:14px}
.video figcaption span{color:var(--muted);font-size:15px}
.player{position:relative;aspect-ratio:16/9;background:#000;border-radius:8px;overflow:hidden}
.player :is(iframe,video){position:absolute;inset:0;width:100%;height:100%;border:0}
.player .offline{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding:20px;text-align:center;color:#fff}

/* a picture, on white in the dark too: a drawing made for paper stays readable */
.picture figcaption{margin-bottom:14px;font-weight:600;line-height:1.45;max-width:34em}
.picture img{display:block;max-width:100%;height:auto;background:#fff;border-radius:8px}
.picture .ref{margin:14px 0 0;font-size:15px;line-height:1.5;color:var(--muted)}

/* questions on a video: one list, told right from wrong by sign and colour */
.question{margin-top:40px}
.question .q{margin:0 0 12px;font-weight:600;line-height:1.5;max-width:34em}
.choices{margin-bottom:16px;border-top:1px solid var(--line)}
.choices label{display:grid;grid-template-columns:20px 18px 1fr auto;gap:10px;align-items:baseline;padding:12px 10px;border-bottom:1px solid var(--line);cursor:pointer}
.choices label b{font-weight:600;color:var(--muted)}
.choices label:hover,.choices label:has(:checked){background:var(--accent-soft)}
.choices label.right{background:color-mix(in srgb,var(--good) 13%,var(--card))}.choices label.right::after{content:"✓";color:var(--good);font-weight:700}
.choices label.wrong{background:color-mix(in srgb,var(--bad) 11%,var(--card))}.choices label.wrong::after{content:"✕";color:var(--bad);font-weight:700}
.question input[type=number]{font:inherit;padding:8px 12px;border-radius:8px;border:1px solid var(--edge);background:transparent;color:var(--ink);margin:0 10px 12px 0;width:12em}
.result{margin:12px 0 0;max-width:35em}.result.good{color:var(--good)}.result.bad{color:var(--bad)}

.prompt .lead{margin:0 0 16px;max-width:35em}
.copybox{position:relative}
.prompt pre{white-space:pre-wrap;font:16px/1.6 var(--sans);color:var(--muted);background:var(--bg);border-radius:8px;margin:0;padding:20px 64px 60px 22px;
max-height:14em;overflow:hidden}
.copybox::after{content:"";position:absolute;inset:auto 0 0 0;height:104px;border-radius:0 0 8px 8px;pointer-events:none;background:linear-gradient(transparent,var(--bg) 58%)}
.copybox .more{position:absolute;z-index:1;left:12px;bottom:6px;border:0;padding:0 10px;color:var(--deep)}.more:hover{text-decoration:underline}
.copybox:is(.all,.short) pre{max-height:none}.copybox.all::after,.copybox.short::after,.copybox.short .more{display:none}.copybox.short pre{padding-bottom:20px}
.copy{position:absolute;top:8px;right:8px;width:44px;padding:0;border-color:transparent;background:var(--bg);display:flex;align-items:center;justify-content:center}
.copy:hover{background:var(--accent-soft);border-color:transparent}
.copy .tick,.copy.ok .sheets{display:none}.copy.ok{color:var(--good)}.copy.ok .tick{display:inline;stroke-width:2}
.copied{position:absolute;top:56px;right:8px;font-size:14px;line-height:1.4;background:var(--ink);color:var(--card);border-radius:6px;padding:4px 10px}
.copied:empty{display:none}

/* feedback: another matter than the lesson, so another colour */
.feedback{margin:56px 0 0 44px;padding:18px 22px 20px;border-radius:12px;background:color-mix(in srgb,var(--accent-soft) 62%,var(--card))}
.feedback h3{margin:0;font:600 17px/1.4 var(--sans)}.why{margin:0 0 8px;font-size:15px;line-height:1.45;color:var(--muted)}
.rate{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;column-gap:16px;border-top:1px solid color-mix(in srgb,var(--accent) 18%,transparent)}
.rate p{margin:0;font-size:15px;line-height:1.35;font-weight:600}.rate p span{font-weight:400;color:var(--muted);margin-left:4px}
.rate .sent{grid-column:1/-1;text-align:right}.rate .sent:empty{display:none}
.stars{display:flex;margin-right:-5px}
.star{min-height:36px;min-width:28px;padding:0 4px;border:0;color:color-mix(in srgb,var(--muted) 45%,transparent);font-size:19px;line-height:1}
.stars:hover .star:not(:hover ~ .star),.star[aria-pressed=true]{color:var(--star)}
.comment{display:flex;gap:10px;align-items:flex-end;padding-top:12px;border-top:1px solid color-mix(in srgb,var(--accent) 18%,transparent)}
.comment textarea{flex:1;min-width:0;min-height:44px;font:400 16px/1.5 var(--sans);color:var(--ink);background:var(--card);border:1px solid var(--edge);border-radius:8px;padding:9px 12px;resize:vertical;field-sizing:content;max-height:12em}
.comment textarea::placeholder{color:var(--muted);opacity:1}
.feedback .send{background:var(--card)}
.sent{margin:0;color:var(--muted);font-size:14px}.feedback > .sent{margin-top:6px}.feedback > .sent:empty{display:none}

.finish{display:flex;gap:16px;align-items:center;margin-top:48px}
.finish > div{flex:1}
.finish .seal{flex:none;width:32px;height:32px;margin-right:-4px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:var(--accent);color:var(--accent-ink);font-size:15px;font-weight:700}
.finish b{font:600 21px/1.4 var(--serif)}.finish p{margin:0;color:var(--muted)}
.steps{display:flex;justify-content:space-between;gap:12px;padding-top:40px;padding-bottom:72px}
.steps::before{content:none}#back{margin-left:44px}
#back:disabled{visibility:hidden}
footer{padding:0 36px 28px 108px;font-size:14px;color:var(--muted)}

@media (min-width:901px){
.shell:not(.wide,.peek) :is(h1,.intro,.name,.tally,.chev,.side .q){position:absolute;width:1px;height:1px;margin:0;overflow:hidden;clip-path:inset(50%)}
.shell:not(.wide,.peek) .side :is(.sess,li a){justify-content:center;padding:7px 0}
.shell:not(.wide,.peek) .side li:not(:last-child)::after{left:25px;top:33px;bottom:-7px}
.shell:not(.wide,.peek) .side :is(.sess,li a):hover{background:none}
.peek:not(.wide) .side{width:310px}}
/* the way on: arrows at the foot of the page, always in reach; Next takes the colour once the question is marked */
@media (min-width:901px){.steps{position:fixed;right:32px;bottom:28px;z-index:2;margin:0;padding:0!important;align-items:center;gap:8px}
.steps button{font-size:0;padding:0;margin:0!important;border-radius:50%;display:flex;align-items:center;justify-content:center;background:var(--card);box-shadow:0 4px 18px rgba(0,0,0,.12)}
#back{width:44px}#next{width:56px;height:56px}
.steps button::before{content:"";width:11px;height:11px;border:solid currentColor;border-width:2.2px 2.2px 0 0;transform:translateX(-2px) rotate(45deg)}
#back::before{width:9px;height:9px;transform:translateX(2px) rotate(-135deg)}
.steps.ready #next{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.work footer{padding-top:56px;padding-bottom:44px}}
/* a wide window: the question, the column and the letters grow with it, and what is left over is
   shared between both sides. On the right there is always room for the arrows. */
@media (min-width:1241px){:root{--ask:clamp(350px,26vw,540px);--col:1078px;--gut:150px}
.read,.finish{max-width:var(--col);padding-right:var(--gut)}.read{width:100%;justify-self:center}
.finish,.work footer{margin-left:calc(var(--ask) + max(0px,(100% - var(--ask) - var(--col))/2))}
.text,.result,.prompt .lead{max-width:40em}.picture figcaption,.question .q{max-width:39em}}
@media (min-width:1480px){body{font-size:19px}.gq h2{font-size:22px}}
@media (min-width:1760px){:root{--col:1010px;--gut:64px}body{font-size:20px}.gq h2{font-size:24px}.ask{padding-left:36px;padding-right:44px}}
@media (min-width:901px) and (max-width:1240px){:root{--ask:310px}.shell.wide{--rail:76px}.wide .side{width:310px;box-shadow:24px 0 60px rgba(0,0,0,.14)}
.ask{padding:44px 28px 32px 20px}.gq h2{font-size:19px}.read{padding-top:44px}.read,.finish,.steps{padding-left:40px;padding-right:28px}footer{padding-left:84px}}
@media (max-height:640px) and (min-width:901px){.ask{padding-top:28px}.gq h2{font-size:18px}.mark{margin-top:18px}}

/* a small screen: one column; the bar at the foot keeps the question */
@media (max-width:900px){.shell,.shell.wide{display:block}
.side{position:fixed;inset:0 auto 0 0;z-index:7;width:min(340px,86vw);height:100%;background:var(--card);transform:translateX(-102%);visibility:hidden;
transition:transform .22s ease,visibility .22s}
.wide .side{transform:none;visibility:visible;box-shadow:0 0 60px rgba(0,0,0,.25)}
.wide .veil{display:block;position:fixed;inset:0;z-index:6;background:rgba(10,10,12,.45)}
.shell{overflow-x:clip}body{overflow-wrap:break-word}.top{padding:0 8px;gap:8px}.course{flex:1}.course b{flex:1}.langs > span{display:none}.course > span{display:none}.course b{font-size:15px}.count{font-size:14px}
.work{background:var(--card)}.part{display:block}
.strip{display:flex;padding:22px 20px 0;background:var(--bg)}
.strip a{position:relative;flex:1;font-size:14px;font-weight:600;line-height:1;color:var(--muted);text-decoration:none}.strip a:last-child{flex:none}
.strip a::before{content:attr(data-n);position:relative;z-index:1;display:flex;width:32px;height:32px;align-items:center;justify-content:center;border-radius:50%;
background:var(--bg);border:1.5px solid var(--edge)}
.strip a:not(:last-child)::after{content:"";position:absolute;left:32px;right:0;top:15px;height:2px;background:var(--line)}
.strip a.here::before{border-color:var(--accent);color:var(--accent);box-shadow:0 0 0 4px var(--accent-soft)}
.strip a.done::before{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}.strip a.done::after{background:var(--accent)!important}
.ask{position:static;max-height:none;padding:22px 20px 26px;background:var(--bg)}.gq h2{margin-top:6px;font-size:20px;line-height:1.45}.mark{display:none}
figcaption span{flex:none}footer{margin:0;padding:32px 20px 100px}.read,.finish,.steps{margin-left:0;max-width:none;padding-left:20px;padding-right:20px}.read{padding-top:32px}
.track{padding-left:0;gap:60px}.track::before{display:none}
.kind{display:flex;align-items:center;gap:10px}.sign{position:static;flex:none}
.turn{display:block;margin-top:56px}.part:not(.done) .turn .can{width:100%}
.feedback{margin:40px -20px 0;border-radius:0;padding:26px 20px 30px}
/* the bar at the foot: Back and Next always; between them the question, once it has scrolled away */
.steps{display:none}
.pin{position:fixed;inset:auto 0 0 0;z-index:4;display:flex;align-items:center;gap:6px;background:var(--card);border-top:1px solid var(--edge);
padding:8px 10px calc(8px + env(safe-area-inset-bottom))}
.pin button{flex:none;width:44px;height:44px;min-height:44px;padding:0;border-radius:50%;display:flex;align-items:center;justify-content:center;border-color:transparent}
.pin .go-next{margin-left:auto;border-color:var(--edge);background:var(--card)}
.part.done .pin .go-next{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.part.first .pin .go-back,.part.last .pin .go-next,.pin :is(p,.lift,.can){display:none}
.part.scrolled .pin{background:var(--accent-soft);border-top:2px solid var(--accent);box-shadow:0 -10px 30px rgba(0,0,0,.08)}
.part.scrolled .pin p{flex:1;margin:0;font:600 16px/1.4 var(--serif);cursor:pointer;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.part.scrolled.first .pin{padding-left:20px}
.part.scrolled .pin .lift{display:flex}
.lift::before{content:"";width:10px;height:10px;border:solid var(--ink);border-width:2px 0 0 2px;transform:translateY(3px) rotate(45deg);transition:transform .2s}
/* opened: the whole question, and the student's own tick */
.part.scrolled .pin.up{flex-wrap:wrap;padding-top:22px}
.part.scrolled .pin.up p{order:-1;flex:1 1 100%;display:block;max-height:55vh;overflow:auto;scrollbar-width:none;font:500 18px/1.5 var(--serif);padding:0 10px 8px}
.part.scrolled.first .pin.up p{padding-left:0}
.pin.up .lift{margin-left:auto}.pin.up .lift::before{transform:translateY(-3px) rotate(225deg)}
.part.scrolled .pin.up .can{display:flex;font-size:0;background:var(--card);color:var(--accent);border:2px solid var(--accent)}   /* its words stay for screen readers */
.pin .can::before{content:"";width:9px;height:16px;border:solid currentColor;border-width:0 2.5px 2.5px 0;transform:translateY(-2px) rotate(45deg)}
.part.scrolled .pin.up .can[aria-pressed=true]{background:transparent}
.pin.up .go-next{margin-left:0}
.go-next[aria-label]::before,.go-back::before{content:"";width:10px;height:10px;border:solid currentColor;border-width:2.2px 2.2px 0 0;transform:translateX(-2px) rotate(45deg)}
.go-back::before{transform:translateX(2px) rotate(-135deg)}}
@media (max-width:480px){.rate{padding:4px 0}.star{min-height:44px;min-width:26px;padding:0 3px}.comment{flex-wrap:wrap}.comment textarea{flex-basis:100%}.stars{margin-left:-5px}.rate .sent{text-align:left}.word{display:none}.tools{gap:0}.kind,.text{overflow-wrap:anywhere}.text code{white-space:normal}}
@media (max-width:340px){.part.scrolled .pin:not(.up) p{font-size:15px}.read,.steps,.finish,.ask,.strip{padding-left:16px;padding-right:16px}.feedback{margin-left:-16px;margin-right:-16px}}
"""

STYLE = _palette_css() + LAYOUT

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
const showTheme = () => themeButton.setAttribute("aria-pressed", String(dark()));
themeButton.addEventListener("click", () => {
  root.dataset.theme = dark() ? "light" : "dark"; store.set("companion-theme", root.dataset.theme); showTheme();
});
showTheme();

// the colour: the course's theme first, then the student's choice, remembered
const hue = document.getElementById("hue"), hues = document.getElementById("hues"), swatches = [...hues.children];
const showHues = on => { hues.hidden = !on; hue.setAttribute("aria-expanded", String(on)); };
const pressHue = () => swatches.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.hue === root.dataset.palette)));
hue.addEventListener("click", () => showHues(hues.hidden));
swatches.forEach(b => b.addEventListener("click", () => {
  root.dataset.palette = b.dataset.hue; store.set("companion-hue", b.dataset.hue); pressHue(); }));
document.addEventListener("click", e => { if (!e.target.closest(".hue")) showHues(false); });
addEventListener("keydown", e => { if (e.key === "Escape" && !hues.hidden) { showHues(false); hue.focus(); } });
pressHue();

// one guiding question at a time; the address names it, and the page remembers the last one
const parts = [...document.querySelectorAll(".part")];
const sessions = [...document.querySelectorAll(".session")];
const groups = [...document.querySelectorAll(".group")];
const back = document.getElementById("back"), next = document.getElementById("next");
const shell = document.getElementById("shell"), menu = document.getElementById("menu");
const small = matchMedia("(max-width: 1240px)");   // where the wide menu lies over the page
// wide or thin: remembered on a large screen; on a small one it slides over the page, and shuts after use
function widen(on, keep) {
  shell.classList.toggle("wide", on); menu.setAttribute("aria-expanded", String(on));
  if (keep && !small.matches) store.set("companion-side", on ? "wide" : "");
}
widen(!small.matches && store.get("companion-side") === "wide");
small.addEventListener("change", () => widen(!small.matches && store.get("companion-side") === "wide"));
menu.addEventListener("click", () => widen(!shell.classList.contains("wide"), true));
document.getElementById("veil").addEventListener("click", () => widen(false));
addEventListener("keydown", e => { if (e.key === "Escape" && small.matches && shell.classList.contains("wide")) { widen(false); menu.focus(); } });
// thin, it widens under the pointer, over the page, and goes back when the pointer leaves
const side = document.getElementById("side"); let wait;
const peek = (on, after) => { clearTimeout(wait); wait = setTimeout(() => shell.classList.toggle("peek", on), after); };
if (matchMedia("(hover: hover)").matches) {
  side.addEventListener("mouseenter", () => peek(true, 90));
  side.addEventListener("mouseleave", () => peek(false, 180));
}
const openGroup = (g, on) => { g.classList.toggle("open", on); g.querySelector(".sess").setAttribute("aria-expanded", String(on)); };
const unitKey = C.course + "-" + C.unit;
const ofSession = id => parts.filter(p => p.dataset.session === id);
const isDone = part => part.classList.contains("done");
let here = null;
// Next stands out once the question is marked: one strong button at a time
const ready = () => document.querySelector(".steps").classList.toggle("ready", !!here && isDone(here));
function show(part, how) {
  if (!part) return;
  if (here && here !== part) here.querySelectorAll("video").forEach(v => v.pause());
  const changed = !here || here.dataset.session !== part.dataset.session;   // its session opens; the others stay as left
  here = part;
  parts.forEach(p => { p.hidden = p !== part; });
  sessions.forEach(s => { s.hidden = s.id !== part.dataset.session; });
  groups.forEach(g => { const own = g.dataset.session === part.dataset.session;
    g.classList.toggle("current", own); if (own && changed) openGroup(g, true); });
  document.querySelectorAll(".side li").forEach(li => { const on = li.dataset.goal === part.dataset.goal;
    li.classList.toggle("here", on);
    if (on) li.firstChild.setAttribute("aria-current", "step"); else li.firstChild.removeAttribute("aria-current"); });
  document.querySelectorAll(".strip a").forEach(a => { const on = a.dataset.go === part.dataset.goal;
    a.classList.toggle("here", on);
    if (on) a.setAttribute("aria-current", "step"); else a.removeAttribute("aria-current"); });
  ready();
  part.querySelectorAll(".copybox:not(.all)").forEach(box => { const pre = box.querySelector("pre");
    box.classList.add("short"); box.classList.toggle("short", pre.scrollHeight < 420); });
  const at = parts.indexOf(part), after = parts[at + 1];
  back.disabled = at === 0; next.hidden = !after;
  if (after) next.textContent = after.dataset.session === part.dataset.session ? "Next question" : "Next session";
  next.title = next.textContent;
  store.set("companion-here-" + unitKey, part.dataset.goal);
  if (how !== "load") {
    if (small.matches) widen(false);
    history.replaceState(null, "", "#" + part.id);
    scrollTo({top: 0}); part.querySelector("h2").focus({preventScroll: true});
  }
}
parts.forEach((p, n) => { p.classList.toggle("first", n === 0); p.classList.toggle("last", n === parts.length - 1);
  const on = p.querySelector(".go-next"), after = parts[n + 1];
  if (after && after.dataset.session !== p.dataset.session) on.setAttribute("aria-label", "Next session");
  on.addEventListener("click", () => show(after));
  p.querySelector(".go-back").addEventListener("click", () => show(parts[n - 1])); });
back.addEventListener("click", () => show(parts[parts.indexOf(here) - 1]));
next.addEventListener("click", () => show(parts[parts.indexOf(here) + 1]));
document.querySelectorAll(".side li a").forEach(a => a.addEventListener("click", e => {
  e.preventDefault(); show(parts.find(p => p.dataset.goal === a.parentElement.dataset.goal)); }));
document.querySelectorAll(".strip a").forEach(a => a.addEventListener("click", e => {
  e.preventDefault(); show(parts.find(p => p.dataset.goal === a.dataset.go)); }));
groups.forEach(g => g.querySelector(".sess").addEventListener("click", () => openGroup(g, !g.classList.contains("open"))));

// progress: the student marks a guiding question they can answer, and the line and bar fill.
// Kept in this browser only — nothing is sent.
const doneKey = goal => "companion-done-" + unitKey + "-" + goal;
function progress() {
  groups.forEach(g => {
    const own = ofSession(g.dataset.session), done = own.filter(isDone).length, all = own.length > 0 && done === own.length;
    g.classList.toggle("complete", all);
    g.querySelector(".tally").textContent = done + "/" + own.length;
    const dot = g.querySelector(".dot"); dot.textContent = all ? "✓" : dot.dataset.n;
    g.querySelectorAll("li").forEach((li, n) => { const on = isDone(own[n]);
      li.classList.toggle("done", on); li.querySelector(".node").textContent = on ? "✓" : n + 1; });
    sessions.find(s => s.id === g.dataset.session).querySelector(".finish").hidden = !all;
  });
  document.querySelectorAll(".strip a").forEach(a => {
    const on = isDone(parts.find(p => p.dataset.goal === a.dataset.go));
    a.classList.toggle("done", on); a.setAttribute("aria-label", "Question " + a.dataset.n + (on ? ", marked" : "")); });
  const done = parts.filter(isDone).length;
  document.getElementById("count").firstChild.textContent = done + " of " + parts.length;
  document.getElementById("bar").style.width = parts.length ? 100 * done / parts.length + "%" : "0%";
}
parts.forEach(part => {
  const buttons = [...part.querySelectorAll(".can")], key = doneKey(part.dataset.goal);   // at the end, and pinned
  const mark = on => { part.classList.toggle("done", on);
    buttons.forEach(b => { b.setAttribute("aria-pressed", String(on)); b.title = on ? "Marked: I can answer it. Press to undo" : "";
      b.textContent = on ? "✓ I can answer it" : "I can answer this question"; }); };
  mark(store.get(key) === "1");
  buttons.forEach(b => b.addEventListener("click", () => { const on = !isDone(part); mark(on); store.set(key, on ? "1" : ""); progress(); ready(); }));
});
progress();
// on a small screen the pinned bar holds two lines of the question; its arrow, or the words, lift it
document.querySelectorAll(".pin").forEach(pin => {
  const lift = pin.querySelector(".lift");
  const toggle = () => { const up = pin.classList.toggle("up"); lift.setAttribute("aria-expanded", String(up));
    lift.setAttribute("aria-label", up ? "Show less" : "Show the whole question"); };
  lift.addEventListener("click", toggle);
  pin.querySelector("p").addEventListener("click", () => { if (getComputedStyle(pin).position === "fixed") toggle(); });
});
// the question's title gone past the top: its copy is pinned at the side (at the foot, on a small screen)
if ("IntersectionObserver" in window) {
  const watch = new IntersectionObserver(seen => seen.forEach(e => {
    const part = e.target.closest(".part");
    part.classList.toggle("scrolled", !part.hidden && !e.isIntersecting && e.boundingClientRect.top < 100);
  }), {rootMargin: "-70px 0px 0px 0px"});
  parts.forEach(p => watch.observe(p.querySelector("h2")));
}
const hash = decodeURIComponent(location.hash.slice(1));
const bySession = sessions.find(s => "session-" + s.dataset.number === hash || s.id === hash);
show(parts.find(p => p.id === hash) || (bySession && ofSession(bySession.id)[0])
  || parts.find(p => p.dataset.goal === store.get("companion-here-" + unitKey)) || parts[0], "load");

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
  const result = q.querySelector(".result"), check = q.querySelector(".check");
  const inputs = [...q.querySelectorAll("input")];
  check.disabled = true;
  inputs.forEach(x => x.addEventListener("input", () => { check.disabled = false; result.textContent = "";
    q.querySelectorAll("label").forEach(l => l.classList.remove("right", "wrong")); }));
  q.querySelector(".check").addEventListener("click", () => {
    let right;
    if (q.dataset.kind === "mc") {
      const picked = q.querySelector("input:checked");
      if (!picked) { result.textContent = "Pick an answer first."; result.className = "result"; return; }
      right = picked.hasAttribute("data-correct");
      picked.closest("label").classList.add(right ? "right" : "wrong");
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

document.querySelectorAll(".more").forEach(b => b.addEventListener("click", () => {
  const all = b.parentElement.classList.toggle("all");
  b.setAttribute("aria-expanded", String(all)); b.textContent = all ? "Show less" : "Show the whole prompt"; }));

// prompts for the Companion Agent
document.querySelectorAll(".prompt .copy").forEach(b => b.addEventListener("click", async () => {
  const pre = b.parentElement.querySelector("pre"), note = b.parentElement.querySelector(".copied");
  try { await navigator.clipboard.writeText(pre.textContent); note.textContent = "Copied"; b.classList.add("ok"); }
  catch (e) { const r = document.createRange(); r.selectNodeContents(pre);
              const s = getSelection(); s.removeAllRanges(); s.addRange(r); note.textContent = "Selected — press Ctrl+C"; }
  setTimeout(() => { note.textContent = ""; b.classList.remove("ok"); }, 2500);
}));

// feedback: only when the course names a server (course.yaml companion.api_url) — a rating under
// each block, a comment at the end of each part
if (C.api_url) {
  let client = store.get("companion-client");
  if (!client) { client = Math.random().toString(36).slice(2) + Date.now().toString(36); store.set("companion-client", client); }
  const endpoint = C.api_url.replace(/\/+$/, "") + "/v1/feedback";
  const send = (part, kind, value, text, item) => fetch(endpoint, {method: "POST", headers: {"Content-Type": "text/plain"},
    body: JSON.stringify({v: 1, course: C.course, unit: C.unit, session: part.dataset.session, goal: part.dataset.goal,
                          item, kind, value, text, client, at: new Date().toISOString()})});
  const ok = r => r.ok || r.type === "opaque";
  document.querySelectorAll(".rate").forEach(box => {
    box.hidden = false;
    const part = box.closest(".part"); const note = box.querySelector(".sent");
    const stars = [...box.querySelectorAll(".star")];
    const pick = value => stars.forEach(b => b.setAttribute("aria-pressed", String(Number(b.dataset.value) <= Number(value))));
    const key = "companion-rating-" + box.dataset.item;
    const saved = store.get(key); if (saved) pick(saved);
    stars.forEach(b => b.addEventListener("click", () => {
      pick(b.dataset.value); store.set(key, b.dataset.value);
      send(part, "rating", Number(b.dataset.value), "", box.dataset.item)
        .then(r => { note.textContent = ok(r) ? "Thank you" : "Could not send it"; }, () => { note.textContent = "Could not send it"; });
    }));
  });
  document.querySelectorAll(".feedback").forEach(box => {
    box.hidden = false;
    const part = box.closest(".part"); const note = box.querySelector(":scope > .sent");
    box.querySelector(".send").addEventListener("click", () => {
      const area = box.querySelector("textarea"); const text = area.value.trim();
      if (!text) { note.textContent = "Write something first."; return; }
      send(part, "comment", null, text, "").then(r => {
        note.textContent = ok(r) ? "Sent — thank you." : "Could not send it; try again later."; if (ok(r)) area.value = "";
      }, () => { note.textContent = "Could not send it; try again later."; });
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
