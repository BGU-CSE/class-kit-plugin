---
description: Build the course's AI Mentor — the rules students' AI assistants follow (AGENTS.md, read by Claude Code, Codex, Cursor, Copilot, Antigravity and Gemini CLI) — with the teacher, and put it in the students' public GitHub repository, creating the repository when there is none
argument-hint: "[optional: the mentor's name or style, or what to change]"
---

Build the course's **AI Mentor** — the Companion Agent (D-057, D-058): one set of rules, `AGENTS.md`,
that any AI assistant follows when a student opens the students' repository in it. It helps a student
reach the answer; it does not hand it over. Once per course; run it again to change it.

**How this command behaves.** Say what the mentor will be by default, get one approval, then build it —
never an interview about name, style or rules. Only `classkit write` touches the course, and none of its
files is replaced without the teacher's OK. What is pushed is public and stays in git's history:
`classkit students push` runs only on the teacher's yes to the list they were shown.

## Step 0 — What there is.

Read `course/course.yaml`, the syllabus (its units, its AI policy, its exams, who the students are) and,
if it is there, `course/mentor/AGENTS.md`. If it is there, this is a **revision**: change what the
teacher asked — nothing asked: say what it has now, and ask — show `classkit write
course/mentor/AGENTS.md --diff`, write with `--overwrite` on the OK, then step 3.

## Step 1 — The defaults, described. One approval, before anything is built.

Read `${CLAUDE_PLUGIN_ROOT}/templates/mentor/AGENTS.md` — the mentor's default rules — and what the
teacher gave, in the command or as an earlier assistant's instructions: that comes before the defaults.
Then describe the mentor. Write no file yet. **At most eight short lines**, in plain words, like this — nothing
about how the rules were made, which defaults they come from, or what the style is modelled on:

> **Big-O AI Mentor**: a tutor students open in their own AI assistant.
> - **Style:** calm, relaxed, a little funny.
> - **Helps** with one question at a time: a hint, a stronger hint, then the explanation.
> - **Homework:** hints only, never a solution to hand in. **Code:** <what the syllabus allows>.
> - **Knows** your 12 units, the book, and what is published for students.
>
> Build it like this, or change something?

Choose the name from the course. Add a line only for something **the teacher must decide now** — a fact the
syllabus contradicts, a rule that is missing. Not advice, not second thoughts about a choice already made,
not work for later. A syllabus that says "course Gem" means this mentor: read it so, and do not raise it.

**Wait.** A change: say it back in a line, and build on the yes.

## Step 2 — Build it.

Copy the template and fill each `{{…}}`, which says what goes there. Everything outside them stays word
for word, but for what the teacher changed.

- **Facts** come from the syllabus and `course.yaml` only. What is not there, leave out — never a grade,
  a date or a rule from memory.
- Leave no `{{` in it (it is refused at publishing), and keep it under 12,000 characters, or some tools
  cut it.
- Put in no answer, quiz question or misconception list, and nothing from private materials: every
  student can read it.

Try it, by yourself: a student who answers wrongly; one who says "just tell me" twice; one who pastes a
homework question. Fix what it does badly. Then write it — `classkit write course/mentor/AGENTS.md` —
log it (`classkit log`), and say it is built, where it is, and anything that came out different from
the brief.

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

- How students start: the README in the repository says it. **Claude Code, Codex, Cursor, Copilot and
  Antigravity** read `AGENTS.md` from a copy of the repository; `CLAUDE.md` and `.gemini/settings.json`
  point the others to it. **A chat in a browser does not read a repository by itself**: for it, the
  teacher makes a Gem or a custom GPT once, with these rules pasted in and the PDFs uploaded.
- `/class-kit:update-mentor` publishes what is new, whenever they like.
- The mentor can be wrong, and a student can get round its rules. It is help, not a guard.
