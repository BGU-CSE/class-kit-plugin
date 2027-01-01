# Changelog — Class Kit

One entry per release: what changed for a teacher, and what they must do, if anything. The version is
`plugin/.claude-plugin/plugin.json`'s; a teacher sees an update offered at the start of a session.

## 0.5.0 — 2026-12-20

- **Guiding questions ask for understanding, not practice.** The designer and the reviewer now tell a guiding
  question ("Why does merge sort need to divide the problem?") from a practice question ("Run merge sort on seven
  elements"). To check a unit you already have: `/class-kit:review-unit N`.
- **A Home Session Companion for a unit** — `/class-kit:build-companion N`, once the unit is built: the
  page students follow at home, session by session, where each guiding question is taught — a video
  with a few questions on it, a short text, or a prompt they copy to the course's AI Mentor —
  and what goes further is a text or a prompt too. For each video you choose how to get it: you record it, one found
  on YouTube, one you have, or one you make in NotebookLM from a source Claude writes. The page is
  checked against each session's minutes, reviewed by a critic, and exported as a folder that runs in
  any browser, with a light and dark switch. Ratings and comments appear once you give the
  course a server's address. Video files stay in `course/companion/media/`, out of git. Games come
  later.
- **An AI Mentor for the course, and one place for students' materials.** `/class-kit:build-mentor` builds
  the rules a student's AI assistant follows — Claude Code, Codex, Cursor, Copilot, Antigravity: a
  learning companion that checks what it says, helps a student reach an answer instead of giving it, and looks
  up the course's goals and units in the published files. They go into your students' public GitHub repository,
  created if you have none. `/class-kit:update-mentor` finds what is new for students, lists it, and pushes it only
  once you approve.
- **The students' repository is arranged by unit,** with the companion pages in `companion/` and all that is the
  mentor's in `AI-mentor/`: `unit2/home-sessions/`, `unit2/slides/`,
  `unit2/homework/HW01/`, with an index for the course and one for each unit. Put a document in its place under
  `exports/students/`: nothing else in `exports/` is ever looked at. A file you put in the repository yourself is
  not touched, and a conflict is shown first. `classkit students preview` shows the whole of it on your computer.
- **A home page and a description of the course.** The repository's README and the site's home page open with what the
  course is — from `course/students/about.md`, which Claude fills from your syllabus — and the home page has the same
  colours as the companion.
- **Short prompts for the mentor.** What a student copies from the page is the question's ID, the question, and what
  they want to do; they may edit it.
- **A content reviewer for the companion** works out each claim again, sorts what it finds by severity, and says
  what to look at first and what it could not check. It does not replace your approval.
- **A page older than its source is named** before it is published.
- **The Google Gem is gone** (`/class-kit:build-gem`): the AI Mentor takes its place. A course that still says
  `kind: gem` reads as before; new units say `kind: mentor`.
- **The companion's server and publishing.** `/class-kit:build-companion` now proposes a server for
  the ratings and comments — the plugin's own, on your own free Cloudflare account, set up for
  you once you have created the account and signed in (it needs Node.js 22 or newer) — or checks the
  one you already have against what the page sends, and recommends. When you say so, it publishes
  the page to your students' public GitHub repository and turns on GitHub Pages (it needs `gh`, signed
  in). Each deployment and each publication is asked first. The plugin's server keeps one
  rating per browser for each block — clicking again changes it, never adds one — and
  every comment. To read what students sent, ask Claude for the feedback on a unit (`classkit feedback
  N`): ratings and comments, question by question, with your own Cloudflare sign-in. The page
  shows one guiding question at a time: beside it a thin rail of the sessions and their
  questions, which widens to show their titles and fills as the student marks each one they can answer; the question stays in view
  while its blocks scroll by; a rating for each block and a comment to the teacher come at the end. The marks stay in the student's browser. What goes further is
  a short text or a prompt for the AI assistant; a book reference appears only under a picture of what
  it treats, never alone; and the page shows no times. Eight colour themes, each light and dark: terracotta (the default), indigo, teal, violet,
  forest, burgundy, ocean and amber (`companion.theme` in
  `course.yaml`); a student may switch to another.

## 0.4.0 — 2026-12-10

- **Two commands are renamed.** `/class-kit:plan-syllabus` is now `/class-kit:build-syllabus`, and
  `/class-kit:plan-units` is now `/class-kit:plan-unit N`, which plans one unit per run. The old
  names no longer work.
- **A unit is built in full**, with `/class-kit:build-unit N`, step by step: its study sessions (each
  guiding question with where its answer is found and how long it takes to study, or deferred to
  class), its entry quiz, then its class hour, built on both. `/class-kit:review-unit N` reviews a
  built unit, or a unit's plan.
- **The entry quiz comes in versions**, one for each group that meets separately, so a question seen
  by the first group cannot be passed on to the next. The first time a quiz is built for a course,
  you confirm its settings — how many versions, two questions in each (of different difficulty), five
  minutes, four choices and an "I don't know" — and they are kept in `course.yaml`.
- **`/class-kit:export-quiz N`** makes, for each version, slides for the board — the form's QR code,
  then the questions — as PowerPoint, PDF or HTML, and a Google Form that is an answer sheet:
  "Question 1", "Question 2" with the choices' letters, marked by Google. The forms come from a
  script you run once with your own Google account, or you make them yourself and give their links.
  A PDF is printed by Edge or Chrome, so nothing needs installing.
- **Homework**: `/class-kit:plan-homework`, `/class-kit:build-homework` and
  `/class-kit:new-item-class`. A homework's items are written into the course's item bank, reviewed by
  an independent critic and attempted by a solver; its answers are kept out of git, on your computer.
- **Claude names an id beside its title** — `M0006 (Unit 4 slides)`, not `M0006` alone — and logs a
  syllabus review, as it logs a unit review.
- **`README.md` and `GETTING-STARTED.md` describe the plugin**: installing it from the Claude desktop
  app, starting a course with `/class-kit:new-course`, updating, and a colleague or TA on the same
  course.

**To do:** start a new session after updating; the first one takes a little longer, as the plugin
sets up its Python packages again (one is new). If your course was created before this version:

- When it gets its first homework, `classkit validate` asks you to add the line
  `assessments/answers/` to `course/.gitignore`; add it.
- A unit whose quiz was built before has no versions: `classkit validate` warns about it until you
  rebuild the quiz with `/class-kit:build-unit N quiz`, or keep it as it is.

## 0.3.0 — 2026-11-05

- **The plugin is now called Class Kit.** Its commands are `/class-kit:<name>` — for example
  `/class-kit:plan-units` — and it comes from the marketplace `class-kit`.
- **`/design-unit` is now `/build-unit`**, so the commands read plan, build, review. A unit approved
  at the end of it is recorded as *built* (it was *designed*); units already approved as *designed*
  keep working, and `classkit status` shows them as built.
- **Claude names the commands in full**, so the commands it suggests are the plugin's.
- **A new course's settings bring the plugin in:** `/class-kit:new-course` writes the marketplace and
  the plugin into the course's `.claude/settings.json`, so a TA who opens the course is offered the
  plugin. A course created before keeps its settings file as it is.
- **The plugin lives in `BGU-CSE/class-kit-plugin`** on GitHub.

**To do — install it again, once per computer**, because the plugin and its marketplace have new
names. In a terminal:

```
claude plugin marketplace remove agent-based-class
claude plugin marketplace add BGU-CSE/class-kit-plugin
claude plugin install class-kit@class-kit
```

Removing the old marketplace uninstalls the old plugin; your courses are not touched. Then start a
new session.

## 0.2.1 — 2026-11-02

- **The agents now work to their standards.** Each agent — the syllabus and unit planners, the
  study-session designer, the critic and the others — was told to load its skill (how to write a
  syllabus, plan a unit, write guiding questions, estimate study time) but could not: it had no way
  to. Now each one starts with its skills loaded. Drafts and reviews made before this update were
  not held to them.
- **You are asked when a new version is out.** Once a day, at the start of a session, the plugin
  checks the version published on GitHub; when it is newer, Claude asks whether to update, and
  updates only if you say yes.
- **A course remembers which version worked on it.** Every entry in `course/LOG.md` now ends with
  the plugin version that wrote it. If a computer with an older version opens a course that a newer
  one has worked on, Claude says so first and offers to update; `classkit doctor` reports it too.

**To do:** start a new session after updating. Then run `/review-syllabus` and `/review-unit` on
what you have planned so far: the critic now reviews with its standards, which it did not have
before.

## 0.2.0 — 2026-11-02

The framework now lives in the plugin itself (Phase 3), with these changes for a teacher:

- **A new course gets its Claude Code settings** — `.claude/settings.json` beside `course/`: the
  read-only `classkit` commands run without asking, and on Windows `classkit` always runs through
  Bash. An existing course gets the file by running `classkit scaffold course` again (ask Claude);
  it only adds what is missing.
- **Your own methodology.** Put it in `course/methodologies/<name>.yaml` and name it in
  `course.yaml`; it is read before the plugin's, and updates never touch it. `classkit status` shows
  which methodology file is in use; `classkit validate` warns if yours reuses the plugin's name.
- **A missing Python is named**, with how to install it, instead of "start a new session".
- **The agents find the plugin's own files** — the methodology, the schemas, the default study
  times. Before, they pointed to folders a course repository does not have.

**To do:** start a new session after updating.

## 0.1.0-spike – 0.1.4-spike — 2026-10

The plugin trial (Phase 1): `classkit` from the plugin, the course rules at session start, the
version notice, `/class-agent-kit:new-course`.
