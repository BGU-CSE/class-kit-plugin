---
description: Build the course's AI Mentor — the rules students' AI assistants follow (read by Claude Code, Codex, Cursor, Copilot and Antigravity) — with the teacher, and put it in the students' public GitHub repository, creating the repository when there is none
argument-hint: "[optional: the mentor's name or style, or what to change]"
---

Build the course's **AI Mentor** (D-058, D-060): one set of rules that any AI assistant follows when a student
opens the students' repository in it. A learning companion for the whole course: correct first, and it helps a
student reach the answer rather than handing it over. Once per course; run it again to change it.

| What | Where |
|---|---|
| The template: what every course's mentor does, with places to fill | `${CLAUDE_PLUGIN_ROOT}/templates/mentor/mentor.md` |
| This course's mentor, which this command writes and the teacher owns | `course/mentor/mentor.md` |
| The same, for students | `AI-mentor/mentor.md` in their repository |
| Where a tool starts: `AI-mentor/AGENTS.md`, `AI-mentor/CLAUDE.md`; a tool finds them by itself only when that folder is opened, so the README gives students a line to paste first in each chat | made by `classkit` from `${CLAUDE_PLUGIN_ROOT}/templates/mentor/entry.md`; never written by hand |

The rules say **how** to teach. **What** to teach — objectives, scope, units, conventions — stays in the published
files, which the mentor reads: do not copy it into the rules.

**How this command behaves.** Say what the mentor will be by default, get one approval, then build it —
never an interview about name, style or rules. Only `classkit write` touches the course, and none of its
files is replaced without the teacher's OK. What is pushed is public and stays in git's history:
`classkit students push` runs only on the teacher's yes to the list they were shown.

## Step 0 — What there is.

Read `course/course.yaml`, the syllabus (its units, its AI policy, its exams, who the students are) and,
if it is there, `course/mentor/mentor.md`. (An earlier version's `course/mentor/AGENTS.md`: take the name and what
the teacher had changed in it, and build the new one.) If it is there, this is a **revision**: change what the
teacher asked — nothing asked: say what it has now, and ask — show `classkit write
course/mentor/mentor.md --diff`, write with `--overwrite` on the OK, then step 3.

## Step 1 — One or two lines, one approval, before anything is built.

Read `${CLAUDE_PLUGIN_ROOT}/templates/mentor/mentor.md` — the mentor's default rules — and what the
teacher gave, in the command or as an earlier assistant's instructions: that comes before the defaults.
Then say this and nothing more — the name chosen from the course — and write no file yet:

> **Big-O AI Mentor**, with the default settings: a friendly, patient tutor that checks its answers, gives hints
> before solutions, and never solves written homework.
>
> Approve, or change something?

No list of its rules, no advice, no points to check: a teacher who wants to know more asks, and is answered.
Only if something stops the build — a fact it needs is missing, or the teacher's own instructions contradict
the syllabus — add one line for it.

**Wait.** A change: say it back in a line, and build on the yes.

## Step 2 — Build it.

Copy the template and fill each `{{…}}`, which says what goes there. Everything outside them stays word
for word, but for what the teacher changed: what it says of being correct and of how to teach has been
thought through once, and is not written again for each course. The name is the teacher's to choose; propose one
from the course's subject.

- **Facts** come from the syllabus and `course.yaml` only. What is not there, leave out — never a grade,
  a date or a rule from memory.
- Leave no `{{` in it (it is refused at publishing), and keep it under 12,000 characters, or some tools
  cut it.
- Put in no answer, quiz question or misconception list, and nothing from private materials: every
  student can read it.

Try it, by yourself: a student who answers wrongly; one who says "just tell me" twice; one who pastes a
homework question; a prompt from the home study page (`Home session U02-S04-G2`), and one whose ID does not exist;
a question with no ID; one where the first answer that comes to mind is wrong. Fix what it does badly. Then write it — `classkit write course/mentor/mentor.md` —
log it (`classkit log`), and say in one line that it is built, and where.

A teacher who wants to see it first: `classkit students preview` writes the whole repository as students would get
it into `exports/students-preview/`, on this computer only. `AI-mentor/mentor.md` and `AI-mentor/AGENTS.md` there are what to
review, or to send to a colleague; opened as a project in an AI tool, that folder lets them try the mentor.

## Step 3 — The students' repository.

`companion.repo` in `course.yaml` names it. Empty: ask whether they have one — its owner/name — or want
the plugin to create it, with their GitHub sign-in: under which owner, and what name. It must be public.
**Wait**, and record it (`classkit write course/course.yaml --diff`, `--overwrite` on the OK).

`gh auth status` — not signed in: the teacher runs `gh auth login --hostname github.com --git-protocol
https --web` in a terminal and enters the code themselves. Never type a code or a password for them.

Then do `/class-kit:update-mentor`'s steps, from its step 1: list, approve, push. When the repository
does not exist, add `--create` to `push` — only if the teacher agreed to it now.

Afterwards, record what it prints for `course.yaml` (`agent_repo_url` among them): from then on the
companion pages link to the mentor, once they are exported again.

## Tell the teacher

- How students start: the README in the repository says it — paste one line with the repository's address, then
  **open that folder as a project** and keep every chat of the course there. Giving the address alone is
  enough once, not every time: the rules load by themselves only when the folder is open. A chat in a browser
  does not read a repository by itself: a student makes a project there with the files.
- `/class-kit:update-mentor` publishes what is new, whenever they like.
- It needs the syllabus: the mentor looks up the course's goals and rules in it. If it is not in
  `exports/students/`, say so.
- The mentor can be wrong, and a student can get round its rules. It is help, not a guard.
