---
description: Build a built unit's Home Session Companion — the student-facing page of its home study, where each Guiding Question is taught by a video, a short text or a prompt for the Companion Agent — with the teacher, step by step; set up its server (the plugin's own on Cloudflare, or the teacher's), export it as a web page, and publish it to the students' GitHub repository
argument-hint: "<unit number> [optional: what to change, or what to focus on]"
---

Build the **Home Session Companion** of unit **N** — `/class-kit:build-companion 3` — once its study
sessions and class hour are built (D-057). The companion is the page students follow at home,
session by session: under each **Guiding Question**, what teaches it — a **video** (with questions on
it), a **short text**, a **prompt** they copy to the **Companion Agent** — and, as a supplement only,
where in the book to read more. `classkit export-companion` makes it a web page that runs anywhere.

**How this command behaves.** In steps, as `/class-kit:build-unit` does: say what you are about to
do, do only that, show the result, and **wait for the teacher** before the next. The agents return
text; only `classkit write`, `classkit add-media` and `classkit export-companion` touch the course, and
none replaces a file without the teacher's OK (`--overwrite`). `classkit server deploy` and `classkit
publish-companion` act outside it — on the teacher's Cloudflare account and GitHub repository — and
run only on the teacher's yes, asked each time. Every approved step is logged.

**Load the `class-kit:designing-companion-pages` and `class-kit:estimating-study-time` skills**
before step 1's gate: the designer drafts to them, and you apply the teacher's corrections to the
same standard.

---

## Step 0 — Where the unit stands; the repository, the server and the agent.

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

**The students' repository, the server and the agent** — `course.yaml` `companion`, settled **once
per course** (when the block is not there, or the teacher asks to change it). In one message, say what
each is for, that each may wait, and ask:

1. **The students' repository** (`repo`, as owner/name) — the public GitHub repository the pages are
   published into, served by GitHub Pages (step 5); the Companion Agent, and the homeworks and study
   sessions the teacher chooses, are to go there too. Ask whether they have one — its owner/name — or
   want the plugin to create it at the first publication, with their GitHub sign-in. It must be
   public; the plugin needs push access to it, and admin to turn on Pages.
2. **The server** (`api_url`) — it receives the likes, ratings and comments. **Propose the plugin's
   own**: a Cloudflare Worker and database on the teacher's own free Cloudflare account — no card, no
   bill (on the free plan, too much traffic stops it until the next day; nothing is charged), and the
   comments readable only by them, in Cloudflare's dashboard. It needs a Cloudflare account they create
   themselves, Node.js 22 or newer on this computer, and their OK to deploy. Ask, too, whether only
   their pages' site may send — the repository's `https://<owner>.github.io`, the default — or any
   site; say the filter keeps other sites' pages out, not a determined sender, and that a page opened
   from a file then cannot send.
   **The teacher has another server:** ask its address and what it is — who runs it, where its data is
   kept, who can read it, its limits and cost. Run `classkit server check <address> --origin <site>`
   (it sends test likes, course `classkit-check`) and **analyse it against the contract**: `POST
   <api_url>/v1/feedback`, a JSON body sent as `text/plain`; answered 2xx with
   `Access-Control-Allow-Origin` set to `*` or the pages' site; wrong values refused; comments kept
   from the public; not paused when idle (a free Supabase project pauses after a week); its cost; and
   student data kept where the university allows. **A server that keeps files, not a database:** one
   new line (or file) per like, rating or comment — never a count read, changed and written back,
   which loses likes sent at the same moment; a machine with a lasting disk (Cloudflare Workers,
   Vercel and Deno Deploy have none); and the files outside any folder its web server serves, or the
   comments are public. `check` sees none of these: ask, or read its code. Say what fails or is missing and how it compares
   with Cloudflare's, **recommend** one, and do what the teacher decides.
   Empty: the page shows no likes, ratings or comments.
3. **`agent_repo_url`** — the Companion Agent's public repository. Empty: the prompts say "your
   Companion Agent" without a link.

**No Companion Agent yet** (`agent_repo_url` empty — now, or in a block written earlier): say so,
and that the page will then tell students to paste its prompts into any AI assistant (Claude,
ChatGPT, Gemini). Ask whether to keep prompts on those terms, or to leave them out until the agent
exists — and, when the block is already there with no agent, whether it exists now (then record its
address the same way). Pass the answer to the designer in step 1.

Show `classkit write course/course.yaml --diff` with the block — `repo` and `agent_repo_url` as
given, and for another server its `api_url` and `server: {provider: other}` — write it with
`--overwrite` on the teacher's OK, and log it (`--changed "companion: repo …, server …, agent none
yet"`).

**Wait for the teacher's answer.** Nothing else happens in this turn.

### Step 0a — the plugin's server, on the teacher's yes. (One check at a time; wait where it says.)

1. `node --version` — missing, or older than 22: ask them to install Node.js (the LTS from
   https://nodejs.org), then reopen Claude Code and run the command again. Stop here.
2. `npx --yes wrangler@4 whoami` — not signed in: if they have no Cloudflare account, they create one
   at https://dash.cloudflare.com/sign-up — never you. Then run `npx --yes wrangler@4 login` yourself:
   a browser opens and **they** click *Allow*. Wait for it to finish.
3. `classkit server deploy` — add `--any-origin` if they chose any site, and `--account-id` if it
   says the sign-in has several accounts (ask which). It keeps an existing database, creates the
   table if missing, deploys the Worker, checks it against the contract, and prints the block to
   record. A *FAIL* in its check: show it, and do not record the address.
4. Record what it printed under `companion` — `classkit write course/course.yaml --diff`, then
   `--overwrite` on the OK — and log it (`--changed "companion server: Cloudflare Worker <name> at
   <url>, pages from <site>"`).
5. Tell them where the comments are: Cloudflare's dashboard → Storage & databases → D1 → the
   database → *Console*, `SELECT * FROM feedback;`. Rows with course `classkit-check` are the check's.

Running `deploy` again later is safe: it updates the Worker and keeps the data. When the server is
recorded — or the teacher chose to do without one for now — go on to step 1.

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
YouTube video shows as a link — it plays in the page once the page is on the web — and, when the
server allows only the pages' site, a like is refused: both work once it is published (step 5). **Wait** for their
corrections; each round is a revision (below).

## Step 4 — Approval, when the teacher says so.

Never on your own. Say what is still open — pending videos, a session over budget, a critic's
finding not acted on — so they approve knowingly:

```bash
classkit approve companion 3 --why "<in a line: what was approved, and what is knowingly still open>"
```

It records `approved: {date, hash}` in `companion.md` and logs it.

- **Publishing** is step 5: say so, and ask whether to publish now.
- **Likes, ratings and comments** appear once `course.yaml` names a server (`companion.api_url`) and
  the page is exported again.

## Step 5 — Publishing, when the teacher says so. (Every time: ask first.)

Publishing is public, and git keeps every version. **Ask each time**, saying what goes — the page and
its video files, with their total size — where (`companion.repo`, and the page's address
`https://<owner>.github.io/<name>/companion/UNN/`), and that a published file stays in the
repository's history after it is removed. An unapproved companion is published only on the teacher's
explicit word (say it is unapproved).

1. **Export it again** if `course.yaml` changed since the last export (the server's address above
   all): `classkit export-companion N --overwrite`, on the teacher's OK.
2. `gh auth status` — not signed in: ask the teacher to run, in a terminal (or typed after `!` here),
   `gh auth login --hostname github.com --git-protocol https --web`; it shows a code and opens GitHub,
   where they enter it. Never type a code or a password for them.
3. `classkit publish-companion N` — add `--create` only when the teacher chose to have the plugin
   create the repository and agreed now. It refuses when `exports/` is not kept out of git (add
   `/exports/` to `.git/info/exclude`, as in step 3), when the repository is private or not theirs to
   push to, and when a file is over GitHub's 100 MB. It publishes from a clone in `exports/site/`,
   turns on GitHub Pages if it is off, and prints the page's address.
4. Record `repo` and `site_url` if it says to (diff, `--overwrite` on the OK), and log
   (`--changed "U03 companion published at <address>"`).
5. Tell the teacher to open the address in a minute or two — Pages takes that long — and send a like
   from it; it should appear in the database's console (step 0a). If the server allows only one site
   and the pages are on another, deploy again with `--origin <that site>`.

## Revision — as many rounds as the teacher wants.

Each round: re-read `companion.md` first — the teacher may have edited it by hand, and those edits
are theirs. Change what was asked, keep the rest and any `approved` block as it is, show
`classkit write <path> --diff`, write with `--overwrite` on the OK, validate, export again, and log
the round (`/class-kit:build-companion 3, revision approved`). A change to a Guiding Question itself
belongs to the sessions: offer `/class-kit:build-unit N session K`.
