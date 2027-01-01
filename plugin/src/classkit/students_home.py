"""The students' site's home page — `companion/index.html` of their repository (D-061, D-064, spec §8.12).

It is made with the companion's own colours, letters and header, so that a student who goes from it to a unit's page
stays in one place: the course's theme (`companion.theme`), and the colour and the light or dark the student chose,
which both pages keep under the same names.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .companion_export import DEFAULT_PALETTE, PALETTES, STYLE, esc, markdown

#: Says that the plugin wrote the page: another index.html is the teacher's.
MARK = '<meta name="generator" content="Class Kit">'

HOME_STYLE = """
.home{max-width:920px;margin:0 auto;padding:64px 32px 72px}
.home h1{margin:0;max-width:22ch;font:600 clamp(32px,5vw,46px)/1.15 var(--serif);text-wrap:balance}
.home p{max-width:40em}.about{margin-top:22px}.about p{margin:0 0 10px;color:var(--muted)}.about p:nth-child(n+3){color:var(--ink)}
.home h2{margin:56px 0 12px;font:600 22px/1.3 var(--sans)}
.links{display:flex;flex-wrap:wrap;gap:12px;margin:28px 0 0}
.button{display:inline-flex;align-items:center;min-height:44px;padding:0 20px;border-radius:8px;border:1px solid var(--edge);color:var(--ink);
font-weight:600;font-size:16px;text-decoration:none;background:var(--card)}.button:hover{border-color:var(--ink)}
.button.main{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}.button.main:hover{background:var(--deep);border-color:var(--deep)}
.units{list-style:none;margin:0;padding:0}
.units li{display:grid;grid-template-columns:44px minmax(0,1fr) auto;gap:8px 20px;align-items:start;padding:26px 0;border-top:1px solid var(--line)}
.units li:last-child{border-bottom:1px solid var(--line)}
.num{display:flex;align-items:center;justify-content:center;width:44px;height:44px;border-radius:8px;background:var(--accent-soft);color:var(--deep);font-weight:700;font-size:18px}
.units h3{margin:0;font:600 22px/1.35 var(--serif)}.units p{margin:4px 0 0;color:var(--muted);font-size:17px}
.files{display:flex;flex-wrap:wrap;gap:2px 22px;margin:10px 0 0;padding:0;list-style:none;font-size:16px}
.units .files li{display:block;padding:0;border:0}.files a{display:inline-block;padding:6px 0}
.home .plain :is(ol,ul){max-width:40em;padding-left:1.3em}.home .plain li{margin:0 0 6px}.later{margin:18px 0 0;color:var(--muted);font-size:16px}
.home ~ footer{max-width:920px;margin:0 auto;padding:0 32px 40px}
@media (max-width:700px){.home{padding:36px 20px 48px}.units li{grid-template-columns:44px minmax(0,1fr)}.units li > .button{grid-column:2;justify-self:start;margin-top:10px}
.home ~ footer{padding:0 20px 40px}}
"""

HOME_SCRIPT = r"""
const root = document.documentElement, themeButton = document.getElementById("theme");
const keep = (key, value) => { try { localStorage.setItem(key, value); } catch (e) {} };
const dark = () => root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
const showTheme = () => themeButton.setAttribute("aria-pressed", String(dark()));
themeButton.addEventListener("click", () => { root.dataset.theme = dark() ? "light" : "dark"; keep("companion-theme", root.dataset.theme); showTheme(); });
showTheme();
const hue = document.getElementById("hue"), hues = document.getElementById("hues"), swatches = [...hues.children];
const showHues = on => { hues.hidden = !on; hue.setAttribute("aria-expanded", String(on)); };
const pressHue = () => swatches.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.hue === root.dataset.palette)));
hue.addEventListener("click", () => showHues(hues.hidden));
swatches.forEach(b => b.addEventListener("click", () => { root.dataset.palette = b.dataset.hue; keep("companion-hue", b.dataset.hue); pressHue(); }));
document.addEventListener("click", e => { if (!e.target.closest(".hue")) showHues(false); });
addEventListener("keydown", e => { if (e.key === "Escape" && !hues.hidden) { showHues(false); hue.focus(); } });
pressHue();
"""


@dataclass
class UnitLinks:
    number: int
    title: str
    summary: str = ""
    companion: str = ""
    files: list[tuple[str, str]] = field(default_factory=list)      # label, address


def _sections(text: str) -> str:
    """The course's words after the units: each `## ` heading with what is under it."""
    out = []
    for block in re.split(r"(?m)^(?=## )", text.strip()):
        heading = re.match(r"## (.+)\n?", block)
        body = markdown(block[heading.end():] if heading else block)
        out.append((f"<h2>{esc(heading.group(1).strip())}</h2>" if heading else "") + f'<div class="plain">{body}</div>')
    return "\n".join(out)


def home_page(*, title: str, language: str, theme: str, intro: str, after: str, syllabus: str, repository: str,
              mentor: str, units: list[UnitLinks]) -> str:
    theme = theme if theme in PALETTES else DEFAULT_PALETTE
    hues = "".join(f'<button type="button" data-hue="{name}" aria-label="{name.capitalize()}" title="{name.capitalize()}">'
                   f'<span style="background:{light["accent"]};background:light-dark({light["accent"]},{dark["accent"]})"></span></button>'
                   for name, (light, dark) in PALETTES.items())
    links = [f'<a class="button" href="{esc(syllabus)}">Syllabus</a>' if syllabus else "",
             f'<a class="button" href="{esc(repository)}">{esc(mentor) if mentor else "Course repository"}</a>']
    rows = []
    for unit in units:
        files = "".join(f'<li><a href="{esc(address)}">{esc(label)}</a></li>' for label, address in unit.files)
        rows.append(f'<li><span class="num" aria-hidden="true">{unit.number}</span><div>'
                    f'<h3>Unit {unit.number}{f": {esc(unit.title)}" if unit.title else ""}</h3>'
                    + (f"<p>{esc(unit.summary)}</p>" if unit.summary else "")
                    + (f'<ul class="files">{files}</ul>' if files else "") + "</div>"
                    + (f'<a class="button main" href="{esc(unit.companion)}" aria-label="Study unit {unit.number} at home">Study at home</a>'
                       if unit.companion else "") + "</li>")
    listed = f'<ol class="units">{"".join(rows)}</ol>' if rows else ""
    return f"""<!DOCTYPE html>
<html lang="{esc(language)}" data-palette="{esc(theme)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{MARK}
<title>{esc(title)}</title>
<script>try{{var t=localStorage.getItem("companion-theme");if(t)document.documentElement.dataset.theme=t;var h=localStorage.getItem("companion-hue");if(h)document.documentElement.dataset.palette=h}}catch(e){{}}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,500;8..60,600&family=JetBrains+Mono:wght@400;600&display=swap">
<style>{STYLE}{HOME_STYLE}</style>
</head>
<body>
<header class="top">
  <p class="course"><b>{esc(title)}</b></p>
  <div class="tools"><div class="hue"><button type="button" id="hue" aria-label="Colour" title="Colour" aria-expanded="false" aria-controls="hues"><span></span></button>
  <div id="hues" role="group" aria-label="Colour" hidden>{hues}</div></div>
  <button type="button" id="theme" aria-label="Switch light or dark" title="Light or dark"><svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><circle cx="9" cy="9" r="7" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M9 2a7 7 0 0 1 0 14z" fill="currentColor"/></svg></button></div>
  <span class="bar" aria-hidden="true"></span>
</header>
<main class="home">
  <h1>{esc(title)}</h1>
  <div class="about">{markdown(intro)}</div>
  <div class="links">{"".join(links)}</div>
  <h2>Units</h2>
  {listed}
  <p class="later">More units will appear here during the semester.</p>
  {_sections(after) if after.strip() else ""}
</main>
<footer>{esc(title)}</footer>
<script>{HOME_SCRIPT}</script>
</body>
</html>
"""
