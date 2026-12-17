---
description: Build a built unit's Home Session Companion — the student-facing page of its home study, where each Guiding Question is taught by a video, a short text or a prompt for the Companion Agent — with the teacher, step by step, then export it as a web page
argument-hint: "<unit number> [optional: what to change, or what to focus on]"
---

Build the **Home Session Companion** of unit **N** — `/class-kit:build-companion 3` — once its study
sessions and class hour are built (D-057). The companion is the page students follow at home,
session by session: under each **Guiding Question**, what teaches it — a **video** (with questions on
it), a **short text**, a **prompt** they copy to the **Companion Agent** — and, as a supplement only,
where in the book to read more. `classkit export-companion` makes it a web page that runs anywhere.

**How this command behaves.** In steps, as `/class-kit:build-unit` does: say what you are about to
do, do only that, show the result, and **wait for the teacher** before the next. The agents return
text; only `classkit write`, `classkit add-media` and `classkit export-companion` touch the disk, and
none replaces a file without the teacher's OK (`--overwrite`). Every approved step is logged.

**Load the `class-kit:designing-companion-pages` and `class-kit:estimating-study-time` skills**
before step 1's gate: the designer drafts to them, and you apply the teacher's corrections to the
same standard.

---

## Step 0 — Where the unit stands, and the addresses.

```bash
classkit status
```

Show it, then read `course/course.yaml`, the methodology file `status` names, the unit's `unit.md`,
`sessions/`, `in-class.md`, its `companion.md` if there is one, and the recent entries of
`course/LOG.md`.

- **The unit is not built** (its sessions are placeholders, or `status` does not say *built*): the
  companion teaches its Guiding Questions, which may still change — say so and **ask whether to go
  on**. Do not refuse (D-043).
- **The unit has a companion already:** this run is a **revision** of what the teacher wants
  changed; rebuilding it only on their explicit word, and still through the diff.

**The addresses** — `course.yaml` `companion`, asked **once per course** — when the block is not
there. In one message, say what each is for and that each may be left empty for now:

1. **`site_url`** — where the pages will be published (a GitHub Pages address). Publishing comes in
   a later version of the plugin; until then it is only recorded.
2. **`agent_repo_url`** — the Companion Agent's public repository. Empty: the prompts say "your
   Companion Agent" without a link.
3. **`api_url`** — the server that receives likes, ratings and comments (and later the agent's logs).
   **Empty: the page shows none of them** — nothing is sent anywhere.

**No Companion Agent yet** (`agent_repo_url` empty — now, or in a block written earlier): say so,
and that the page will then tell students to paste its prompts into any AI assistant (Claude,
ChatGPT, Gemini). Ask whether to keep prompts on those terms, or to leave them out until the agent
exists — and, when the block is already there with no agent, whether it exists now (then record its
address the same way). Pass the answer to the designer in step 1.

Also ask who will create the repository and turn on GitHub Pages when publishing comes — the
plugin, with their GitHub sign-in (`gh`), or they themselves, giving the address — and say that
either way the plugin will need permission to push to it. Record the answer in the log.

Show `classkit write course/course.yaml --diff` with the block added, write it with `--overwrite` on
the teacher's OK, and log it (`--changed "companion: site …, agent …, api none yet"`).

**Wait for the teacher's answer.** Nothing else happens in this turn.

## Step 1 — What teaches each Guiding Question.

Run `classkit doctor` and note which private materials are **index-only on this machine**. Then run
the **class-kit:companion-designer** agent with task **`draft`** (or **`rework`** for a part, or a
change too large to make here), naming the unit. Tell it which materials are index-only here, and
what the teacher wants — **in their own words**.

Show the teacher, session by session:

1. under each Guiding Question (by its words, with its id) — **what teaches it**: each item, its
   minutes, and the book reference shown as *Read more*;
2. **the time** — per session, the companion's minutes against the budget;
3. **each video, and the four ways to get it** — the designer's proposal marked:
   - **you record it** — it waits on the page until you add the file;
   - **one found on YouTube** — found and checked for you;
   - **one you already have** — a file, or a link;
   - **made in NotebookLM** — Claude writes its source; you make the video there and bring it back;
4. the designer's **questions**, and what it **guessed**.

**Wait.** Collect the teacher's choices and corrections, and apply them yourself, with the skills.

## Step 2 — The videos.

For each video, as the teacher chose:

- **YouTube.** Run the **class-kit:topic-researcher** agent for those Guiding Questions, with what to
  look for (the designer's notes). Show what it **opened and verified** — title, channel, length,
  why it fits — and put in only what the teacher picks: `src` the link, `minutes` its length plus
  the questions, `source: youtube`. Nothing it did not open.
- **One the teacher has.** A link: put it in `src`. A file: copy it into the course —

  ```bash
  classkit add-media "C:/Users/…/lecture-1.mp4"
  ```

  It prints the `src` (`media/lecture-1.mp4`) and the file's real length: set `minutes` from it.
- **The teacher records it.** Leave it `pending: true`, `source: teacher`. When they have the file,
  `classkit add-media` it and set `src`, `minutes`, and drop `pending`.
- **NotebookLM.** Leave it `pending: true`, `source: notebooklm`, with its `brief`. After step 3's
  first export with `--notebooklm`, tell the teacher: open NotebookLM, add the PDF from
  `exports/companion/UNN/notebooklm/` as a source, make a *Video Overview*, download it, and give it
  back — then `classkit add-media` it as above.

**Keep the video files out of git.** They are large, and git is no place for them: they live in
`course/companion/media/`. Before the first `add-media`, check from the repository's root with
`git check-ignore -q course/companion/media/x`. If it is not ignored, add only the anchored pattern
`/course/companion/media/` to `.git/info/exclude` — local to this clone; never `.gitignore` — check
again, and tell the teacher in one line: a colleague's clone has the page's text, not its videos.
Not a git repository: skip this.

### Step 2a — ask before writing. (A turn boundary: end your turn here.)

A new `companion.md` is created; an existing one is shown with `classkit write <path> --diff`. Ask
for the go-ahead.

**Wait for the teacher's answer.** Nothing else happens in this turn.

### Step 2b — on the go-ahead: write, check, show.

```bash
classkit write course/units/03-heaps/companion.md <<'COMPANION'
---
unit: U03
parts:
…
COMPANION
```

Then run `classkit validate` and **fix what the companion caused** — a schema error, a Guiding
Question the unit does not have (`companion_goal_reference`), a part that only points to the book
(`companion_teaches`), a question the page cannot check (`companion_question_key`), a session over
its budget (`companion_time` — by cutting or shortening an item, or changing the estimate in the
session with the teacher; **never by shaving the minutes**), a locator that does not resolve
(`material_locator_resolves`), instructor material shown to students (`instructor_material_cited`).
`companion_goal_missing` names a question the page does not teach: the teacher decides. Report every
alert and error and count the warnings; never add `accepted:` or change `rules:`. Then log:

```bash
classkit log "/class-kit:build-companion 3, step 2 approved — companion written" \
  --changed "U03 companion: 14 parts — 6 videos (2 YouTube, 2 NotebookLM pending, 2 the teacher's), 5 texts, 3 prompts" \
  --why "<the teacher's main choices — which videos, what was cut for time>" \
  --file units/03-heaps/companion.md
```

## Step 3 — The page, checked.

```bash
classkit export-companion 3            # add --notebooklm for the NotebookLM sources
```

It writes `exports/companion/U03/` — `index.html` and the video files beside it — and reports the
time per session, the videos still pending, each video file's real length, and whether likes,
ratings and comments are shown. **Keep the exports out of git** as `/class-kit:export-quiz` does:
`git check-ignore -q exports/x`; if not ignored, add `/exports/` to `.git/info/exclude`. A file
already there is refused: export again with `--overwrite` only on the teacher's OK.

Then run the **class-kit:course-critic** agent on the **companion** of unit N, and show what it
finds — every finding, with what you would change. Apply what the teacher accepts (`--diff`, then
`--overwrite`; validate; export again).

Tell the teacher to **open `exports/companion/U03/index.html`** in their browser and go through it
as a student: the sessions, the light and dark switch, a question on a video. Opened from a file, a
YouTube video shows as a link — it plays in the page once the page is on the web. **Wait** for their
corrections; each round is a revision (below).

## Step 4 — Approval, when the teacher says so.

Never on your own. Say what is still open — pending videos, a session over budget, a critic's
finding not acted on — so they approve knowingly:

```bash
classkit approve companion 3 --why "<in a line: what was approved, and what is knowingly still open>"
```

It records `approved: {date, hash}` in `companion.md` and logs it.

- **Publishing.** The page is a folder — `exports/companion/U03/` — that runs on any web host. The
  plugin will publish it to GitHub Pages in a later version; until then the teacher may put it on any
  site, or share the folder.
- **Likes, ratings and comments** appear once `course.yaml` names a server (`companion.api_url`) and
  the page is exported again.

## Revision — as many rounds as the teacher wants.

Each round: re-read `companion.md` first — the teacher may have edited it by hand, and those edits
are theirs. Change what was asked, keep the rest and any `approved` block as it is, show
`classkit write <path> --diff`, write with `--overwrite` on the OK, validate, export again, and log
the round (`/class-kit:build-companion 3, revision approved`). A change to a Guiding Question itself
belongs to the sessions: offer `/class-kit:build-unit N session K`.
