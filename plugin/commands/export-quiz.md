---
description: Export a unit's entry quiz once /class-kit:build-unit has written it — the Apps Script that creates one Google Form per version, then per version the slides (the form's QR code, then its items)
argument-hint: "<unit number> [script=true|false] [slides=pptx|pdf|html]"
---

Export the entry quiz of unit **N** — `/class-kit:export-quiz 3` — for the class meeting (D-056). A
quiz has one **version** per group that meets separately; each version gets its own Google Form, and
its own slides: slide 1 the form's QR code, then its items with their choices. A slide never shows
which choice is correct.

Two choices, each with a default in the quiz settings (`in_class.quiz.export` — the course's
`course.yaml` over the methodology's); the teacher's words in `$ARGUMENTS` win:

- **`script`** — `true`: write the Apps Script that creates the forms; the teacher runs it once with
  their own Google account. `false`: the teacher already has the forms, and gives their links.
- **`slides`** — `pptx`, `pdf` or `html`. A PDF is the PPTX converted by LibreOffice; without it,
  say so and offer `pptx` or `html`.

Only `classkit export-quiz` writes the files: it refuses to replace one that is there unless the
teacher agrees (`--overwrite`).

## Step 0 — The quiz, and what to export.

```bash
classkit status
classkit validate
```

Read `course/course.yaml` and the methodology for the quiz settings. Show the teacher, in one
message: the unit's quiz by version (item ids, each item's stem in a line), and the folder —
`exports/quizzes/` in the repository, beside `course/`, unless they want another.

Then **ask** — unless `$ARGUMENTS` already says — how to export, with the two choices spelled out
and the current value of each marked as the default:

- **The forms:** a script Claude writes, which they run once in Google to make one form per
  version (`script=true`) — **or no script**: they make the forms themselves, or already have
  them, and give their links (`script=false`).
- **The slides:** PowerPoint, PDF or a web page (`pptx`, `pdf`, `html`).

**Wait for the answer.** Nothing is written in this turn.

**A quiz that is not ready is fixed first, not exported.** A finding about the unit's quiz items —
no correct choice (`item_no_correct_choice`), two in a multiple-choice item
(`multiple_choice_one_correct`), the versions (`quiz_groups`, `quiz_item_shape`,
`quiz_group_balance`, `quiz_topic_overlap`) — say it, and offer `/class-kit:build-unit N quiz`. The
forms are marked by the item files' keys: a wrong key marks every student wrong. Exporting anyway is
the teacher's call.

## Step 1 — The forms.

**`script=true`:**

```bash
classkit export-quiz 3 --script
```

Tell the teacher:

1. **Which account.** The forms, and every response, belong to the account that runs the script —
   theirs, or better the course's or the university's.
2. **How to run it** — the steps are at the top of the file: script.google.com → New project → paste
   → Run `makeForms` → allow access. The log lists each version's link.
3. **The script holds the answer key.** Share the forms, never the script.

**`script=false`:** ask for each version's form link.

**Wait for the links — one per version.** Nothing else happens in this turn.

## Step 2 — The slides.

```bash
classkit export-quiz 3 --slides pptx --link 1=https://forms.gle/… --link 2=… --link 3=…
```

Show where the files are, one per version. Suggest the teacher scans each QR code once, to see it
opens that version's form. If a file is already there, `classkit export-quiz` refuses: show which,
and run it again with `--overwrite` only on the teacher's OK.

Then log — the links are students', not secret, and the log keeps them for a later export:

```bash
classkit log "/class-kit:export-quiz 3" \
  --changed "U03 entry quiz: forms script; 3 versions as pptx — v1 https://forms.gle/…, v2 …, v3 …" \
  --why "<for which meeting, and anything the teacher chose — another folder, no forms script>"
```

## Later

**The items change after the forms were made:** the forms still ask the old questions. Export the
script again and run it — it makes new forms, never changes the old ones — then the slides with
the new links. A change to an item is made in `/class-kit:build-unit N quiz`, never in the script
or the slides.
