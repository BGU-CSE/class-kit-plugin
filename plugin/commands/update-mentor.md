---
description: Bring the students' public GitHub repository up to date — find what is new or changed for students (the AI Mentor's rules, companion pages, the syllabus, each unit's home sessions, slides and homework), list it, get the teacher's approval, push it, and update the indexes
argument-hint: "[optional: what to publish, e.g. 'only unit 3']"
---

Publish what is new for students (D-058). **Look, list, ask, push** — in that order, every time.

Everything pushed is **public**, and git keeps every version: a file pushed by mistake can be read after
it is deleted. So nothing is pushed that the teacher has not seen in the list, and nothing goes that is
not for students.

## Step 1 — Look for what is new.

The repository is arranged **by unit** (D-060). The mentor (`course/mentor/mentor.md`) and every page under
`exports/companion/` reach the list by themselves. **Documents go through one door, `exports/students/`,** each in
the place it will have in the repository:

- `exports/students/syllabus.pdf`
- `exports/students/unit2/home-sessions/` — the home sessions' documents
- `exports/students/unit2/slides/`, `unit2/bring-to-class/`, `unit2/resources/` — what the teacher gives students
- `exports/students/unit2/homework/HW01/` — a homework's student document and the files it needs, in the unit it
  is given with

**What the course is, in the teacher's words: `course/students/about.md`** — the README and the site's home page both
open with it. Not there yet: copy `${CLAUDE_PLUGIN_ROOT}/templates/students/about.md` and fill each `{{…}}` from the
approved syllabus and `course.yaml`; what they do not say (the semester, the TA), ask, never guess; leave out what
does not apply. Keep the line `<!-- units -->`: the units go there. Show it, and on the teacher's OK write it with
`classkit write`. A change to the course's description is made there, not in the repository.

No empty folders, and no `README.md` or `companion/` there: the plugin writes those.

Look for student documents that are not there yet: elsewhere in `exports/`, and where the teacher saved
the homeworks' documents (ask, if you do not know). For each one that is newer than its copy, or has none:

1. **Open it and read it.** It must be the student's version: no model answer, no marked choice, no
   rubric, no solution, no teacher's note. For a homework, compare its text with
   `course/assessments/answers/`. For slides, the students' version; for a web page, read its source — a hidden
   note or answer is still in the file. A file you cannot read is not published: say so.
2. Say if it calls itself a draft, or if what it was made from is not approved (`classkit status`).
3. Tell the teacher what you would put in, and under which name. **Wait.** Then copy it.

Never copy in a teacher guide, an answers document, an entry quiz, an exam, or a file from
`materials/source/private/`. `classkit` refuses a name that says so, but it cannot read the file: you can.

**Is it current?** The list says when a companion's page is **old** — its source changed after the export — or not
approved: offer `classkit export-companion N`. For a document, compare its date with what it was made from. A
change of content is made in the source (`companion.md`, the session, the Markdown a PDF was made from), then the
document is made again: never in the PDF, the page or the script that makes it.

## Step 2 — List.

```bash
classkit students list
```

It pushes nothing. Show the teacher, in a short table, what is **new** and what **changed** (for a
changed text, say what changed), what would be **removed** (only inside a companion's own folder), what
was **refused**, and that the indexes follow by themselves. A companion that is not
approved, or a guide marked as a draft: say it here.

**A conflict** is a file in the repository that the plugin did not write, or that was edited there since: it is left as
it is. Show it, say whose it seems to be, and ask. Only on the teacher's word for that file, list again with
`--replace <id>`. **The layout before units** (`companion/`, `sessions/`, `homework/` at the top) is left too: the
teacher deletes it, or starts a new repository.

To see it all before anything is public: `classkit students preview`, a folder on this computer.

Nothing new: say so, and stop.

## Step 3 — Approval.

Ask: push all of it, only some, or not now? **Wait.** Only the teacher's words count. For some of it, run
the list again with `--only <id> <id>` and use the new plan number.

## Step 4 — Push.

```bash
classkit students push --plan <the number of the approved list>
```

It refuses when anything changed since the list: list again, and ask again. Never go round it with `git`,
and do not open files in `exports/site/`: the rules in its `AI-mentor/` are the mentor's, for students' sessions, not yours.
Not signed in to GitHub, or no repository: `/class-kit:build-mentor`, step 3.

It writes, by itself:
- **`companion/index.html`** — the site's home page, in the companion's colours: the course, its units, the links. One that was
  made by hand is left until the teacher says `--replace companion/index.html`.
- **`README.md`** — what the course is, the site's address, a table of the units with their links, and how to start the mentor. Only the part between the
  two `class-kit` marks is written: the teacher's own words around it stay, and what they already do — a list of the
  units, a guide to the mentor — is not done twice.
- **`unit2/README.md`** — the unit's files, and its guiding questions with their IDs, which the mentor looks up.
- **`AI-mentor/materials.md`** — everything that is published, for the mentor.
- **`AI-mentor/.class-kit.json`** — which files the plugin wrote, so that it changes no other.

## Step 5 — After.

Record in `course.yaml` what it asks for, on the OK. Log it (`classkit log`: what was published, where).
Give the teacher the two addresses, and say GitHub Pages takes a minute or two. Students who have a copy
get the news with `git pull`; one who downloaded a ZIP downloads it again.
