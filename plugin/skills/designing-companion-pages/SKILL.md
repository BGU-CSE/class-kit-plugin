---
name: designing-companion-pages
description: How to design a unit's Home Session Companion — the student-facing page that teaches each Guiding Question of the home study with a video, a short text or a prompt for the Companion Agent, never by pointing at the book alone. Use under /class-kit:build-companion, when proposing, revising or reviewing a companion (companion.md).
---

# Designing a Home Session Companion

A unit's **Home Session Companion** is the page students follow at home (D-057). It walks them
through the unit's study sessions in order; under each **Guiding Question** it teaches, a **part**
with what teaches it. `classkit export-companion` turns `companion.md` into the page.

The page exists because "read pages 11–19" is not teaching: a student alone with a book and a
question is where flipping fails. So the one rule that defines a companion:

## Every part teaches; the book is only a supplement

A part has at least one **teaching item**:

- **video** — a video that explains it, with one to three **questions on it** the page checks;
- **text** — a short explanation written for this page, in your own words;
- **prompt** — a prompt the student copies to the **Companion Agent**, which then teaches it.

**What goes further** — beyond what the question needs — is optional, under the part's `more`,
shown as *Go further*: a **short text**, or a **prompt** for the AI assistant. **Never a bare book
reference** ("read pp. 29–30"): the student gets the teaching, not an errand. A prompt may name the
book's section so the assistant knows the topic ("as CLRS §2.2 presents it"), and may link slides or
figures that are in the students' public repository; never a private material's file (D-040, D-042).
`classkit validate` warns about a part that teaches nothing (`companion_teaches`) and about a bare
reference left in `see_also`, which the page does not show (`companion_book_reference`).

**A book reference comes with its picture.** There is no *Read more* section that only names pages.
A part may say where the book treats its question — `see_also`, with `ref` and `note` — when it also
shows a **`picture`** of it: `src` (a file added with `classkit add-media`, as `media/NAME`), `title`
(one line: what it shows) and `alt` (the same in words, for a student who cannot see it). The page
shows the picture, and the reference in one line under it. Where the picture comes from:

- **the ingested material**, when that material is **not private** — the page is public (D-040, D-042);
- **another source** the teacher may publish, or one **drawn for the page** — always so for a figure
  of a private or copyrighted book: draw the idea anew, never a copy or a tracing.

A picture shows what the part teaches, with the same numbers and notation, and never the answer to a
question the student is still to work out: use another example.

**No minutes on the page.** Every item still has its honest `minutes` — the teacher checks the
session's time with them — but the student never sees a time: not per block, not per session.

## Choosing what teaches a question

Read the question and the material at its `answer` locators, then pick by what the question asks:

| The question asks for… | Teach it with |
|---|---|
| a mechanism, a process, something that moves (a race of running times, a crossover, a sort) | a video |
| a definition, a distinction, a short argument | a short text |
| practice, or a student's own reasoning checked | a prompt for the Companion Agent |
| a derivation or a proof | a text that sets it up, and a prompt to work it through |

One good item is better than three. Every item costs the student minutes the session may not have.

## Videos: four ways to get one

For each part that wants a video, the teacher chooses:

1. **The teacher records it.** The item waits as `pending: true`, `source: teacher`, until the file is
   added (`classkit add-media`).
2. **One found on YouTube.** Found and **opened** by the topic researcher — never a link or a title
   from memory. Record its real title and length. `source: youtube`.
3. **One the teacher already has** — a file (`classkit add-media`), or a link. `source: teacher` or
   `other`.
4. **Made in NotebookLM.** You write a `brief` — the source text for that one Guiding Question — and
   the export turns it into a PDF the teacher gives NotebookLM (a *Video Overview*). The item waits as
   `pending: true`, `source: notebooklm`, until the teacher brings the video back.

A pending video is left out of the page and reported, so a page can be published before every video
exists.

**A brief for NotebookLM** covers exactly one Guiding Question: what to explain, in what order, one
worked example, the misconception to name. 300–800 words, in your own words from the material
(its locators in the part's `rests_on`). **Never text copied from a private material**: a brief leaves
the course for Google's servers.

## Questions on a video

One to three, each checked on the page at once:

- **multiple-choice** — exactly one `correct: true`; every wrong choice a misconception a student
  really holds (the assessment-writer's standard for distractors), never filler;
- **numeric** — an `answer` and, for an estimate, a `tolerance`;
- always an **`explanation`**, shown after the student answers: why the answer is right.

They are **practice**, not assessment, and small: they support the Guiding Question and never take its
place, nor most of its time (D-059). The keys are in the page for anyone to read, so **never an
entry-quiz item or a homework item, nor one of their stems reworded** — it would give the quiz away.

## Short texts

80–250 words: the idea, one worked example, the misconception to avoid. Written for the page, in
your own words; at most a short quoted phrase from a private material (D-042). The page renders a
little Markdown: paragraphs, lists, **bold**, *italic*, `code`, and links to `https://` addresses.

## Prompts for the Companion Agent

**A course with an AI Mentor: write only what the student wants to do now**, in one or two sentences: follow a
figure, check my explanation of a proof, practise reading the code. The page puts the rest before it, the
same way every time (D-060), so what a student copies is:

```
Home session U02-S04-G2

My question: <the Guiding Question>

Check my explanation of the recursion tree. Start from n = 8.
```

The first line is the protocol: the mentor finds that place in the unit's list and reads the files it needs.
So `companion.md` holds only the last part — never the session, the unit or the question again. Leave out
what the mentor already does or can look up: how to teach, the style of its language, the course's
background and notation, what a figure says, a list of mistakes to look for. If a prompt seems to need one of
these, it belongs in the mentor's rules or in the unit's published files, once. Keep what is special to this
question and written nowhere else.

**A course without one yet** (`course.yaml` `companion.agent_repo_url` empty): the page tells students to
paste the prompt into any AI assistant, which knows nothing of the course. If the teacher keeps prompts,
each stands on its own: also the course, the student's level, what they have just watched or read, and
that the assistant should lead them to the answer, not hand it over. Shorten them once the agent exists.

At most one prompt a part. It is copied as it is, so write it as the student would send it. The page tells
students that they may edit it.

## Time: the page must fit the session

Every item has `minutes`, honestly — the **estimating-study-time** skill is the standard:

- a video: its **length** plus about a minute per question on it (`classkit add-media` and
  `classkit export-companion` report a file's real length);
- a text: reading slowly, as technical text is read, plus the time to think about its example;
- a prompt: the conversation it starts, usually 5–10 minutes.

The companion's minutes for a question replace the question's `est_minutes` for a student following
the page; `classkit validate` checks each session against its budget (`companion_time`). A session
over budget is shortened — an item cut or made shorter, or the estimate changed in the session with
the teacher — **never by shaving a number**.

## Where the content comes from

`rests_on` lists the locators each part's content rests on — the critic checks the content against
them. A part's videos, texts and questions say what the material says; what you add from your own
knowledge, say so to the teacher.

## What a companion never holds

- an entry-quiz or homework item, or an answer to assessed work;
- text copied from a private material;
- instructor-only material (`audience: instructor`) — the export refuses it (D-040);
- a URL, video title or page number you did not see.
