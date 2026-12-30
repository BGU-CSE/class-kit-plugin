---
description: Bring the students' public GitHub repository up to date — find what is new or changed for students (the AI Mentor's rules, companion pages, study guides, homeworks), list it, get the teacher's approval, push it, and update the README's table of units and links
argument-hint: "[optional: what to publish, e.g. 'only unit 3']"
---

Publish what is new for students (D-058). **Look, list, ask, push** — in that order, every time.

Everything pushed is **public**, and git keeps every version: a file pushed by mistake can be read after
it is deleted. So nothing is pushed that the teacher has not seen in the list, and nothing goes that is
not for students.

## Step 1 — Look for what is new.

Three things reach the list by themselves: `course/mentor/AGENTS.md`, and every page under
`exports/companion/`. **Documents go through one door, `exports/students/`:**

- `exports/students/sessions/` — study guides, named by unit: `U02-study-guide.pdf`
- `exports/students/homework/HW01/` — a homework's student document, and files it needs

Look for student documents that are not there yet: elsewhere in `exports/`, and where the teacher saved
the homeworks' documents (ask, if you do not know). For each one that is newer than its copy, or has none:

1. **Open it and read it.** It must be the student's version: no model answer, no marked choice, no
   rubric, no solution, no teacher's note. For a homework, compare its text with
   `course/assessments/answers/`. A file you cannot read is not published: say so.
2. Say if it calls itself a draft, or if what it was made from is not approved (`classkit status`).
3. Tell the teacher what you would put in, and under which name. **Wait.** Then copy it.

Never copy in a teacher guide, an answers document, an entry quiz, an exam, or a file from
`materials/source/private/`. `classkit` refuses a name that says so, but it cannot read the file: you can.

A companion whose `companion.md` changed after its export is old: offer `classkit export-companion N`.

## Step 2 — List.

```bash
classkit students list
```

It pushes nothing. Show the teacher, in a short table, what is **new** and what **changed** (for a
changed text, say what changed), what would be **removed** (only inside a companion's own folder), what
was **refused**, and that the README and `materials.md` follow by themselves. A companion that is not
approved, or a guide marked as a draft: say it here.

Nothing new: say so, and stop.

## Step 3 — Approval.

Ask: push all of it, only some, or not now? **Wait.** Only the teacher's words count. For some of it, run
the list again with `--only <id> <id>` and use the new plan number.

## Step 4 — Push.

```bash
classkit students push --plan <the number of the approved list>
```

It refuses when anything changed since the list: list again, and ask again. Never go round it with `git`,
and do not open files in `exports/site/`: its `CLAUDE.md` is the mentor's, for students' sessions, not yours.
Not signed in to GitHub, or no repository: `/class-kit:build-mentor`, step 3.

It writes, by itself:
- **`README.md`** — how to start the mentor, a table of the units with the links to each study guide and
  companion, and the homeworks. Only the part between the two `class-kit` marks is written: the teacher's
  own words around it stay.
- **`materials.md`** — the same list, for the mentor.

## Step 5 — After.

Record in `course.yaml` what it asks for, on the OK. Log it (`classkit log`: what was published, where).
Give the teacher the two addresses, and say GitHub Pages takes a minute or two. Students who have a copy
get the news with `git pull`; one who downloaded a ZIP downloads it again.
