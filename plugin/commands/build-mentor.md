---
description: Build the course's AI Mentor — the rules students' AI assistants follow (AGENTS.md, read by Claude Code, Codex, Cursor, Copilot, Antigravity and Gemini CLI) — with the teacher, and put it in the students' public GitHub repository, creating the repository when there is none
argument-hint: "[optional: the mentor's name or style, or what to change]"
---

Build the course's **AI Mentor** — the Companion Agent (D-057, D-058): one set of rules, `AGENTS.md`,
that any AI assistant follows when a student opens the students' repository in it. It helps a student
reach the answer; it does not hand it over. Once per course; run it again to change it.

**How this command behaves.** One step at a time, **one question per message**; wait for the answer,
and never take silence as one. Only `classkit write` touches the course, and none of its files is
replaced without the teacher's OK. What is pushed is public and stays in git's history: `classkit
students push` runs only on the teacher's yes to the list they were shown.

## Step 0 — What there is.

Read `course/course.yaml`, the syllabus (its units, its AI policy, its exams, who the students are) and,
if it is there, `course/mentor/AGENTS.md`. If it is there, this is a **revision**: ask what to change,
show `classkit write course/mentor/AGENTS.md --diff`, write with `--overwrite` on the OK, then step 3.

## Step 1 — Two questions.

1. **Its name.** Propose one from the course ("Big-O AI Mentor" for an algorithms course). **Wait.**
2. **Its style.** Plain and friendly is the default; the teacher may want a character. Whatever the
   style, a message must be clear to a student who misses the joke or reads the language slowly.
   Quote no film, song or book: write lines of its own. **Wait.**

Ask for anything the teacher gave an earlier assistant for the course (a Gem's instructions, say): take
its ideas, and check its facts — grades, dates, rules — against the syllabus. Say what disagrees.

## Step 2 — The rules.

Fill `${CLAUDE_PLUGIN_ROOT}/templates/mentor/AGENTS.md`: each `{{…}}` says what goes there. Take facts
from the syllabus and `course.yaml` only; what is not there, ask or leave out — never a grade, a date or
a rule from memory. Keep the parts without `{{…}}` as they are unless the teacher asks: they are how it
teaches. Leave no `{{` in it (it is refused at publishing). Keep it under 12,000 characters, or some
tools cut it.

Never put in it an answer, a quiz question, a misconception list, or anything from private materials:
every student can read it.

Show it to the teacher, with what you filled in and from where. **Wait**, then write it:
`classkit write course/mentor/AGENTS.md`, and log it (`classkit log`).

**Try it** before students do. Play three short exchanges and show them: a student who answers wrongly;
one who says "just tell me" twice; one who pastes a homework question. Say what it did badly, and fix it
with the teacher.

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
