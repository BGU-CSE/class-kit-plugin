# Framework specification

What the framework must contain, and the exact fields, rules, and identifiers an implementation must
produce. This is the source from which the framework is built.

**Why the project exists and what it is for is in [`VISION.md`](VISION.md).** This document assumes
that and specifies the *what*. It is written to be **self-contained**: an agent with no memory of the
design conversations should be able to implement or verify a phase from this file alone. Rationale is
stated in a sentence or two and tagged `D-nnn` — those tags are breadcrumbs into
`_devlog/01-decisions.md`, which holds the history. They are traceability, not required reading.

---

## 1. Scope of this specification

### 1.1 Phases

The framework is specified and built in **vertical slices**: a phase is specified, implemented,
tested on a real course, and corrected before the next phase is specified (D-022).

| Phase | Covers | Status |
|---|---|---|
| **Core** | Course initiation, syllabus, course outcomes, units, at-home study sessions, the in-class hour **including the entry quiz** | **Specified below** |
| Assessment | Homework, programming assignments, exams, the grading scheme | **Homework: specified and built** — in its own document, `dev/homework/HOMEWORK-SPEC.md` (HW-D35); a programming assignment is a homework of Coding items. Exams and the grading scheme: deferred |
| Exports | PPTX, **the rendered syllabus** (one human-readable document — e.g. PDF — combining `syllabus.md`, the identity fields from `course.yaml`, and a unit overview derived from the units). Every exporter **refuses, in code, to bundle or publish instructor-only or private material** (§8.7, D-040) | Deferred |
| Metrics | Measures for improving a course or its activities | Deferred |
| Lifecycle | Semester arc, revision, re-offering | Deferred |
| Companion | The **Home Session Companion** (D-057): a unit's student-facing page that teaches each Guiding Question — videos with questions on them, short texts, prompts for the Companion Agent — with likes, ratings and comments sent to the course's server | **Stage 1 built; stage 3's server and publishing built** (§8.11); games, the Companion Agent's repository and its logs next |

**This document currently specifies Core only** — and homework, the first part of Assessment, is
specified in `dev/homework/HOMEWORK-SPEC.md`. Later phases are named here so their absence is
understood as deliberate, not as a gap. Do not implement beyond them.

The bar for Core: everything needed to **generate and run the learning part** of a flipped course.

### 1.2 The specification runs ahead of the code

The Core specification was completed before the code was changed to follow it. `schemas/`,
`src/classkit/`, and several files under `.claude/` still implement an **earlier model**.

> **The implementation ledger in [`ROADMAP.md`](ROADMAP.md) is authoritative for what actually
> exists.** Fields and rules marked **(target)** in §8 are specified here but not yet built. A
> mismatch between this document and the current code is expected, tracked, and not a defect.

### 1.3 Where documentation belongs

| Document | Audience | Answers |
|---|---|---|
| `README.md` | Anyone | What is this and how do I use it? |
| `GETTING-STARTED.md` | Teachers | How do I turn my course into a flipped one? |
| `dev/VISION.md` | Developers, agents | Why does this exist, what does it produce? |
| **`dev/FRAMEWORK-SPEC.md`** | **Developers, agents** | **What must the framework contain, exactly?** |
| `dev/ROADMAP.md` | Everyone | What is built, what is next, why? |
| `CLAUDE.md` | Agents editing the framework | What must I not break? |
| `dev/_devlog/` | Developers (temporary) | How did we get here? What is still open? |

---

## 2. Framework architecture

Framework-wide: these apply to every phase, not only Core.

### 2.1 The four layers

```
┌────────────────────────────────────────────────────────────┐
│  COMMANDS      .claude/commands/*.md                       │
│  what the teacher types. The procedure the chat follows    │
│  IN the teacher's conversation: gates, writing, logging,   │
│  and the revisions made with the teacher.                  │
└───────────────┬────────────────────────────────────────────┘
                │ invokes
┌───────────────▼────────────────────────────────────────────┐
│  AGENTS        .claude/agents/*.md                         │
│  workers sent off by a command: their own fresh context    │
│  and tools; cannot talk to the teacher; return one result. │
└───────────────┬───────────────────────────┬────────────────┘
                │ loads                     │ runs
┌───────────────▼──────────────┐  ┌─────────▼────────────────┐
│  SKILLS  .claude/skills/     │  │  TOOLING  src/classkit/  │
│  craft — what good looks     │  │  verification.           │
│  like — loaded by the chat   │  │  Deterministic, tested,  │
│  AND the agents: one bar.    │  │  free, agent-independent.│
└──────────────────────────────┘  └──────────┬───────────────┘
                                             │ enforces
                                  ┌──────────▼───────────────┐
                                  │  SCHEMAS  schemas/*.json │
                                  │  the content contract.   │
                                  └──────────────────────────┘
```

**What goes where (D-044).** A **command** is the procedure, and it runs in the teacher's own
conversation: it holds the gates (only the conversation can ask the teacher anything, D-031h), writes
through the write path, logs, and — with a skill loaded — **makes the revisions the teacher asks for
in conversation**, because it has what the teacher said. An **agent** is sent off for work that
needs a **fresh context** (reading a hundred files without flooding the chat; a first draft; a
structural rework) or **independence** (the critic judges what it did not write); it cannot ask the
teacher anything, so its questions go into what it returns, and the command asks them. A **skill**
is the **craft** — what a good outcome, guiding question or study-time estimate looks like — loaded
by the chat and by every agent that writes or judges that thing, so all of them work to one
standard. Agents return and commands write (the D-039 pattern), as each agent is rewritten.

Neither commands nor agents start only when called: Claude Code may start one by itself when a
request matches its `description`. So every description names the command it belongs to
("Use under /build-syllabus"), which keeps an old agent from answering a request that is now another
one's (the `curriculum-architect` collision, D-043).

### 2.2 Code verifies, agents judge

The division of labour is deliberate (D-018).

**Code does what must be exhaustive, arithmetic, deterministic and cheap.** A 13-unit course is
dozens of files with hundreds of guiding-question references that must all resolve, plus hundreds of
small sums, checked in a fraction of a second for no tokens. Rules are unit-tested, so a rule that
stops firing is caught; you cannot unit-test a prompt, and a silently broken rule manufactures false
confidence. And the agent that wrote a unit must not be the one certifying it — self-review is
systematically generous.

**Validation serves the teacher, it does not overrule them** (D-037). The teacher is the authority
and is responsible for what reaches students. Only *integrity* findings — references to things that
do not exist — are errors; everything pedagogical is advice, which a teacher may accept as a
deliberate exception (§8.4). What the framework enforces without exception is different in kind:
**never overwriting the teacher's work** (invariant 5) protects the teacher; it does not constrain
them.

**`validate` judges the course; `doctor` judges this machine** (D-040). What is committed is the
same on every clone, so `classkit validate` must give the teacher and a TA **the same answer** — it
reads only committed state (and what git tracks). What legitimately differs per machine — private
files present or not, a local full text present or stale, tools installed — is reported by
`classkit doctor`, which is read-only like `validate` and says, per line, what to run to fix it.

**Agents do what code cannot attempt:** is this guiding question a topic label in disguise? Would
this activity still work if nobody did the prework? Is eight minutes honest for eight pages of
proofs? This is why `course-critic` exists, and why it is explicitly told not to repeat the
validator.

### 2.3 Repository model

The framework ships as a **Claude Code plugin**, Class Kit (D-049; it retires the clone model
of D-009). There are two kinds of repository, and nothing is shared between them but the install:

```
the development repository                       a teacher's course repository
  .claude-plugin/marketplace.json                  .claude/settings.json   scaffolded (§8.10)
  plugin/          ── installed once per ──▶       CLAUDE.md, .claude/…    the teacher's own, optional
    .claude-plugin/plugin.json   computer          course/                 scaffolded, then the teacher's
    agents/ commands/ skills/ rules/ hooks/ bin/
    src/classkit/ schemas/ templates/ methodologies/ defaults/
  dev/  tests/  CLAUDE.md          never shipped
```

A teacher adds the marketplace and installs the plugin once per computer; a new version reaches them
as a release, offered when a session starts. A course repository holds no framework file, so an update
never conflicts with a teacher's work — the problem the clone model managed by convention (Q-007) is
gone by construction. The plugin is a subdirectory of the development repository, so the spec, the
ledger and the code still change in one commit (Q-031, resolved).

**The development repository contains no `course/` directory** (D-015); tests build throwaway courses.
Developer-only files live under `dev/` and are never shipped.

Governance (D-014, amended by D-049): the development repository is permission-controlled; a course
repository is sovereign but holds only the course. A teacher changes how the plugin behaves through
their course — never by editing the plugin, which every update replaces (§8.10).

### 2.4 Authoring format

Markdown with YAML front matter for anything containing prose a teacher edits; plain YAML for
configuration (D-017). **Front matter is the machine-readable contract; the body below it is for
humans.** Field-level definitions are in §8.

### 2.5 Extension points

**Adding a methodology.** `question-driven-25` is one implementation of a contract, not the only
option (D-011). Drop a YAML file in `methodologies/`, name it in `course.yaml`, done. A teacher's own
goes in the course, `course/methodologies/<name>.yaml`, which classkit reads first; the framework's
`methodologies/` is the plugin's and is replaced on every update (plugin migration, Phase 4). Its
numbers are read, never hardcoded. The contract is the study-session schema (§8.5). *This claim is untested —
see §9.*

**Adding a validation rule.** Add the check to `Validator`, give it a code, register its default
severity in `DEFAULT_SEVERITY` — **every** rule, errors included: the table is complete, reporting an
unregistered code raises, and it is how a mistyped rule name in `rules:` or `accepted:` is caught —
and add a test that breaks a scaffolded course and asserts the code fires **at that severity**. A
rule with no such test is worse than no rule. Only an integrity rule may default to `error` (§8.4).

**Adding an ingest format.** One extractor registered by file extension (§8.7) — the same anchors
every time, or locators rot.

**Adding an agent.** New file in `plugin/agents/`. If its craft overlaps an existing agent's, put
the craft in a skill and have both load it — otherwise the two drift and the teacher gets
contradictory advice. An agent loads a skill by **declaring it**, in full, in its `skills:`
frontmatter (`class-kit:planning-units`), which preloads it; an agent whose `tools:` has no
Skill tool cannot load one it is only told to (finding 19). `tests/test_plugin_agent_skills.py`
holds every skill an agent's text names to its frontmatter.

---

## 3. The Core phase

### 3.1 What Core covers

Core is the basic framework: enough to take a conventional lecture course and produce the *learning
part* of a flipped one, end to end.

**In Core:** course initiation and configuration; the syllabus (course goal, Course Outcomes,
workload, prerequisites); units and their objectives; the at-home study sessions (guiding questions,
their answers, their study time, the session's study-path pool); the in-class hour and its
activities; and the **entry quiz** — its assessment items and their answer keys.

**Not in Core** (named in §1.1, specified in later phases): homework and programming assignments,
exams, grading weights, PPTX export, metrics, and course lifecycle.

**Agents and commands active in Core.** Agents: `syllabus-designer` (the whole syllabus: goal,
Course Outcomes, the unit map, grading, the descriptor; D-029, D-043),
`curriculum-architect` (unit objectives and difficulties for the unit named, against the approved
syllabus; read-only, loads the `planning-units` skill — D-046),
`study-session-designer` (sessions, guiding questions, answers, `est_minutes`, the study-path pool),
`lesson-planner` (the in-class hour), `assessment-writer` (entry-quiz items only, in Core),
`topic-researcher` (finds real resources), `material-classifier` (classifies ingested materials,
reports coverage; read-only — it returns, the command records, §8.7), `course-critic` (review).

**Commands — one meaning per verb (D-043, D-050, D-051):**

| Verb | Means | Commands |
|---|---|---|
| *ingest* | read the teacher's materials | `/ingest` |
| *plan* | the first of two steps: **what** one unit or one homework holds, approved before it is built | `/plan-unit N` — one unit (D-046, D-051); a homework's plan, `/plan-homework` (HW-D35) |
| *build* | produce it: the syllabus, in one command; **how** students learn a unit — its sessions, entry quiz and class hour; a homework's items | `/build-syllabus` (D-043; `/plan-syllabus` until D-051); `/build-unit N [session K \| quiz \| class]` — a part names what to revise alone **(target, D-043)**. The verb was *design*, `/design-unit`, until D-050. `/build-homework N` (HW-D35) |
| *review* | an independent agent critiques what it did not write | `/review-syllabus` (D-043); `/review-unit N` |
| *export* | a file for use outside the course **(target, D-051)** | `/export-quiz N [script=true\|false] [slides=pptx\|pdf\|html]` — the entry quiz's forms script and slides, one per version (D-056); Exports: later the syllabus document and slides |

`/write-items` is **retired from Core** (D-043): it hands the entry quiz to `/build-unit N quiz` (step 5); homework is
`/plan-homework` and `/build-homework` (`/write-items N homework` hands off to the first, and
`/new-item-class` adds an item class — HOMEWORK-SPEC); exam items return with the Assessment phase. A study session has no command of its
own — it is always built in the context of its unit. Deferred: the homework and exam roles of `assessment-writer` (Assessment).

**Tooling commands used across Core:** `classkit ingest` (the deterministic half of `/ingest`,
§8.7), `classkit add-url` (add a link to the course's materials, §8.7), `classkit material` (record
a batch of classifications, or one material's kind, units or title; optionally merge two materials,
§8.7), `classkit log` (append
to the course log, §8.8), and `classkit doctor` (check this machine's copy of the course, §8.7).

### 3.2 The shape of a flipped course

Under Core's default methodology, `question-driven-25`, a course is **12–13 Units**. One unit is one
week's subject and carries **150 minutes** of student time, split in two:

```
UNIT — one week's subject, 150 min
│
├── AT HOME — 100 min (2 × 50-min academic hours)
│   │   GOAL: ACQUISITION. The student meets the material and arrives at class
│   │   able to answer that week's guiding questions.
│   │
│   └── 4 × STUDY SESSION (~25 min each)
│       │   One sitting, self-contained.
│       │
│       ├── 3–5 GUIDING QUESTIONS
│       │     A question the student must be able to answer after the session.
│       │     Each carries an `answer` (where the correct answer is found) and an
│       │     `est_minutes` (how long studying it should take). The session's
│       │     25 minutes is the sum of those times.
│       │
│       └── STUDY PATHS (one pool per session)
│             Alternative resources — a video, a chapter, the AI Mentor.
│             Optional and non-exhaustive; the student may use their own instead.
│
└── IN CLASS — 50 min, one meeting per unit (the Lesson Plan)
    │   GOAL: APPLICATION. Build on what was studied at home — surface and repair
    │   misconceptions, work examples, practise, synthesise.
    │   Explicitly NOT re-explaining the prework.
    │
    └── 3–6 ACTIVITIES, opening with the ENTRY QUIZ
          The entry quiz is what makes the hour depend on the prework: it shows
          who studied and which misconceptions the next activity must address.
          Activities are built on the week's guiding questions.
```

Above the units sits the **Syllabus** — the course goal, its Course Outcomes, workload and
prerequisites — and each unit's objectives roll up to those outcomes (§4).

**The shape is Core; the numbers are the methodology's.** 150 / 100 / 50, four sessions of 25
minutes, 3–5 questions per session, an hour of 3–6 activities — every one of these is read from
`methodologies/question-driven-25.yaml`, never hardcoded (invariant 2, §8.5). A different methodology
supplies different numbers and the rest of the framework keeps working.

### 3.3 Why flipping fails, and Core's bet

A conventional course is three lecture hours a week for thirteen weeks. Flipping it moves acquisition
to independent home study and spends the contact hour on application. Two things reliably go wrong
when people do this:

1. **The class hour quietly becomes a lecture again.** The teacher re-explains the prework "so
   everyone is on the same page", and students learn that skipping it costs nothing.
2. **The home-study budget turns out to be fiction.** "Two hours" is really four, students stop
   doing it, and the contact hour collapses because it assumed they had.

Both are *structural* failures, not motivational ones. Core's bet is that both can be made
**mechanically visible** at design time, rather than discovered in week three.

*Visible*, not *fatal*: since D-037 both checks are advisory warnings the teacher may accept, because
the teacher is the authority. That is a real weakening of the original bet ("fail loudly"), accepted
knowingly. The residual risk is that a warning is seen and ignored; `alert`, counted exceptions and
the course log reduce that risk but do not remove it (§9).

### 3.4 Core's central mechanism: the Guiding Question

**The Guiding Question is the atomic addressable unit.**

A study goal is phrased as a question a student should be able to answer — *"Why is appending to a
dynamic array O(1) amortized when some appends cost O(n)?"* rather than *"Amortized analysis"*. It
has a stable ID (`U01-S02-G1`), and **everything else references it**: in-class activities, assessment
items, and the AI Mentor.

That single choice (D-010, refining D-007) is what makes the two failure modes checkable:

- In-class activities are built on that unit's guiding questions, and the time an hour may spend on
  activities that reference none is capped → the hour cannot drift away from what the students
  studied (invariant 4, D-028).
- Each guiding question carries a teacher-approved study time (`est_minutes`) → the session's home
  budget is the *sum* of those times: arithmetic, not an assertion (D-020).

**It asks for understanding, not for practice (D-059).** "Why does merge sort need to divide the problem?" is a
guiding question; "run merge sort on seven elements" is a practice question, and belongs under a
guiding question on the companion, in the class hour, in a quiz or in homework. Home study time is
mostly for learning the material. The `writing-guiding-questions` skill holds the test, and the critic
applies it; no code can.

A guiding question carries, about itself: the `prompt` (the question), an `est_minutes` (the
teacher-approved approximate time to study it), and an `answer` — a set of *precise references to
where the correct answer lives* (a textbook subsection, a slide, a video timestamp), **never the
answer in prose** (that would put course content in the repo and invite fabrication). The answer is
the authoritative location of the correct answer: it grounds the assessment writer's correct-answer
key, the critic's check, and the AI Mentor's tutoring (D-019).

The one exception is a question deliberately left open: a goal may set `defer_to_class: true` and
carry no answer — a pre-class *thinking prompt* whose resolution is deferred to the in-class meeting
(D-023). The cost of that escape is structural: a deferred question must be picked up by ≥1 in-class
activity, so it consumes contact time rather than becoming a way to skip writing an answer. Most
study-session questions are answerable; deferral is the minority case.

**Study Paths are separate, and live on the Study Session, not the question** (D-020). They are an
*open, optional pool* of alternative resources for studying the session — a video, a chapter, the
AI Mentor — none mandatory, not exhaustive; a student may use their own (another AI, another video)
instead. They are teacher-facing for now, an inventory of what students can reach, and are **not**
time-summed: the 25-minute guarantee rides on the per-question `est_minutes`, not on the paths.

---

## 4. Core content model

```
Course = Syllabus + 12–13 Units                     course.yaml (config) · syllabus/syllabus.md
├── Syllabus — Bologna-style top layer              syllabus/syllabus.md
│     goal · Course Outcomes (CO1…) · workload/credits · assessment scheme (reserved) ·
│     prerequisites, level, teaching methods, reading. A complete Bologna
│     descriptor; unit contents are derived from the units below. (D-021, D-032)
└── each of 12–13 Units — one week's subject, 150 min   units/NN-slug/unit.md
    ├── Unit Objectives (2–4)                       U01-O1  → outcomes: [CO1…]
    │     each rolls up to ≥1 Course Outcome (D-021); teacher-facing, not the working layer.
    ├── HOME STUDY 100 min = 2 × 50
    │   └── 4 × Study Session (~25 min)             units/NN-slug/sessions/NN.md
    │       ├── 3–5 Guiding Questions               U01-S02-G1  ← the spine
    │       │     ├── est_minutes                   teacher-approved study time; the session
    │       │     │                                 budget is the sum of these (D-020)
    │       │     └── answer                        precise refs to where the answer is
    │       │           textbook|slide|video|article|web. Not prose. (D-019)
    │       │           — OR defer_to_class: true, no answer, resolved in class (D-023)
    │       └── Study Paths (per session)           an open, optional pool of alternative
    │             resources. Not enforced, not exhaustive, not time-summed. (D-020)
    └── IN-CLASS SESSION 50 min (= Lesson Plan)     units/NN-slug/in-class.md
        └── Activities                              U01-A1
              each references ≥1 Guiding Question of this unit.
              The entry quiz (activity of type `quiz`) uses Assessment Items.

Assessment Items                                    assessments/items/U01-I01.md
      each references ≥1 Guiding Question.
      CORE: entry-quiz items only. Homework/exam items are the Assessment phase.
```

**The Syllabus** (`syllabus/syllabus.md`) is the course-level top layer (D-021): a Bologna-style
document whose front matter carries the course goal, **Course Outcomes** (`CO1…`), workload/credits,
a reserved assessment block (grading details are the Assessment phase), and prerequisites, with a
prose body for the aim and narrative. It is authored and edited like any other file — scaffold writes
the skeleton once into the reserved `syllabus/` slot and never overwrites.

Course Outcomes are the **roof of the coverage chain**: every Unit Objective rolls up to ≥1 outcome,
and every outcome is covered by ≥1 objective, so *"do the units together deliver what the course
promised?"* becomes checkable at course scope. Identity fields (title, code, textbooks) stay in
`course.yaml` to avoid duplication, and the unit overview is derived from the `unit.md` files rather
than copied, so neither can drift. Producing a **rendered syllabus** — one human-readable document
(e.g. PDF) combining all three for students or an accreditation committee — is deferred to the
Exports phase (§1.1); the front matter is designed so that renderer has everything it needs. There is
no `course.md`.

**Vocabulary is fixed and synonym-free** (D-012). Two words are banned because each once meant two
things: **"topic"**, and bare **"question"** — say *Guiding Question* or *Assessment Item*. The full
glossary is in `CLAUDE.md`; the identifiers are in §8.1.

---

## 5. Core control flow

### 5.1 The design flow

Course-level setup runs once; then units are built one at a time.

```
/ingest            (§8.7) 1. pre-flight scan: count files by format, slides/pages, exact copies,
                      links, unsupported files, a rough time estimate — then WAIT for approval
                   2. classkit ingest converts each new or changed source into
                      materials/ingested/M<NNNN>-slug.md with addressable anchors, and
                      updates materials/manifest.yaml (incremental, resumable)
                   3. material-classifier (read-only) returns each material's kind,
                      likely units and audience; the command shows the classification,
                      applies the teacher's corrections, and records it
                      (`classkit material apply`). No duplicate questions (D-040)
                   4. report what the course actually covers and where it is thin —
                      stating its scope (which units the materials reach, and "no material
                      yet" for the rest, never "thin"); after the teacher has read it,
                      written to materials/coverage.md (D-040)
                   Every approved step appends to course/LOG.md (§8.8).
/build-syllabus    (D-043) syllabus-designer, BEST EFFORT, four gated steps:
                   1. EVIDENCE — what it found (an old syllabus, materials/coverage.md,
                      a book's table of contents, course.yaml) and the questions the
                      evidence cannot answer (credits, grading, policies) → WAIT
                   2. A FULL DRAFT of syllabus/syllabus.md through the write path: goal,
                      Course Outcomes (CO1…), the UNIT MAP (all units: number, title,
                      order, D-040), workload, prerequisites, reading, grading, and the
                      descriptor sections → WAIT. What the evidence does not support is
                      asked or left out, never invented.
                   3. REVISION IN CONVERSATION, as many rounds as the teacher wants —
                      made by the chat itself with the writing-a-syllabus skill (D-044);
                      change what was asked, leave the rest (§5.2 rule 3). syllabus-designer
                      is sent off again only for a structural REWORK
                   4. APPROVAL, when the teacher says so — recorded with its hash (§8.9);
                      /review-syllabus offered, optional
                   5. (optional, once the map is approved; D-046) UPDATE THE
                      MATERIALS' UNIT HINTS: the classifier guessed `units` before any map
                      existed (D-039); the command proposes corrections against the approved
                      map, the teacher confirms, `classkit material apply` records them.
                      Hints the teacher set by hand are kept unless the teacher agrees.
                   The milestone: an APPROVED syllabus, which unit work then builds on.
                   It may keep changing all semester; the overview shows "edited since".
/plan-unit 3       (D-046, D-051) plans the ONE unit named — the next one later, as material arrives.
                   0. shows `classkit status`; if the syllabus is not approved, says so and
                      asks whether to go on — it does not refuse (D-043). (D-048)
                      Checks that some material with `scope` among its `roles`
                      reaches it; if only `reference` material does (the book), it says "book
                      only for this unit — scope not confirmed" and offers to WAIT for the
                      teacher's material or to plan PROVISIONALLY, labelled so — the
                      teacher's material decides what and how deep, the book fills in
                   1. curriculum-architect (read-only; loads planning-units) READS the
                      approved syllabus, the unit's map entry and evidence, its materials,
                      earlier units, and returns for the unit: summary,
                      prerequisites, 2–4 objectives each naming the Course Outcome(s) it
                      serves (never an invented outcome id), and DIFFICULTIES — what
                      students find hard — asked of the teacher, optionally proposed by the
                      agent and marked `proposed` → WAIT
                   2. the command scaffolds the unit if needed; 2a asks before writing over
                      the placeholders (a turn boundary); 2b writes unit.md through the write
                      path → validate → shows → WAIT (D-047; the same split in /build-syllabus)
                   3. REVISION IN CONVERSATION by the chat with planning-units (D-044)
                   4. APPROVAL → `classkit approve unit N --stage planned` records it as PLANNED (§8.9)
                   (Before D-043 this was one flow with the syllabus, D-029; the syllabus
                   became its own milestone once D-040 put the unit map in it.)

                   PARTIAL MATERIAL IS THE NORMAL CASE (D-040). The course level is
                   always whole — you cannot write outcomes for a third of a course — but
                   it needs EVIDENCE: something ingested that spans the course (an old
                   syllabus, a book's table of contents, a deck series), read through
                   materials/coverage.md and the materials themselves, plus the teacher.
                   With no such evidence the command asks the teacher; it does not draft
                   a course from memory as though it were fact. The unit level is
                   incremental: objectives come from that unit's own material (its
                   slides, the book's chapters read in depth), so units without material
                   stay on the map, unplanned, until it arrives. Completeness rules stay
                   skipped until every unit exists (§8.4).

/build-unit 3 [session K | quiz | class]    one PLANNED unit, gated step by step (D-030);
                   a part named builds or revises that part alone
   ├─ 0. shows `classkit status`; reads course.yaml, the methodology, unit.md, the syllabus,
   │     the log; a unit not planned → says so and asks whether to go on (D-043); a built
   │     unit → a revision; `classkit doctor` → which private materials are index-only here
   ├─ 1. study-session-designer (read-only; loads writing-guiding-questions,
   │        estimating-study-time) RETURNS sessions/01..NN.md: guiding questions, est_minutes,
   │        answers or defer_to_class, the session's study-path pool → shown → WAIT
   │     1a asks before writing over the placeholders (a turn boundary); 1b writes through
   │        the write path → validate → shows → WAIT → log
   ├─ 2. the quiz settings (D-056): on the course's first quiz, the teacher confirms or changes
   │        them and they are written into course.yaml `in_class.quiz`
   │     assessment-writer (read-only; loads writing-guiding-questions) RETURNS the
   │        ENTRY-QUIZ items, assessments/items/U03-I*.md (usage: in-class-quiz), one version per
   │        group that meets separately (`quiz_group`), each key resting on its guiding
   │        question's `answer` → shown → WAIT → 2a asks (a turn boundary) →
   │        2b writes, validate → shows → WAIT → log
   ├─ 3. asks once how the meeting really runs when the syllabus does not say (Q-033, D-053)
   │     lesson-planner (read-only)  ← runs after BOTH 1 and 2: it needs the guiding questions to
   │        RETURNS in-class.md         build the hour around, and the real item ids to put in
   │        → shown → WAIT              the quiz activity's `items` (D-031a); it resolves the
   │        → 3a asks → 3b writes,      deferred questions and repairs the difficulties
   │        validate → WAIT → log
   ├─ 4. APPROVAL → `classkit approve unit N --stage built` records it as BUILT (§8.9) — the
   │        hash over unit.md, sessions, in-class.md and the entry-quiz items
   └─ revision rounds in conversation, by the chat (D-044); validate; report what was guessed

/export-quiz 3 [script=true|false] [slides=pptx|pdf|html]     (D-056) the built quiz, outside
                   the course: `classkit export-quiz 3 --script` writes an Apps Script the teacher
                   runs once with their Google account — one Google Form per version, an answer
                   sheet ("Question 1", "Question 2", the choices' letters) keyed from the item
                   files → WAIT for the forms' links → `--slides pptx --link 1=… …` writes per
                   version the form's QR code, then its items two to a slide (never the key); a
                   PDF is the HTML printed by Edge or Chrome, else the PPTX by LibreOffice →
                   exports/ kept out of git in .git/info/exclude → log

/review-unit 3     course-critic reviews what it did not write — a built unit (answers that do not
                   answer, study times only on paper, deferrals that dodge, an hour that re-lectures,
                   a quiz that cannot diagnose) or a planned unit's plan; the teacher picks the
                   findings to fix, which go back through /build-unit N <part>
```

Three orderings are load-bearing rather than stylistic:

- **`/build-syllabus` precedes `/plan-unit`, which precedes `/build-unit`.** Session goals map to
  unit objectives, which map to Course Outcomes; the roof must exist first. "Exist" means
  *approved*, not *perfect*: downstream works with what the teacher approved, even if it is not
  fully consistent — `validate` reports inconsistencies; nothing waits for them (D-043).
- **The lesson planner runs after the session designer *and* the assessment writer.** The hour is
  built from the week's guiding questions, so it cannot be planned before they exist; and its quiz
  activity lists real item ids in `items`, so those items must exist first. Planning the hour before
  the items forces the planner to invent ids for items nobody has written (D-031a).
- **Review is a separate command and a different agent.** `/review-unit 3` runs `course-critic`,
  which did not write the work it judges.

And one workflow rule: **design one unit at a time.** Agents infer the subject and level from what is
already in the repo, so a reviewed unit 1 improves unit 2, and an unreviewed bad one propagates.

### 5.2 How commands behave

The teacher is a participant in the command, not its audience at the end. Three rules bind **every**
command in every phase (D-030).

**1. Stepwise, with approval gates.** A command does not run start to finish and present a finished
result. For each step it: says what it is about to do → produces that step → shows the result →
**waits for approval or correction** before starting the next. `/build-unit 3` is therefore: study
sessions → *approve* → entry-quiz items → *approve* → the in-class hour → *approve* → validate and
report (the hour comes last because it lists the quiz's real item ids, §5.1, D-031a). A correction at a gate is applied before moving on, not deferred to the end.

Why: an agent that designs a whole unit before the teacher sees anything compounds a wrong
assumption across four sessions, an hour, and a quiz. Gates keep the blast radius one step wide.

**Every command starts by showing where the course stands** — the overview from `classkit status`
(§8.9): what is approved, what is approved but edited since, what is not started (D-043; built for
`/ingest`, `/build-syllabus`, `/review-syllabus`, `/plan-unit`, `/build-unit`, `/review-unit` and the
homework commands).

**Where the gate lives.** A gate is *conversational* — the command states what it produced and waits
for the teacher's reply. It must therefore sit in the **orchestrating command, between agent
invocations**: a subagent cannot ask the teacher anything, so a gate placed inside an agent silently
does nothing. The command runs one agent, shows the result, waits, then runs the next (D-031h).

**2. Never overwrite without permission — and this is enforced in code, not by prompt.** Before
writing anything, a command checks whether the target already has content; if it does, it **stops and
asks**, showing what exists and what it proposes to replace.

This rule is **mechanically enforced**: `classkit` provides the write path agents use, and that path
*structurally refuses* to overwrite existing content without explicit confirmation — the same
guarantee `write_new()` already gives `scaffold`, generalized to every agent and command (D-031b).
The mechanism and its outcomes are specified in §8.6. A prompt instruction is not sufficient here. "Do not overwrite" is a negative constraint, and agents
violate those on long autonomous runs; the failure it guards against — **silent loss of a teacher's
authored work — is the one failure the framework must never have**, and it is unrecoverable. This is
the one place where the framework does not trust an agent to follow an instruction.

**3. Revision, not regeneration.** When output already exists, the default mode is **update**: change
what the teacher asked to change, leave everything else intact, and report what changed. Regenerating
from scratch is an explicit choice, never the default. This is what makes partial edits possible —
revising one Course Outcome without rewriting the syllabus, or re-doing session 3 without touching
sessions 1, 2 and 4 — and it is how a course is maintained year to year.


**The teacher works in the chat (D-045).** The teacher never needs the terminal. Every `classkit`
action is something they may ask the chat for in their own words, and the chat runs it — `classkit`
is a plain command while the plugin is enabled (§8.10) — reads the output
and explains it. The chat **reports
faithfully**: every alert and error, the warnings counted, never a summary that drops findings; the
full output whenever asked. **Read-only commands** (`validate`, `status`, `doctor`,
`ingest --preflight`) are pre-allowed in the course repository's `.claude/settings.json`, which
scaffold writes (D-049), so they run without a prompt; **anything that writes** asks the teacher to
confirm. Teacher-facing docs show each action as something to ask, with the command only so the
teacher sees what ran. Installing the plugin is the one step usually done outside the chat.
---

## 6. Core data flow

| Artifact | Written by | Consumed by | Phase |
|---|---|---|---|
| `course.yaml` | teacher | every agent, all tooling | Core |
| `syllabus/syllabus.md` | syllabus-designer | validator, critic | Core (the rendered syllabus export is Exports) |
| `methodologies/*.yaml` | framework; a teacher's own in `course/methodologies/`, read first (`classkit status` names the file in use) | designer, planner, validator | Core |
| `defaults/time-constants.yaml` | framework, overridable per course | designer, critic (advisory) | Core |
| `materials/source/*` | teacher (and `classkit add-url` → `links.md`) | `/ingest` only | Core |
| `materials/manifest.yaml` | `classkit ingest` (+ `classkit material`, run by `/ingest` and the teacher — never by an agent) | every agent that cites material, validator | Core |
| `materials/ingested/*.md` | `classkit ingest`; the teacher may hand-edit | curriculum-architect, designer, assessment-writer, critic | Core |
| `materials/private-text/*.md` | `classkit ingest`, on a machine that has the private source; gitignored; the teacher may hand-edit | the same agents, when present here; `classkit doctor` | Core (D-040) |
| `.gitignore` (course) | `classkit scaffold course` (create-only); the teacher may extend | git; `classkit doctor` | Core (D-040) |
| `.gitattributes` (course) | `classkit scaffold course` (create-only): `* text=auto eol=lf`, so a Windows clone keeps the bytes ingest hashed; the teacher may extend | git | Core |
| `.claude/settings.json` (course repository) | `classkit scaffold course` (create-only), beside `course/`: the PowerShell tool off, so that `classkit` runs through Bash on Windows, and the read-only `classkit` commands allowed without a prompt (D-045); the teacher may extend | Claude Code, when a session starts in that folder | Core (plugin migration, Phase 4) |
| `LOG.md` | `classkit log`, called by every command at each approved step | every agent (recent entries), the teacher | Core |
| `unit.md` | curriculum-architect | designer, validator | Core |
| `sessions/NN.md` | study-session-designer | planner, assessment-writer, validator | Core |
| `in-class.md` | lesson-planner | critic, validator | Core |
| `assessments/items/*.md` | assessment-writer (entry quiz); homework-item-writer (homework) | validator, (later) exporters | Core (entry quiz); Assessment (homework — built; exams deferred) |
| `assessments/answers/*.md` | homework-item-writer | item-critic, item-solver, validator, the teacher's answers document | Assessment — homework: a homework item's answers, gitignored, this computer only (HW-D35) |
| `assessments/homework/HW*.md` | `/plan-homework` (the plan), `/build-homework` (the items it lists), `classkit approve homework` | the homework agents, validator, the documents | Assessment — homework (HOMEWORK-SPEC §3.1) |
| `assessments/item-classes.yaml`, `homework-defaults.yaml`, `homework-document.yaml` | `classkit scaffold homework` (create-only), then the teacher and the homework commands | the homework agents, validator | Assessment — homework, optional (HW-D13) |
| `exports/quizzes/**` (beside `course/`) | `classkit export-quiz` (D-056) | the teacher: a forms script to run once; per version, slides for the room | Core. The script holds the answer key; the slides never do |
| `exports/companion/UNN/` (beside `course/`) | `classkit export-companion` (D-057) | the teacher, in a browser; `classkit publish-companion` | Companion. Out of git, as all exports |
| `exports/site/` (beside `course/`) | `classkit publish-companion` (D-057): a clone of the students' repository | GitHub Pages, students | Companion. Out of the course's git; what is pushed from it is public |

Nothing downstream reads a methodology's *identity* — only the `goals[]` a session declares (§8.5).

---

## 7. Invariants

Enforced by tests, schemas, or review. `CLAUDE.md` states them for agents working on the framework;
they are repeated here with their reasons.

1. **No course content in the framework repo.** Tests build a throwaway course in `tmp_path`.
2. **Nothing hardcodes methodology numbers.** They are read from `methodologies/*.yaml` (§8.5).
3. **Downstream consumes `goals[]`, never the methodology.** The alternative makes D-011 a lie.
4. **The class hour is built on the home study.** Activities reference that unit's guiding questions.
   An activity referencing none is permitted but flagged, and the **total unmapped time in an hour is
   capped** (§8.4) — the cap is what stops the hour drifting back into a lecture. Legitimate
   exceptions exist (exam logistics, a current-events hook); an hour made of them does not. **An agent never raises the cap, or accepts an exception, on its own**; the teacher may (D-028, D-037).
5. **Nothing overwrites a teacher's work without permission — enforced in code.** Scaffolding is
   create-only (`write_new()` is its only path to disk), and every agent and command writes through a
   `classkit` path that structurally refuses to overwrite existing content without explicit
   confirmation (§5.2, D-030, D-031b). Not a prompt instruction: this failure is unrecoverable.
   **Scope (D-040):** the framework's own commands and agents. An edit the teacher asks for directly
   in conversation is the teacher's edit, made with a tool (Claude Code shows the diff and, per its
   permission mode, asks). The guarantee is the write path's, not a sandbox around everything an AI
   tool can do.
6. **Templates must validate.** A fresh scaffold produces zero errors, or the tests fail.
7. **Agents must not fabricate resources.** A made-up URL or page number validates cleanly and fails a
   student mid-session. Applies to `answer` locators and study paths alike.

---

## 8. Core specification reference (normative)

Everything below is what an implementation must produce for Core. Front-matter keys are YAML.
"Req" = required. Rows tagged **(target)** are not yet in `schemas/` — see the ledger (§1.2).

### 8.1 ID conventions

Mechanically checked. `NN` is two digits; `N` is one or more.

| ID | Meaning | Example |
|---|---|---|
| `CO<N>` | Course Outcome (in the syllabus) | `CO1` |
| `U<NN>` | Unit | `U01` |
| `U<NN>-O<N>` | Unit Objective | `U01-O1` |
| `U<NN>-S<NN>` | Study Session | `U01-S02` |
| `U<NN>-S<NN>-G<N>` | Guiding Question — the addressable spine | `U01-S02-G1` |
| `U<NN>-IC` | In-Class Session (one per unit) | `U01-IC` |
| `U<NN>-A<N>` | Activity | `U01-A1` |
| `U<NN>-I<NN>` | Assessment Item | `U01-I01` |
| `HW<NN>` | Homework (HOMEWORK-SPEC) | `HW01` |
| `M<NNNN>` | Material — one ingested source (a file or a link) (D-035) | `M0007` |
| `M<NNNN>#<anchor>` | A locator inside a material: `slide-N`, `page-N`, or a heading slug | `M0007#slide-18` |

`M` is used rather than `S` because `S` already means Study Session.

### 8.2 Artifact field specifications

Every artifact below that has front matter — syllabus, unit, study session, in-class session,
assessment item — also takes an optional `accepted: [{rule, reason}]` list: the teacher's deliberate
exceptions to validation rules for that file (§8.4). It is not repeated in each table.

#### File and directory naming

| Path | Rule |
|---|---|
| `units/NN-slug/` | `NN` = the unit number, zero-padded to two digits. `slug` = the unit title lowercased, every run of non-alphanumeric characters replaced by `-`, leading/trailing `-` stripped; empty result becomes `untitled`. E.g. unit 3 "Asymptotic Analysis" → `03-asymptotic-analysis`. The directory is located by its `NN-` prefix, so the slug may be renamed by hand without breaking anything (D-031f). |
| `units/NN-slug/sessions/NN.md` | `NN` = the session number within the unit, zero-padded to two digits |
| `units/NN-slug/in-class.md` | fixed name, one per unit |
| `units/NN-slug/companion.md` | fixed name, at most one per unit: its Home Session Companion (D-057, §8.11) |
| `companion/media/NAME` | a companion's video file, added by `classkit add-media`; kept out of git (D-057) |
| `syllabus/syllabus.md` | fixed name, one per course |
| `assessments/items/UNN-INN.md` | the item's id |
| `materials/source/**` | anything, any structure — the teacher's; never modified by agents (§8.7) |
| `materials/source/links.md` | fixed name; the course's list of links (§8.7) |
| `materials/ingested/MNNNN-slug.md` | the material's id plus a slug of its title; flat, one per material (for a private material: its index) |
| `materials/source/private/**` | the teacher's files that must not be committed; gitignored (§8.7) |
| `materials/private-text/MNNNN-slug.md` | a private material's full text; the same name as its index; gitignored (§8.7) |
| `.gitignore` | fixed name, at the course root; scaffolded (§8.7) |
| `.gitattributes` | fixed name, at the course root; scaffolded: every text file LF |
| `.claude/settings.json` | fixed name, beside `course/` (in the repository's top folder); scaffolded: the course repository's Claude Code settings |
| `materials/manifest.yaml` | fixed name, one per course |
| `LOG.md` | fixed name, one per course, at the course root (§8.8) |

#### `course.yaml` — course configuration (plain YAML, no body)

| Field | Type | Req | Notes |
|---|---|---|---|
| `code` | string | | institutional course code, e.g. `"202-1-2051"`. **Optional (D-048)**: identity, read by people and the syllabus, used by no tool; a teacher may scaffold before finding it. `scaffold course --code` is optional; `/build-syllabus` asks for it when no evidence states it; `classkit status` says when it is not set |
| `title` | string | ✓ | |
| `institution` | string | ✓ | |
| `instructors` | array\<string\> | | |
| `language` | string | ✓ | BCP-47; English only for now (D-001); default `en` |
| `methodology` | string | ✓ | filename stem under `course/methodologies/` (looked up first) or the framework's `methodologies/`; default `question-driven-25` |
| `units` | integer 1–20 | ✓ | number of units (weeks); typically 12–13 |
| `textbooks` | array\<obj\> | | each `{ key (✓), citation (✓), url }`; `key` is referenced by study paths and answers |
| `time_constants` | object | | per-course overrides of `defaults/time-constants.yaml` (any subset) |
| `in_class` | object | | **(D-031e)** per-course overrides of the methodology's in-class settings. Two keys: `max_unmapped_minutes` (integer ≥0) — the cap on in-class time spent on activities that reference no guiding question. Overrides the methodology default (10). Setting it to the full hour length disables the guardrail, which is the teacher's right (D-014). **`quiz`** (D-056) — the entry quiz's settings, key by key over the methodology's `in_class.quiz` (same keys); `/build-unit` writes the teacher's answer here, every key, the first time it builds a quiz |
| `agents` | object | | course-local agent-role → replacement name (Q-007) |
| `companion` | object | | **(D-057)** the Home Session Companion's addresses, each a URL or empty: `site_url` (where the pages are published), `agent_repo_url` (the Companion Agent's repository; the prompts link to it), `api_url` (the server likes, ratings and comments go to — empty: the page shows none of them); `repo` (the students' public GitHub repository, owner/name, that `publish-companion` publishes into); `theme` (the pages' colours: terracotta — the default — indigo, teal, violet, forest, burgundy, ocean or amber); `server` (`provider` cloudflare or other; for the plugin's: `name`, `database_id`, `account_id`, `allowed_origins` — what `classkit server deploy` printed). Settled once per course by `/build-companion` |
| `rules` | object | | (D-037) rule-code → `error \| alert \| warn \| off`. The teacher's course-wide override of any validation rule; wins over the methodology (§8.4). A bare `off` is read as the severity, although YAML 1.1 parses it as boolean false |

#### `syllabus/syllabus.md` — the top layer (D-021)

| Field | Type | Req | Notes |
|---|---|---|---|
| `goal` | string | ✓ | one-paragraph aim of the course |
| `outcomes` | array\<obj\> | ✓ (≥1) | each `{ id (`CO<N>`, ✓), statement (✓), bloom (enum, opt) }` — the coverage roof |
| `workload` | object | | `{ credits (✓), credit_system (✓; string — ECTS is one instantiation, never hardcoded), total_hours (number, opt) }`. Optional so a teacher can draft and validate a syllabus before credits are settled; `syllabus_workload_missing` warns while it is absent (D-031d) |
| `prerequisites` | array\<string\> | | course-level prerequisites (free text or course codes) |
| `assessment` | array\<obj\> | | the grading scheme, e.g. `{ type, weight }`. **The agent may draft it** (from an old syllabus, or by asking); nothing validates its content — approving or editing it is the teacher's responsibility **(D-043; it was "reserved, empty in Core")**. Its item shape is **deliberately left open** (`additionalProperties` *not* false): the Assessment phase will give grading real structure, and may then ask for what was written freely to be converted (G-11) |
| `reading` | object | | (D-032) `{ required: [string], recommended: [string] }`. Entries may be a `textbooks[].key` from `course.yaml` (preferred — no duplication) or free-text for anything not listed there |
| `approved` | object | | (D-043) `{ date (`YYYY-MM-DD`, ✓), hash (opt, `sha256:<hex>`) }` — the teacher's approval of this syllabus, the milestone unit work builds on (§8.9). Written by `classkit approve syllabus`, or by hand (then without `hash`). The key was `on` until D-044: YAML 1.1 reads a bare `on:` as the boolean `true` (the same trap as `off`); a record still written with `on:` is read as `date` |
| `unit_map` | array\<obj\> | | (D-040, D-043) the whole semester's plan, written before most units exist: each `{ number (✓), title (✓), summary (opt), evidence (opt, array of material locators — what the plan for this unit rests on) }`. **Authoritative for which units the course has and their order and titles.** A `units/NN-slug/` directory is created only when a unit is *planned* in detail (§5.1); `unit_map_mismatch` (D-046) warns when a unit's `unit.md` disagrees with its map entry |

`bloom` enum, everywhere it appears: `remember | understand | apply | analyze | evaluate | create`.

**Best effort, not a form to complete (D-043).** The syllabus carries **everything a course
descriptor needs** — Bologna's, or the teacher's own institution's — so a teacher never keeps
syllabus information somewhere else (D-032). But only `goal` and `outcomes` are required; the agent
fills what the evidence supports, asks about the rest, and leaves out what nobody knows yet. The
teacher keeps editing — in conversation or by hand — all semester.

**Front matter or body: front matter holds what tools or agents *use*; body sections hold what only
people *read* (D-043).** Used: `goal`, `outcomes`, `unit_map` (the coverage chain; `/plan-unit`),
`workload`, `prerequisites`, `reading`, `assessment`, `approved`. Read only by people — the
catalogue description, the aim in prose, **teaching methods**, **level**, **course type**, **when it
is offered**, office hours, attendance and academic-integrity policies, **an AI-use policy**, and
anything else the institution's form asks for — are **body sections**. (`level`, `course_type`,
`offered` and `teaching_methods` were front-matter fields under D-032; nothing used them, none was
built, and they moved to the body.) **The agent mirrors the institution's form**: it takes the body's
section structure from the teacher's old syllabus when one is ingested, else from the template's
default skeleton — which is how the framework stays general without one schema per university.
For a course that uses AI study paths (the AI Mentor), the agent **always proposes an AI-use policy**
section: the framework itself creates the need for one.

Two categories are deliberately *not* in the syllabus at all:

- **Identity and configuration** — title, code, institution, instructors, language, textbook list —
  live in `course.yaml`, the single source of truth. Repeating them here would create drift.
- **The units' detail** — objectives, sessions, the in-class hour — lives in the `unit.md` files and
  below them. The **unit map** (which units, in what order, their titles) is authored here instead
  (D-040): it is decided before most units exist, so it cannot be derived from them.

Both are pulled in when the syllabus is rendered for people to read (deferred — see §1.1). The rule:
**authored content is a field here; derived content is assembled at render time.**

Body: the descriptor sections above, in the institution's order. Identity fields (title, code,
textbooks) are **not** repeated here — they live in `course.yaml`. A future rendered syllabus (Exports) pulls them in, along with a unit
overview assembled from the unit map and, where they exist, the units.

#### `units/NN-slug/unit.md` — a unit

| Field | Type | Req | Notes |
|---|---|---|---|
| `id` | `U<NN>` | ✓ | |
| `number` | integer 1–20 | ✓ | |
| `title` | string | ✓ | the week's subject |
| `summary` | string | | |
| `prerequisites` | array\<`U<NN>`\> | | units that must precede this one |
| `difficulties` | array\<obj\> | | (D-046) what students find hard in this unit — misconceptions, sticking points — each `{ text (✓), origin (✓: `teacher` \| `proposed`) }`. **Optional**: in a newly flipped course the teacher may not know them yet; they can be added at any time (after teaching the unit once). The agent may *propose* classic ones for a well-known subject, recorded only if the teacher accepts them and marked `proposed`, so the entry-quiz and class-hour agents later know which are guesses. The class hour is built to repair these |
| `approved` | object | | (D-046) `{ date (✓), stage (✓: `planned` \| `built`; `designed`, its name until D-050, is read as `built`), hash (opt) }` — the unit's milestone (§8.9) |
| `objectives` | array\<obj\> | ✓ (≥1) | see below. **Kept as shape, deliberately** (D-038): a unit with no objectives has nothing for guiding questions to roll up to, so the coverage chain cannot even be expressed for it — unlike an absent `outcomes` list, which is merely unfinished |

Objective object:

| Field | Type | Req | Notes |
|---|---|---|---|
| `id` | `U<NN>-O<N>` | ✓ | |
| `statement` | string | ✓ | |
| `bloom` | enum | | optional Bloom level |
| `outcomes` | array\<`CO<N>`\> | | (D-021) Course Outcomes this objective rolls up to. **Not schema-required** (D-037): naming none is advisory (`objective_maps_to_outcome`, an alert, D-046); naming one the syllabus does not declare is an integrity error (`outcome_reference`) |

#### `units/NN-slug/sessions/NN.md` — a study session

This is **the methodology contract** (§8.5): downstream consumes `goals[]`, never the methodology.

Session front matter:

| Field | Type | Req | Notes |
|---|---|---|---|
| `id` | `U<NN>-S<NN>` | ✓ | |
| `unit` | `U<NN>` | ✓ | must match the containing unit |
| `number` | integer ≥1 | ✓ | position in the unit; `id` must equal `unit + S{number:02d}` |
| `title` | string | ✓ | |
| `duration_minutes` | integer ≥1 | ✓ | the session's time budget (≈ methodology `session_minutes`) |
| `goals` | array\<obj\> | ✓ | count within methodology `goals_per_session` (3–5 for question-driven-25) |
| `paths` | array\<obj\> | | **(session-level; D-020)** open optional resource pool; each `{ kind (enum), ref (string), note (opt), est_minutes (opt — a rough time to help a student choose) }`; `kind` from **the resource-kind vocabulary** (below, D-040) — **optional when `ref` is a material locator**, whose kind the manifest already records; required otherwise; **not** time-summed |

Goal object (the Guiding Question):

| Field | Type | Req | Notes |
|---|---|---|---|
| `id` | `U<NN>-S<NN>-G<N>` | ✓ | must be prefixed by its session id |
| `type` | enum | ✓ | `question \| task \| reading \| exercise`; question-driven-25 allows only `question` |
| `prompt` | string | ✓ | the guiding question, phrased so a student can answer and check it |
| `objectives` | array\<`U<NN>-O<N>`\> | ✓ (≥1) | unit objectives this goal rolls up to |
| `est_minutes` | number ≥0 | | **(D-020, D-038)** teacher-approved study time; the session budget sums these. **Not schema-required** — a missing estimate is pedagogy (the teacher has not estimated yet), not shape: the budget rule reports the session as *unverifiable* (warn) instead |
| `answer` | array\<obj\> | advisory: ≥1 **unless** `defer_to_class` — not schema-required (D-037) | **(D-019)** precise locators of the correct answer; each `{ kind (enum), ref (string), note (opt) }`; `kind` from **the resource-kind vocabulary** (below, D-040), optional when `ref` is a material locator; never the answer in prose. **Prefer a material locator** — `ref: "M0007#slide-18"` — which the validator can check (D-035); a textbook key with a locator (`"CLRS §2.3.1"`) remains allowed for sources that are cited but not ingested. **A book citation carries the book's own coordinates in `note`** — section, exercise or question number where there is one, and the printed page — because `page-N` is the physical page (§8.7, D-039): `ref: "M0003#page-63"`, `note: "CLRS §6.2, Exercise 6.2-3 (printed p. 45)"`. Applies to study paths too |
| `defer_to_class` | boolean | | **(D-023)** default `false`. If `true`: no `answer`; a pre-class thinking prompt that **must** be referenced by ≥1 in-class activity |
| `paths` | array\<obj\> | | **deprecated (D-020)** — the per-question study paths of a session written before step 4. Still read, so an older session stays valid; `goal_paths_moved` (warn) asks to move them to the session's `paths`. Never summed |

> **The resource-kind vocabulary (D-040).** One list for a material's `kind`, a study path's `kind`
> and an `answer` locator's `kind`: `slides | textbook | notes | exam | exercise | syllabus | reading |
> link | video | other`, plus `mentor` and `web` for paths and answers. Before D-040 there were three
> overlapping lists (`slide` vs `slides`; a teacher's own deck could only be `other`). Where `ref` is
> a material locator (`M0006#slide-2`), `kind` may be omitted — the manifest knows it, and a second
> copy could only repeat or contradict it. *Built in step 4. A deprecated per-question path keeps
> its older list, `gem | video | textbook | slides | notes | article | exercise | other`.*

> A goal's `answer` is a **list of locators** — where the answer can be found. It is not the answer
> itself. The assessment item's model answer is a separate field named `model_answer` (D-031g), so the
> two never collide.

#### `units/NN-slug/in-class.md` — the in-class session (Lesson Plan)

| Field | Type | Req | Notes |
|---|---|---|---|
| `id` | `U<NN>-IC` | ✓ | |
| `unit` | `U<NN>` | ✓ | |
| `title` | string | | |
| `duration_minutes` | integer ≥1 | ✓ | must equal methodology `in_class.minutes`; activities sum to it within tolerance |
| `activities` | array\<obj\> | ✓ (≥1) | count within methodology `in_class.activities` |

Activity object:

| Field | Type | Req | Notes |
|---|---|---|---|
| `id` | `U<NN>-A<N>` | ✓ | prefixed by its unit id |
| `type` | enum | ✓ | from methodology `allowed_activity_types`, e.g. `quiz \| discussion \| critical-thinking \| worked-example \| group-work \| synthesis` |
| `title` | string | | |
| `duration_minutes` | integer ≥1 | ✓ | |
| `guiding_questions` | array\<`U<NN>-S<NN>-G<N>`\> | | not required by the schema (D-028, D-037) — the guiding questions of *this unit* the activity builds on. Normally non-empty; an activity with none is flagged, and unmapped time is capped (§8.4) |
| `reason` | string | | **(D-028)** why this activity references no guiding question, e.g. `"exam logistics"`, `"current-events hook"`. Only meaningful when `guiding_questions` is absent or empty; the critic judges whether it is legitimate |
| `items` | array\<`U<NN>-I<NN>`\> | | assessment items used (typically the entry quiz). Every id **must resolve to an existing item of this unit** — checked by `activity_item_reference` (D-031a) |
| `grouping` | enum | | `individual \| pairs \| small-group \| plenary` |
| `materials` | array\<string\> | | |
| `notes` | string | | |

#### `assessments/items/UNN-INN.md` — assessment item (Core: entry-quiz items; homework adds optional fields — `item_class`, `tolerance`, `tolerance_pct`, `measurement_units`, `starter_code`, `expected_solution`, `tests`, `source_ref`, `evaluation_strategy` — HOMEWORK-SPEC §3.3)

| Field | Type | Req | Notes |
|---|---|---|---|
| `id` | `U<NN>-I<NN>` | ✓ | |
| `unit` | `U<NN>` | ✓ | |
| `format` | enum | ✓ | `multiple-choice \| multiple-select \| open \| numeric \| true-false \| code` |
| `guiding_questions` | array\<`U<NN>-S<NN>-G<N>`\> | ✓ (≥1) | what the item tests |
| `usage` | array\<enum\> | | `in-class-quiz \| homework \| exam \| self-check \| mentor-practice`; **Core writes `in-class-quiz`** |
| `quiz_group` | integer ≥1 | | **(D-056)** an entry-quiz item's version — one per group that meets separately, from 1 to the quiz settings' `groups` (`quiz_groups`). Not on a homework item |
| `difficulty` | enum | | `easy \| medium \| hard`. Within a quiz version the items differ; every version has the same mix (`quiz_group_balance`) |
| `bloom` | enum | | |
| `est_minutes` | number ≥0 | | time to *answer* the item (distinct from a goal's study time) |
| `stem` | string | ✓ | the question as presented to the student |
| `choices` | array\<obj\> | ✓ for `multiple-choice`/`multiple-select` | each `{ label (`^[A-Za-z]$`), text, correct (bool), rationale }`; every distractor's `rationale` names the misconception it detects |
| `model_answer` | string | | **(renamed from `answer`, D-031g — done with homework, HW-D08)** the model answer, for `open`/`numeric`/`code`. Renamed because a guiding question's `answer` is a *list of locators* and an item's was a *string* — one key, two meanings |
| `rubric` | array\<obj\> | | each `{ criterion, points, notes }`. **(D-038)** Presence is pedagogy, not shape: an `open` item without a rubric is readable, so it is the advisory rule `open_item_without_rubric`, not a schema `required` (built in step 5). A homework item keeps its rubric in its answers file (HW-D35). (`choices` stays required for choice formats — an item without choices cannot be read) |

#### `methodologies/*.yaml` — the methodology definition

| Field | Type | Req | Notes |
|---|---|---|---|
| `id` | string `^[a-z0-9][a-z0-9-]*$` | ✓ | |
| `name` | string | ✓ | |
| `summary` | string | | |
| `designer_agent` | string | | the agent implementing this methodology's session design |
| `unit` | object | ✓ | `{ total_minutes (✓), objectives: {min,max} (✓) }` |
| `home_study` | object | ✓ | `{ total_minutes, sessions_per_unit, session_minutes, goals_per_session: {min,max}, default_goal_type?, allowed_goal_types?, budget_tolerance_minutes? (default 0) }` (D-020) |
| `in_class` | object | ✓ | `{ scope (unit\|session), minutes, activities: {min,max}?, duration_tolerance_minutes? (default 5), require_opening_quiz? (default false), max_unmapped_minutes? (default 10), quiz?, allowed_activity_types }` (`max_unmapped_minutes`: D-028, default lowered by D-031e). `max_unmapped_minutes` and `quiz` are overridable per course in `course.yaml` |
| `in_class.quiz` | object | | **(D-056)** the entry quiz: `{ groups (versions — one per group that meets separately), items_per_group, minutes, format, choices (in the item file, without "I don't know"), dont_know_choice (bool: the export adds "I don't know"), export: { script (bool), slides (pptx\|pdf\|html) } }`, every key optional. Read by `/build-unit` (step 2), assessment-writer, lesson-planner, the quiz rules and `/export-quiz`. Without it, a methodology has no quiz settings and the quiz rules do not run |
| `study_paths` | object | | `{ min_paths_per_session? (default 0) }` — renamed from `min_paths_per_goal` (D-020); `allowed_kinds` and `min_paths_per_goal` are still accepted, and ignored, so an older methodology file stays valid |
| `rules` | object | | rule-code → `error \| alert \| warn \| off`; overrides the defaults in §8.4 for courses using this methodology. A course's own `course.yaml` `rules:` overrides it in turn |

`question-driven-25` values: `unit.total_minutes 150`, `objectives 2–4`; `home_study.total_minutes
100`, `sessions_per_unit 4`, `session_minutes 25`, `goals_per_session 3–5`, `allowed_goal_types
[question]`, `budget_tolerance_minutes 3`; `study_paths.min_paths_per_session 1`; `in_class.scope unit`, `minutes 50`, `activities 3–6`, `require_opening_quiz true`; `in_class.quiz`: `groups 3`, `items_per_group 2`, `minutes 5`, `format multiple-choice`, `choices 4`, `dont_know_choice true`, `export {script true, slides pptx}` (D-056).

### 8.3 Time and feasibility model

- **Session budget — the "25 minutes is real" guarantee.** For each session:
  `sum(goal.est_minutes) + session_overhead_minutes ≤ budget`, where `budget = duration_minutes`
  (falling back to methodology `session_minutes`), checked within
  `home_study.budget_tolerance_minutes`. `session_overhead_minutes` comes from the time constants.
  Deferred (`defer_to_class`) goals still contribute their `est_minutes` — thinking time counts.
  A goal with no `est_minutes` makes the session **unverifiable**, reported by the same rule (D-038).
- **`est_minutes` is teacher-approved, and its honesty is a human-judgment step.** Code checks the
  sum only. `study-session-designer` *proposes* an `est_minutes`, and `course-critic`
  *sanity-checks* it, both using `defaults/time-constants.yaml` as an **advisory yardstick** — never
  a validator input (D-025). Those constants are placeholders (Q-005); advisory means a bad constant
  misguides rather than fails a build.
- **Study paths are not time-summed** (D-020). A path may carry a rough time to help a student
  choose, but nothing depends on it.

### 8.4 Validation rules

**The teacher is the authority** (D-037). The validator exists to catch what *agents* get wrong and to
*inform* the teacher — never to overrule a teacher's deliberate choice. It reports; it does not
gatekeep. So every rule is one of two kinds:

- **Integrity** — the course is broken *as data*: something is referenced that does not exist, or a
  file cannot be read. Almost never intentional, and agents and tools cannot reason correctly over
  it. Severity **`error`**.
- **Advisory** — something is missing, or departs from the methodology's good practice. A teacher may
  have good reasons for any of these (a holiday week with no class hour, a deliberately long
  session). Severity **`warn`**, or **`alert`** for the checks that matter most.

The dividing line is mechanical: **a finding that names something that does not exist is integrity;
a finding that something is absent or unconventional is advisory.** So one concern can yield both —
an objective naming `CO9` when there is no `CO9` is an integrity error; an objective naming no outcome
at all is an advisory alert.

#### Severities

| Severity | Meaning | `classkit validate` |
|---|---|---|
| `error` | integrity — broken data | reported; exit code 1 |
| `alert` | **high-priority advisory** — look at this soon | reported **first**, marked `ALERT`; does not fail |
| `warn` | advisory | reported; does not fail |
| `off` | not checked | — |

`--strict` counts alerts and warnings as failures too, for a teacher who wants that.

#### Overrides — who has the last word

1. A **methodology's** `rules:` block sets defaults for courses that use it.
2. The course's **`course.yaml` `rules:`** block overrides the methodology — the teacher's last word,
   for any rule. (Switching an *integrity* rule off is allowed, but tools may then misbehave over the
   broken references it would have caught.)
3. **Per instance, a teacher accepts an exception** in the artifact's own front matter:

   ```yaml
   accepted:
     - rule: in_class_missing
       reason: "holiday week — no class meeting"
   ```

   That rule's findings for that file are then suppressed, so a known exception stops nagging — a
   warning that always fires trains the teacher to ignore every warning. `validate` still prints a
   one-line count of accepted exceptions, so they are never invisible — how many findings they
   suppressed, and how many entries no longer match anything. Each acceptance **an agent adds, at
   the teacher's request,** is recorded in the course log (§8.8); `validate` itself is read-only and
   never writes to the log, and a teacher editing by hand may log it or not (D-038).
   `accepted:` is a field on every artifact that has front matter (syllabus, unit, session,
   in-class session, item). **Only `rule` is required** — an entry with no rule cannot be read.
   **`reason` is optional**: a missing or blank reason is reported by the advisory rule
   `accepted_without_reason`, never as a schema error. Likewise `rule` is **not pattern-checked**:
   any mistyped code, whatever its case, is reported by `unknown_rule`. Both follow the same
   principle — a mistake in the teacher's *own exception* is advice, not a failure (D-038).
   **An entry may name one item (D-048):** `{rule, id: U01-O3, reason}` suppresses only
   the findings about that item (an objective, a guiding question, an activity, an item, a
   material); without `id` it covers the whole file, as before. Each finding carries the id of
   the item it is about as data (`Finding.item`): the first id its message names — every rule's
   message leads with its subject — or an explicit one where it does not (`unit_map_mismatch`); a
   test pins this per kind of finding. An `id` that no longer matches
   anything is counted with the stale entries, so a renamed objective is never silently covered.
   Why: accepting one objective's missing outcome on purpose must not also silence a *future*
   objective that forgets its outcome by mistake.
   Findings about a unit as a whole — `session_count`, `in_class_missing`, `objective_coverage` —
   are reported against its `unit.md`, so that is where they are accepted. Findings reported
   against `course.yaml` (which has no front matter) are adjusted course-wide with `rules:`.

**Agents fix what they caused, and never overrule the teacher.** An agent must fix or surface any
finding its own output produced, and may **never** add an `accepted:` entry, change `rules:`, or
raise a threshold on its own — only on the teacher's explicit instruction, which is then logged. And
an agent never "corrects" something the teacher decided: a teacher's exception or a teacher-made
inconsistency is reported and left alone unless the teacher asks.

**Schemas check shape, not pedagogy.** JSON Schema enforces what tools need to *read* a file — ids,
types, allowed keys. Whether a guiding question *has* an answer, or an objective *has* an outcome, is
advisory, so it is expressed as a rule below, not as a schema `required` — otherwise the schema layer
would turn advice back into errors.

#### The rules

Severity is the default; **(target)** means not built yet. Every rule is also a *consistency* or
*completeness* rule (see below).

| Code | Checks | Kind | Default |
|---|---|---|---|
| `schema` | front matter parses and has the shape tools need (ids, types, allowed keys) | integrity | error |
| `schema_unavailable` | `jsonschema` not installed → schema layer skipped | — | warn |
| `id_consistency` | every id matches its unit/number/session/prefix rules | integrity | error |
| `goal_maps_to_objective` | each objective a goal names is defined by its unit | integrity | error |
| `outcome_reference` | each outcome an objective names exists in the syllabus (D-037) | integrity | error |
| `activity_references_guiding_question` | a guiding question an activity names exists somewhere in the course | integrity | error |
| `activity_item_reference` | every id in an activity's `items` resolves to an existing item. An item of another unit is not a finding: it exists, and a quiz may check another unit's work (Q-029) | integrity | error (D-031a) |
| `item_reference` | an item's `unit` and `guiding_questions` exist | integrity | error |
| `material_locator_resolves` | every `M<NNNN>` / `M<NNNN>#anchor` locator names a real material and anchor (D-035; which fields are read: §8.7) | integrity | error |
| `outcome_coverage` | every Course Outcome is covered by ≥1 unit objective. Completeness rule | advisory | **alert** **(target, D-021/D-033/D-037 — parked, D-046: useful only once every unit exists; needs the completeness mechanism)** |
| `objective_coverage` | every unit objective is addressed by ≥1 guiding question. **Skipped for a unit whose recorded stage is *planned*** (D-047): it has no answer before the unit is built, and an alert that always fires in that state teaches the teacher to ignore alerts | advisory | **alert** |
| `objective_maps_to_outcome` | every unit objective names ≥1 Course Outcome | advisory | **alert** (D-021/D-037; built with the units increment, D-046). Consistency rule |
| `syllabus_missing` | the course has no `syllabus/syllabus.md` | advisory | **alert** **(target, D-033/D-037)** |
| `unit_count` | units on disk vs `course.yaml` `units` | advisory | warn |
| `unit_map_mismatch` | the syllabus `unit_map` and the units disagree: a unit directory whose number is not on the map or whose title differs from its entry, or a map whose length differs from `course.yaml` `units`. A map entry with no directory yet is *not started*, not a mismatch; a syllabus with no map yet has nothing to disagree with. Titles are compared ignoring case and spacing. Unit findings are reported against the unit's `unit.md`, the length against the syllabus. Consistency rule | advisory | warn (D-040, D-046) |
| `session_count` | sessions per unit == methodology `sessions_per_unit` | advisory | warn |
| `goal_count` | goals per session within `goals_per_session` | advisory | warn |
| `goal_type` | `goal.type ∈ allowed_goal_types` | advisory | warn |
| `answer_reference_present` | each goal has ≥1 `answer` unless `defer_to_class` | advisory | warn (D-019/D-023/D-037) |
| `deferred_question_resolved_in_class` | each `defer_to_class` goal is referenced by ≥1 activity of its unit's class hour | advisory | warn (D-023/D-037) |
| `session_budget_feasibility` | `sum(est_minutes) + overhead ≤ budget`, within tolerance; a goal with no `est_minutes` makes the session *unverifiable*, reported too (D-038) | advisory | warn (D-020/D-037) |
| `min_paths_per_session` | session has ≥ `study_paths.min_paths_per_session` paths | advisory | warn (D-020) |
| `goal_paths_moved` | a goal lists study paths of its own — a session written before step 4; they are one pool per session now (D-020). One finding per session, naming its questions; while they are there, they count as the session's paths for `min_paths_per_session` | advisory | warn |
| `in_class_missing` | unit has an `in-class.md` | advisory | warn |
| `in_class_duration_match` | declared == methodology `minutes`, activities sum to it within tolerance | advisory | warn |
| `activity_count` | activities within `in_class.activities` | advisory | warn |
| `activity_type` | `activity.type ∈ allowed_activity_types` | advisory | warn |
| `require_opening_quiz` | if set, the first activity is a `quiz` | advisory | warn |
| `activity_without_guiding_question` | an activity names ≥1 guiding question (split from `activity_references_guiding_question`, D-028/D-037) | advisory | warn |
| `activity_references_other_unit` | a guiding question an activity names belongs to *this* unit, not another (split, D-037; the case Q-029's homework-checking quiz needs) | advisory | warn |
| `in_class_unmapped_time_cap` | total time of activities referencing no guiding question ≤ the effective `max_unmapped_minutes` — the course's `in_class` over the methodology's, over 10. Reported against `in-class.md` | advisory | warn (D-028/D-031e/D-037) |
| `item_no_correct_choice` | a choice-format item has ≥1 choice marked `correct` (split from `item_reference`, D-037) | advisory | warn |
| `multiple_choice_one_correct` | a `multiple-choice` item marks at most one choice `correct` — several right answers make it `multiple-select`. Not a homework item (its key is in its answers file) | advisory | warn (D-056) |
| `syllabus_workload_missing` | the syllabus declares no `workload` | advisory | warn |
| `unknown_rule` | a rule code in `course.yaml` `rules:`, a methodology's `rules:`, or an `accepted:` entry names no rule — a typo that would otherwise silently do nothing | advisory | warn |
| `accepted_without_reason` | an `accepted:` entry gives no `reason` (or a blank one). The exception still takes effect (D-038) | advisory | warn |
| `material_locator_in_text` | a `M<NNNN>#anchor` in the Markdown body of a course file (not `LOG.md`, not `ingested/`) — or in the syllabus's `unit_map[].evidence` (D-044: front matter, but nothing about the syllabus's content is an error) — names a real material and anchor (§8.7). Consistency rule | integrity, reported as advisory (prose) | warn |
| `materials_not_ingested` | a source (file or `links.md` line) is new, changed, moved or gone since the last ingest — one finding, reported against `materials/manifest.yaml` (D-035). **Ignores `source/private/`** (D-040): its files are not looked at and private materials are not judged — what is there differs per machine, and `classkit doctor` reports it. For a material whose hand-edit refusal awaits the teacher, the message says so and names `classkit ingest --keep ID` / `--overwrite ID`, not "run /ingest" (F-25): its source changed and its ingested file differs from `ingested_hash` | advisory | warn |
| `methodology_replaces_framework` | the course's own methodology, `course/methodologies/<name>.yaml`, has the name of one the framework ships, so it replaces it for this course and no longer gets the framework's changes to it (plugin migration, Phase 4). Reported against the course's file. Consistency rule | advisory | warn |
| `course_gitignore_missing` | `course/.gitignore` is absent or does not list `materials/source/private/` and `materials/private-text/` (§8.7). Reported against `course/.gitignore`. Consistency rule | advisory | warn |
| `instructor_material_cited` | a student-facing locator (a study path's `ref`, a guiding question's `answer[].ref`) names a material with `audience: instructor` (D-040). Consistency rule | advisory | **alert** |
| `private_material_committed` | git tracks a file under `materials/source/private/` or `materials/private-text/` (any case) — it is in the repo's history; removing it from history is the teacher's decision. One finding, reported against `materials/manifest.yaml`; skipped silently outside git (D-040). Consistency rule | advisory | warn |
| `unit_has_entry_quiz_items` | the unit has ≥1 item with `usage: in-class-quiz`. Skipped for a unit whose recorded stage is *planned* — the quiz is built with the unit (D-047's reasoning). Reported against `unit.md` | advisory | warn (D-031c) |
| `open_item_without_rubric` | an `open` item has a `rubric` — a homework item's is in its answers file, so it is not read here | advisory | warn (D-038) |
| `quiz_groups` | the unit's entry quiz has the settings' `groups` versions, each with `items_per_group` items; with several versions, every item names its own in `quiz_group`, within range. Counts reported against `unit.md`. Consistency rule: silent without quiz settings, and until the unit has a quiz item — as are the next three | advisory | warn (D-056) |
| `quiz_item_shape` | a quiz item has the settings' `format`, and its file the settings' number of `choices` ("I don't know" is the export's, not counted) | advisory | warn (D-056) |
| `quiz_group_balance` | within a version the items' `difficulty` differ (and is set); every version has the same mix. Reported against `unit.md` | advisory | warn (D-056) |
| `quiz_topic_overlap` | no guiding question is tested by two quiz items of the unit; a version's items come from different study sessions | advisory | warn (D-056) |
| `quiz_minutes` | the class hour's quiz activity takes the settings' `minutes`. Reported against `in-class.md` | advisory | warn (D-056) |
| `companion_goal_reference` | a companion's part names a Guiding Question its unit does not have. Consistency, silent without `companion.md` | integrity | error (D-057) |
| `companion_teaches` | a companion's part has no video, text or prompt — it only points to the book, or holds nothing | advisory | warn (D-057) |
| `companion_question_key` | a question on a companion's video the page cannot check: a multiple-choice one without exactly one correct choice, a numeric one without its `answer` | advisory | warn (D-057) |
| `companion_time` | a session the companion teaches, timed as a student following it spends it — the companion's item `minutes` for its questions, the others' `est_minutes`, the overhead — against the session's budget, within tolerance; an item with no `minutes` makes it *unverifiable*. Sessions it does not touch are `session_budget_feasibility`'s | advisory | warn (D-057) |
| `companion_goal_missing` | a Guiding Question, not deferred to class, that the unit's companion does not teach | advisory | warn (D-057) |
| `guiding_question_assessed` | every guiding question is tested by ≥1 assessment item | advisory | **off in Core**; warn from the Assessment phase **(D-031c)** |

Retired by D-020, in step 4: `path_estimate_missing`, `min_paths_per_goal`, `session_path_feasibility` (now `session_budget_feasibility`), and the per-path `_estimate_path` helper. A course's `rules:` or `accepted:` naming one of them gets `unknown_rule`.

**Which course state a rule applies to (D-033).** A course spends almost all of its life *half
built* — steps 1–6 of the implementation plan, and a teacher's whole authoring semester, happen in
that state, and invariant 6 requires a freshly scaffolded course to validate clean. Every rule must
therefore say which state it judges. There are two kinds:

- **Consistency rules — always active, at every state.** They ask whether what *is* present holds
  together: schema conformance, id consistency, dangling references (`goal_maps_to_objective`,
  `objective_maps_to_outcome`, `activity_references_guiding_question`, `item_reference`,
  `activity_item_reference`, `answer_reference_present`, `deferred_question_resolved_in_class`),
  duration sums, and counts against methodology ranges. A course half-written can still be
  internally consistent, so these fire from the first unit onwards.
- **Completeness rules — active only once the course is complete.** They ask whether *everything
  promised* has been delivered, which is unanswerable while material is still being written.
  `outcome_coverage` is the case in point: read against a 3-of-13-unit course, every not-yet-covered
  outcome is an error, so the rule would fail every scaffolded course (breaking invariant 6) and
  shout through an entire authoring semester until the teacher switched it off.

**The course is complete when the number of units on disk equals `course.yaml`'s `units`** — the
condition `unit_count` already computes. While it is incomplete, a completeness rule does not fire,
and `classkit validate` **reports that it was skipped and why** ("outcome_coverage: skipped — course
incomplete, 3 of 13 units"), so a skipped check is visible rather than silent.

Note the asymmetry this produces in the coverage chain, which is deliberate: **objective → outcome is
a consistency rule** (an objective that rolls up to nothing is wrong the moment it is written, and is
caught immediately), while **outcome → objective is a completeness rule** (an outcome nothing covers
yet is simply unfinished work). The chain is checked in both directions, but the two directions
become meaningful at different times.

**Why `syllabus_missing` is a high-priority alert (D-033, softened from error by D-037).** `scaffold course` always creates the
syllabus, so it can only be absent if it was deleted. Worse, a course with no syllabus has **no
Course Outcomes**, which makes `outcome_coverage` *vacuously true* — the rule that closes the
coverage chain would pass most confidently exactly when the roof is gone. An alert is the honest
severity: the teacher may be mid-rewrite, but a silently-empty guarantee must not go unnoticed.

**Why `guiding_question_assessed` is off in Core (D-031c).** In Core the only assessment items are
entry-quiz items, and a short entry quiz cannot test all ~15–20 of a unit's guiding questions. The
rule would therefore fire on every valid unit, and a warning that always fires teaches the teacher to
ignore all warnings. It is switched off in `question-driven-25`'s `rules:` block and turns on in the
Assessment phase, when homework and exams make full coverage a reasonable expectation.
`unit_has_entry_quiz_items` is the Core-appropriate replacement: it checks the quiz exists at all,
not that it covers everything.

### 8.5 The methodology contract

The **study-session schema (§8.2) is the contract** between a methodology and the rest of the
framework. A methodology sets the numbers and the vocabulary of `goal.type`; downstream reads only
the produced `goals[]` and the session structure — never the methodology's identity (invariant 3).

- **Read from the methodology:** sessions per unit, session length and budget tolerance, goals per
  session, allowed goal types, unit total minutes and objective range, the in-class
  scope/minutes/activity range/allowed activity types/opening-quiz flag/unmapped-time cap, allowed
  study-path kinds and the per-session minimum, and rule severities. A course may override selected
  values in `course.yaml` (`time_constants`, `in_class.max_unmapped_minutes`); the methodology
  supplies the default, the course has the last word.
- **Downstream may** specialize on `goal.type` — a methodology emitting `task` or `reading` instead of
  `question` still works. **Downstream must not** branch on `methodology.id`, or assume the
  question-driven numbers. Code that does either is a bug against D-011 and invariant 3.
- **Adding a methodology** is a new YAML file named in `course.yaml`; no code change (§2.5). *This is
  the load-bearing claim of the multi-teacher premise, and it is still unverified — see §9.*

### 8.6 The write path

Invariant 5 and §5.2 rule 2 say a teacher's work is never overwritten without permission, and that
the guarantee is enforced in code. This is the code (D-031b). Every agent and every command puts
content on disk through it — from Python as `classkit.write.write()`, from a shell as
`classkit write`. `classkit` itself runs from the plugin, as a plain command with the plugin's own
Python environment (§8.10).

**The refusal is structural.** With default arguments the call *cannot* replace a file that already
has content: it returns a `refused` outcome and touches nothing. A caller that ignores the return
value therefore still loses nothing. Replacing content requires a separate, deliberate act —
`overwrite=True`, `--overwrite` — which is the "explicit confirmation" §5.2 requires; the command
shows the teacher what is there (the refusal quotes the opening of the existing file) and asks
before taking it.

| Outcome | When | Wrote? |
|---|---|---|
| `created` | the target did not exist | yes |
| `replaced` | the target existed and either held no content, or `overwrite` was given | yes |
| `unchanged` | the target already holds exactly this content | no (no-op) |
| `refused` | the target has content and `overwrite` was not given | **no** |
| `appended` | `append()` / `--append`: content added to the end; existing bytes untouched | yes |

Two cases are deliberately *not* refusals, because nothing can be lost in either: a file holding
only whitespace, and a file already holding exactly the content being written — so re-running a
command is safe. Anything unreadable as text counts as content; refusing is the safe direction.

```
classkit write PATH [--from FILE] [--overwrite | --append] [--dry-run] [--diff]
```

Content comes from standard input unless `--from` names a file. Exit codes: `0` written or already
identical, `3` refused — distinct from the generic failure code `2`, so a caller can tell *"ask the
teacher first"* apart from *"something broke"*. `--dry-run` answers "may I write here?" without
writing, which is what a command uses to check a target before it generates anything. **`--diff`**
(D-040) prints a unified diff of exactly what `--overwrite` would change, without writing:
a command that must change part of a file (one key in `course.yaml`) shows the teacher that diff,
and writes with `--overwrite` only once it is approved. No key-level editor: preserving the comments
in a teacher's YAML would need a new dependency and a path syntax, for a rare operation.

**Appending** — `classkit.write.append()`, `classkit write --append` — adds to the end of a file and
never rewrites existing bytes, so it needs no confirmation; a missing file is created through
`write()`. It exists so that *every* write, including the course log's, goes through this one path
(D-038). `--append` and `--overwrite` are mutually exclusive.

**Removing (D-041)** — `classkit.write.remove(path, expected_hash)` deletes a file only if
its content still hashes to what the caller says it wrote, and refuses otherwise — the same
argument that lets ingest replace its own unedited output. It exists so that the one deletion
ingest needs (a local full text no longer wanted) also goes through this path. No CLI verb: nothing
a teacher runs deletes files.

**Permissions (D-041).** Replacing a file keeps its permission bits; a new file gets the
usual default (the user's umask), not the temporary file's private `0600`.

`scaffold` is this path's create-only special case: `write_new()` calls it and never passes
`overwrite`, so scaffolding has no way to replace a teacher's file at all.

> **The guarantee is only as structural as the agents' tool sets.** An agent that still has `Write`
> or `Edit` in its front matter can bypass this path entirely. Routing each writing agent through it
> — and removing those tools — is a per-agent change, made in the step where that agent is built.

### 8.7 Materials and ingest (D-035)

Ingest turns whatever a teacher already has — in whatever state it is in — into something every later
agent can read and **cite precisely**. It assumes no organization: one folder of everything, or a
tidy tree, duplicates included.

#### Layout — two layers, never mixed

```
course/
  .gitignore               scaffolded: keeps private material out of git (D-040)
  .gitattributes           scaffolded: every text file LF, so hashes match on Windows clones
  materials/
    source/                the teacher's: any files, any structure. Agents never modify it.
      links.md             the course's links, one per line
      private/             (D-040) the teacher's files that must not be committed —
                           a published book, a solutions manual. Gitignored.
    ingested/              derived and committed: one .md per material, flat, named by id
      M0007-heaps.md
      M0012-2024-final.md
      M0005-clrs.md        for a private material: the INDEX only — no body text
    private-text/          (D-040) derived, gitignored, this machine only: the full
      M0005-clrs.md        text of each private material, same anchors as its index
    manifest.yaml          every material: id, kind, format, paths, hashes, status
    coverage.md            (D-040) the latest coverage report, written by /ingest
```

`ingested/` is **flat and keyed by a stable id**, not a mirror of `source/`. A file that is renamed or
moved keeps its id (the manifest matches it by content hash), so **locators never break when the
teacher reorganizes `source/`**.

Everything under `source/` is material except: the top-level `README.md` (scaffolded) and
`links.md` (read separately), any path with a component starting with `.`, Office lock files
(`~$…`), and `Thumbs.db` / `desktop.ini`. `scaffold course` creates `source/README.md`,
`source/links.md`, `source/private/` (D-048 — from day one, so the private option is visible; being
gitignored, a clone does not get it, and `doctor` notes that) and `ingested/`; the manifest is created by
the first ingest. The one tool that writes under `source/` is `classkit add-url`, which appends to
`links.md`.

#### `links.md`

One link per line, optionally followed by `—` and a note:

```
https://www.youtube.com/watch?v=… — heaps explained, 12 min, good for U06
https://en.wikipedia.org/wiki/Binary_heap
```

Parsing: blank lines, `#` headings and `<!-- … -->` comments are skipped; a leading list bullet
and Markdown `[text](url)` are accepted; ` — `, ` – `, ` -- ` or ` - ` separate the note. Any other
line is **not a link**: it is listed in the pre-flight report and ignored, never guessed at. A URL
must be `http(s)` with a host. Two URLs are the same link when they match with scheme and host
lowercased, the fragment and a trailing slash dropped — the query is kept (`watch?v=…` is a video's
whole identity).

`classkit add-url URL [--note TEXT]` appends a line through the write path's append mode (§8.6),
rejecting a malformed URL or one already listed (exit 2).
**A link becomes a material only when the teacher lists it** (D-040). Ingest does **not** harvest
URLs from inside slides and documents: in the hand test that recorded a book's whole bibliography as
course materials, broke URLs at line wraps, and buried the one link that mattered. A link inside a
deck is readable in the deck's ingested text (kept as `[text](url)`). The classifying agent *mentions* links it
noticed that look like course resources ("the Unit 1 deck links to an AI tutor — add it with
`classkit add-url`?"); the teacher decides. Each listed link becomes a material of kind `video` (a
known video host or a video file extension) or `link`. **In Core only the link and safely fetchable metadata (title,
duration) are recorded — not its content.** Fetching is best-effort — 5-second timeout, HTML only,
the first 512 KB — and a link whose metadata cannot be fetched is recorded all the same, titled by
its note or its URL (`--no-fetch` skips it). A link listed only in `links.md` is marked removed when
its line goes. A link harvested by an
earlier version (it carries `found_in`) is treated the same way: the next ingest marks it removed
unless `links.md` lists it, and listing it restores its old id, so a locator to it keeps working.

#### The manifest

`materials/manifest.yaml` — a list; each material:

| Field | Type | Req | Notes |
|---|---|---|---|
| `id` | `M<NNNN>` | ✓ | assigned once, never reused |
| `title` | string | ✓ | **a deck: slide 1's title only, else the file name** (D-048 — a later slide's title is a section or a digression: the hand test's Unit 4 deck was titled after a tribute on slide 2; PPTX metadata titles are not used). Other formats: the first heading, else the file's metadata title — unless it is tool boilerplate ("PowerPoint Presentation", "Microsoft Word - …") **or looks like a file name or a path** (`manual.dvi`, `*.tex`, `*.pdf`, `C:\…`; D-040/F-12) — else the file name, made readable (`.`, `-`, `_` → spaces, extension dropped; a dot between digits kept, `ch6.2`). **Never a PDF's first line of text** (D-040/F-12). A plain-text file, which has nothing else, is still titled by its first line — except a private one (G-9). A link's fetched title, else its note, else its URL. Editable; re-ingest keeps it |
| `format` | string | ✓ | `pptx`, `pdf`, `docx`, `md`, `odt`, `url`, … |
| `kind` | enum | ✓ | `slides \| textbook \| notes \| exam \| exercise \| syllabus \| reading \| link \| video \| other` — set by the classifying agent, correctable by the teacher |
| `sources` | array\<string\> | ✓ | paths under `source/` (or the URL); **more than one when duplicates were merged** |
| `canonical` | string | ✓ | which of `sources` the anchors refer to (a PPTX over its PDF export, since "slide 18" beats "page 18") |
| `source_hash` | string | ✓ | hash (`sha256:…`) of the canonical source **as last converted**; for a link, of its normalized URL |
| `source_hashes` | map path→hash | | the *current* hash of every path in `sources` — how a renamed or moved file is re-matched, including a merged copy that is not canonical. `source_hashes[canonical] ≠ source_hash` means the source changed and is not yet converted |
| `ingested_hash` | string | | hash of the `.md` ingest last wrote — lets a hand edit be detected |
| `status` | enum | ✓ | `ingested \| unsupported \| no-text \| media \| link` |
| `status_reason` | string | | e.g. "install LibreOffice, or export to PDF" |
| `units` | array\<`U<NN>`\> or `all` | | units this material appears to support — a hint, proposed by the agent. **`all`** = course-wide (the textbook, the syllabus); `[]` = no particular unit (D-040). Set by `/ingest` before any unit exists, from the material's own numbering; **re-mapped by `/plan-unit` once the unit map is approved (target, D-039, step 3)** |
| `found_in` | `M<NNNN>` or `M<NNNN>#anchor` | | **retired (D-040)** — links are no longer harvested from materials; kept in the schema only so a manifest written before D-040 still validates |
| `note` | string | | for a link: the note after it in `links.md` |
| `duration` | string | | for a video link, when its page declares one: `12:03`, `1:02:45` |
| `ingested_at` | date | | `YYYY-MM-DD`, stored as a string |
| `removed_at` | date | | the source disappeared. The record and its `.md` are kept, so locators to it fail visibly |
| `merged_into` | `M<NNNN>` | | the teacher confirmed this is the same material as another; its sources moved there and this id is retired |
| `private` | boolean | | (D-040) `true` when the canonical source **as last converted** was under `source/private/` (like `source_hash`, it records the last conversion: a file just moved in or out differs from it until the next ingest converts it). Set by ingest from the path, never by hand; written only when `true`; recorded so that a clone without the file still knows |
| `private_text_hash` | string | | **retired (D-041)** — was the hash of the full text in `private-text/`; a committed field cannot describe a machine-local file (extraction differs across library versions). The full text now certifies itself (below). Kept in the schema only so an older manifest validates |
| `roles` | array\<enum\> | | **(D-048)** `scope` and/or `reference`. **`scope`** — the teacher's material that sets *what* is taught in its units and *at what depth* (their decks, their annotated lecture notes); **`reference`** — the fuller source (the textbook). A material may be both (a book taught straight from); empty or absent means neither (a past exam, an old syllabus, a link). Proposed by the classifying agent, confirmed by the teacher at gate 3 like `kind` and `audience`. `/plan-unit` checks that some `scope` material reaches each unit it plans (§5.1) |
| `audience` | enum | | (D-040) `student \| instructor`; absent means `student`. Who may be *pointed at* this material. Proposed by the classifying agent, confirmed by the teacher at gate 3. Independent of `private` (a published book is private but `student`) |

Schema: `schemas/manifest.schema.json`, checked by `classkit validate` (`schema`; an unreadable
manifest is a `schema` error too). The file is tool-owned: every save rewrites the whole list from
what was loaded, so a value the teacher corrected survives, but a YAML comment they added does not.
Records are never deleted, which is also what keeps ids from being reused; a new id is one past the
highest in the manifest **or** among `ingested/` file names. Before classification, `kind` is
guessed from the format (`slides` for decks, `video` for media and video links, `link`, else
`other`).

#### An ingested file

Front matter carries the id, title, format, canonical source path and `source_hash`. The body is the
extracted text with **explicit anchors**, so a locator names a place that demonstrably exists. The
file lives at `ingested/M<NNNN>-<slug>.md` and is found by its `M<NNNN>-` prefix, so the slug may be
renamed by hand.

**The teacher's annotations are extracted (D-048).** A teacher's highlights and comments on a
PDF are how they mark *what* to teach and *at what level* — in the hand test, 140 highlights and 16
comments in one chapter of the lecture notes, none of which any agent saw. After each page's text, a
block lists that page's annotations:

```
**Teacher's annotations on this page** (6 highlights, 2 comments):
- highlighted: "the running time of merge sort is Θ(n lg n)"
- comment: "Ask in class what is the running time of merge"
```

A block, not marks inside the running text: matching highlight positions to extracted text is
fragile exactly where extraction is already shaky; the block is deterministic. Highlights give the
text under them (approximately: whole text fragments as the PDF stores them, those starting
inside the highlight; a highlight carrying a note shows both); comments (text notes, free-text boxes) their contents; stamps their label. **For a
private material, annotations go only into the local full text** (`private-text/`): a highlight *is*
publisher text, and a comment may quote it; the committed index carries only the **counts** per page
("6 highlights, 2 comments"), never their text — D-040's rule that the index holds no body text,
kept simple. The run summary's "Check these extractions" reports "N highlights, M comments" per
file, so their presence is visible; the classifying agent treats an annotated document as a likely
`scope` material (`roles`).

| Format | Anchor | Locator |
|---|---|---|
| PPTX, ODP | one heading per slide: `## Slide 18` | `M0007#slide-18` |
| PDF | one heading per page: `## Page 34` | `M0003#page-34` |
| DOCX, ODT, RTF, MD, HTML | the document's own headings, slugified | `M0012#question-3` |
| TXT | none — plain text has no structure; a line starting `#` is escaped | `M0015` |
| link, video | none — the material is the link | `M0020` (a timestamp goes in the locator's `note`) |

- **Anchors are slugs of the body's ATX headings** (`#`…`######`), outside fenced code blocks: lowercased,
  every run of non-word characters replaced by `-`, Unicode letters kept. A repeated heading gets
  `-1`, `-2`, … as GitHub's renderer does. So `## Slide 18` → `slide-18`. Body text that would start
  with `#` is escaped, so extraction never invents an anchor.
- **Slides** are numbered by position in the deck, hidden slides included (marked `*(hidden slide)*`);
  the slide title follows the heading in bold, then the text, tables and speaker notes.
- **Pages** are physical pages, 1-based — they always exist and never repeat. Where the PDF's
  printed page label differs (front matter, a textbook's own numbering) it is noted under the
  heading, `*(printed page 45)*`, so a teacher citing "p. 45" can find `page-63`. Because a wrong
  page still validates (page 45 exists), **every book citation also names the book's own
  coordinates in its `note`** — section, exercise or question number, printed page (§8.2, D-039).
- A **`no-text`** PDF still gets its page headings, with empty text: a locator to a page that exists
  resolves, and the teacher may type the text in by hand.
- `unsupported` and `media` materials have no `.md` and no anchors; they are cited by id alone.

#### Private and instructor-only material (D-040)

Two different properties, with two mechanisms suited to each:

| | Example | Source committed? | Full text committed? | Student-facing material may cite it? |
|---|---|---|---|---|
| ordinary | the teacher's own slides | yes | yes | yes |
| **private** | a published textbook's PDF | **no** | **no** — index only | yes |
| **instructor** | a solutions manual, a past exam | per its folder | per its folder | **no** |

**Private = where the file is.** Anything under `source/private/` is private — the folder name
matched **in any case**, because macOS git ignores `Private/` too, and treating it as ordinary
would commit the full text of a file whose source git keeps out (`doctor` asks for the exact name).
Git ignores by path, not by manifest field, so a folder is the one mechanism a `.gitignore` can
protect. `scaffold course` writes `course/.gitignore` covering `materials/source/private/` and
`materials/private-text/` — in `course/`, so it belongs to the course and never conflicts with a
framework update; create-only, like every scaffolded file, so re-running `scaffold course` adds it
to an older course (and logs that it did). The rules protect a clone only if `course/.gitignore`
is itself committed — a global excludes file that lists `.gitignore` defeats that silently, and
`doctor` reports it.

- **The committed `ingested/M<NNNN>-slug.md` of a private material is an index**, not the text:
  front matter as usual plus `text: index`, and in the body **every anchor heading the full text
  has**, each followed only by its one-line labels — never body text:
  - PDF: per page, the printed page label where it differs from the physical number (as in the full
    text, `*(printed page 45)*`) and the section(s) that start on that page, from the PDF's outline
    (bookmarks), `*(section: 6.2 Maintaining the heap property)*`; without an outline, pages and
    labels only;
  - PPTX/ODP: per slide, the slide title (`**Heaps**`) and `*(hidden slide)*`;
  - DOCX and other heading-structured formats: the headings themselves (they *are* the anchors).

  A label is one line of at most 120 characters, never a heading. The material's `title` — in the
  index's front matter and the manifest, both committed — is never a line of body text either: a
  heading, slide title or metadata title, else the file name (not a PDF's first line). A few KB.
  Locators resolve against the index, so they validate on every clone. The index is ingest's own
  output (`ingested_hash`, hand-edit protection as for any ingested file).
- **The full text is written to `materials/private-text/M<NNNN>-slug.md`** — gitignored, this
  machine only, the same anchors, its front matter carrying the `source_hash` it was made from
  **and `body_hash`, the hash of the file as ingest wrote it, without that line (D-041)**. The full text
  *certifies itself*: a body that still matches `body_hash` is ingest's own output and may be
  replaced freely — including a **stale** one, made from another version of the source, which is
  simply refreshed; a body that does not match is the teacher's edit and is protected like any hand
  edit (refused through the write path, `--keep` / `--overwrite`). Nothing machine-specific reaches
  the committed manifest. (D-041 replaces the committed `private_text_hash`: extraction is
  deterministic only for one library version, so a TA's ingest rewrote it and made the teacher's
  own unedited text look edited — and a stale text could not be told from an edited one.) Editing
  the front matter itself breaks the self-check, and the file then counts as edited — the safe
  direction. A full text written before D-041 has no `body_hash`: it counts as unedited if it
  matches the retired `private_text_hash` its manifest record still carries, else as edited; ingest
  drops that field whenever it next converts the material. Both files are checked before either is written, so a refusal of one leaves both as
  they were — an index and a full text from different versions would disagree about their anchors.
  Agents read the full text when it is there. Where it is not, the material is *index only here*:
  an agent says so and must not present recall as a reading of it.
- **A private source that appears on a machine** (a TA copies the PDF in) is matched by hash like any
  file; if its full text is missing or stale here, ingest writes it, and leaves the committed index
  alone when nothing changed. Such a run changes nothing committed — not the index, not the
  manifest's `ingested_at` — so it is reported as `full text … (this machine only)` and is **not a
  course-log entry**.
- **A private source that is missing is "not on this machine", never "removed".** A teacher's
  machine without the PDF and a TA's clone that never had it are indistinguishable from inside a
  checkout, so ingest does not mark a private material removed, and its locators keep resolving.
  Removing one is explicit: `classkit material remove ID` (run by the teacher, or by `/ingest` on
  the teacher's confirmation). It refuses a material that is not private (delete its source;
  ingest marks it removed) and one whose source is still on this machine (the next ingest would
  restore it). Like every removal it keeps the record and the index, so a locator to it fails
  visibly. Cost, accepted: a book deleted from the teacher's own machine keeps its record until
  removed; `classkit doctor` lists it.
- **Moving a file into or out of `private/`** is a move (same id) that changes `private`: the next
  ingest rewrites the committed `.md` as an index (or as the full text) and adds or drops the local
  copy — dropping it only if it is exactly what ingest wrote (its `body_hash` proves no edit is
  lost), through the write path's guarded `remove()` (D-041); a hand-edited one stays, and `doctor` lists it as a leftover. Moving a file into `private/` **does not remove it from git history**; `validate` reports it
  (`private_material_committed`), and cleaning history stays the teacher's decision.
- **Two machines with different copies of the same private source** (a corrected printing on the
  teacher's machine, the old PDF on a TA's): each sees the other's as *changed*, and **the last
  machine to ingest rebuilds the committed index** from its copy (D-041, accepted while one person
  usually ingests). `doctor` reports, as a note, when this machine's copy differs from the one the
  committed index was built from (D-041) — a note, not an action, because from inside a checkout "I updated the book" and "my copy is older" look the same. If several people ingest one course, revisit:
  an explicit `ingest --reindex ID` was the rejected alternative.
- **An identical copy across the boundary** (`source/clrs.pdf` *and* `source/private/clrs.pdf`) is
  one material whose canonical source is the public path — so it is **not** private, and the
  public copy is committed anyway. Copying into `private/` protects nothing; only deleting the public
  copy does, and that is the teacher's call. `doctor` reports it as an ACTION; once the public copy
  is gone, the private one becomes canonical and the next ingest makes the material private.
  Preferring a private path as canonical was rejected: it would commit an index while the PDF itself
  stayed committed — a false sense of privacy.
- **Agents never copy text from a private material into a course file** (D-042). Code keeps the
  text out of what *code* writes (the index); but agents read the full text and write committed
  files too — the coverage report, sessions, activities, notes, the course log. The rule, in the
  root `CLAUDE.md` and each agent that reads material: cite by locator, say it in your own words, at
  most a short phrase in quotation marks. The check is in `classkit doctor` — only a machine with
  the full text can make it: every committed course Markdown file (all of `course/` except
  `materials/source/`, `materials/ingested/` and `materials/private-text/`; the course log
  included) is compared with every private full text here, and a run of **12 or more consecutive
  words** in common is an ACTION naming the file, the material and its anchor. It catches verbatim
  copying, not close paraphrase; the threshold is a first guess. On a machine with no private full
  text the check is skipped and says so. Cost: on a book-sized text (~600k words) it takes a few
  seconds and ~150 MB.
- **The framework does not decide what is copyrighted.** The classifying agent may say "this looks
  like a published book — consider moving it to `source/private/`"; the move is the teacher's.
- Without an outline (a scan, some exports) the index has pages and printed labels but no sections.

**Instructor = what the material is.** The manifest's `audience: instructor`, proposed by the
classifying agent with its reason and confirmed by the teacher at gate 3. Default `student`: most
material is student-facing, and gate 3 follows conversion directly.

- **Citing it from a student-facing place is an `alert`** (`instructor_material_cited`): a study
  path's `ref`, a guiding question's `answer` (D-019), and others later. **Not**
  the in-class plan or an assessment item's model answer — those are the teacher's, and "discuss the
  manual's solution on p. 13" is legitimate there.
- An alert, not an error (D-037): a study path in the course repo does not reach a student until it
  is *published*. **The hard guarantee is at publication** — every exporter refuses, in code, to
  bundle or publish `audience: instructor` or private material (Exports phase).
- Which fields count as student-facing is one table in the validator, like `LOCATOR_FIELDS`: a
  guiding question's `answer[].ref` and the session's `paths[].ref` (and a deprecated per-question
  path's). `activities[].materials` is deliberately absent.
- "Instructor" does not mean "agents never read it": the classifier must read a solutions manual to
  classify it. It means "never pointed at, or handed to, a student". What an agent reads also goes to
  the model provider; neither property changes that.

**`classkit doctor`** — this machine's copy of the course, read-only, each line `ok`, `note` or
`ACTION`, the last with the command that fixes it: `course/.gitignore` present and in effect for
`private/` and `private-text/` (asked of git in a repository, read from the file outside one), and
itself committed — not ignored by a global excludes file; a `Private/` in another case; per private
material, whether its source and its full text are here, whether the full text is stale against the
source or hand-edited (a note), whether this machine's copy of the source differs from the one the
committed index was built from (a note), and whether its committed copy is
really an index; new or moved private files; leftover full texts whose material is gone, merged, no
longer private or unknown; the framework's dependencies (classkit's own requirements) importable;
the optional converters available (pandoc, LibreOffice), with how many materials wait for each; the
working mode. A full text is *stale* when the `source_hash` in its front matter differs from the
manifest's. **A private source not on this machine is a `note`, not an action** — a TA's clone
without the book is normal. Exit `0` when nothing needs action, `1` when something does — so a
script can gate on it; `--course DIR` as elsewhere. `/ingest` runs it first, and an agent runs it before relying on a
private material's full text. The pre-flight refers to it rather than repeating it.

**`course_gitignore_missing` (warn, D-041)** — `validate`'s side of the same protection:
the course has no `course/.gitignore`, or it does not list `materials/source/private/` and
`materials/private-text/`. Committed state, the same on every clone, so it catches the clone that
never received the file. It reads the disk, so it cannot see a `.gitignore` present but never
committed (a global excludes file that ignores `.gitignore` — found on the author's machine);
`doctor`, which asks git, catches that. The two complement each other.

`private_material_committed` asks git which files under `materials/source/private/` and
`materials/private-text/` are tracked (`git ls-files`). Outside a git repository, or without git, it
is skipped silently and `doctor` says why.

#### Extractors — proactive for common formats, reactive for the rest

Conversion is **code**, not agent work (D-018): it must produce the *same anchors every time*, or
locators rot.

- **Built in** (Python, installed with the framework): `.md`, `.txt`, `.pptx`, `.pdf` (text layer),
  `.docx`.
- **Through optional external converters**, when installed: pandoc (`.odt`, `.rtf`, `.html`,
  `.epub`) and LibreOffice (`.ppt`, `.doc`, `.odp`, converted first to a built-in format). If they are
  missing, those files are marked `unsupported` with a hint — never silently dropped.
- **Anything else**: recorded as `unsupported`, listed in the pre-flight report, never fatal to the run.
  The teacher can export it to PDF and re-ingest.
- **Flagged, not handled in Core:** scanned PDFs with no text layer (`no-text` — would need OCR) and
  audio/video files (`media` — recorded, content not extracted).
- **Extraction quality (D-040 — the hand test's F-03, F-06–F-10).**
  - **DOCX text boxes** (`w:txbxContent`, including inside `mc:AlternateContent` — read the
    `Choice` or the `Fallback`, never both) are extracted with the body. An official syllabus made of
    text boxes came out as 13 characters.
  - **Equations** in slides and documents (Office Math, `m:oMath`; in a deck, inside
    `mc:AlternateContent`) are extracted as linear text in a code span — `` `(n)/(2)+x^(2)` `` — where
    possible, else as an `[equation]` placeholder, so a reader knows something is there.
  - **PDF text** is normalised: ligatures (`ﬁ`, `ﬂ`, …) expanded; fontTools installed for `pypdf`.
    That did **not** fix CLRS 4e, whose font maps every "fi" to `û` (~4,700 words). So (D-048): a
    **repair** — `û` inside an otherwise-ASCII word becomes `fi` — runs **only when the substitution
    is systematic across the document** (≥ 20 such words), so a French "sûr" quoted in an English
    book survives; and a **garbled-text probe** runs after every extraction — words that are ASCII
    but for one stray Latin letter (Greek, i.e. mathematics, excluded), reported under "Check these
    extractions" when ≥ 20 and ≥ 0.5% of the words: "~N words look garbled (e.g. "eÿcient") — a
    font-encoding problem". It flags real French or German text too; the message says so. Formula
    layout in PDFs remains unreliable; known.
  - **A DOCX with no heading styles** (an institution's form of bold labels) gets anchors: a
    paragraph that is entirely bold, at most 80 characters and ends with ":" is a heading (D-048).
  - **Low yield is reported, never silent.** Per material, the run summary flags an extraction far
    smaller than its source (e.g. a few characters from a 45 KB document) and counts empty slides
    and pages ("20 of 37 slides have no text"), so thin extraction is not mistaken for thin teaching.
    "Far smaller" is measured for DOCX and PPTX against the document's own XML (its pictures do not
    count): under 0.005 characters per byte, once the XML is over 20 KB. A PDF's measure is its empty
    pages (and `no-text` for a scan). `/ingest` passes these lines to the classifier.
  - **Library noise is captured**: what the readers log or warn (pypdf, python-pptx, python-docx,
    fontTools) is not printed; a file that drew complaints is reported once, by name, with the count
    and the first message — in the pre-flight and in the run summary.
- **Adding a format** is one extractor registered by file extension — an extension point like adding a
  methodology (§2.5). In code: `@register(".ext")` in `src/classkit/ingest/extract.py`, a function
  from a path to the extracted Markdown, its title, and a status (and, for a private material's index,
  its one-line labels). A hyperlink is kept in the Markdown as `[text](url)` — a PDF's link
  annotation as `*(link: url)*` — so it stays readable; it is never recorded as a material (D-040).
- A file an extractor cannot read (corrupt, password-protected) is `unsupported` with the reason;
  one bad file never stops the run. An `unsupported` file is retried only once an optional converter
  for its format has been installed.
- External converters work on a temporary copy; nothing is ever written next to a file in `source/`.

#### How a run works

```
classkit ingest [--preflight] [--overwrite ID]... [--keep ID]... [--no-fetch]
                [--why TEXT] [--no-log] [--course DIR]
classkit add-url URL [--note TEXT] [--course DIR]
classkit material apply [--from FILE] [--course DIR]       # YAML list of {id, kind?, units?, title?}
classkit material set ID [--kind K] [--unit UNN|all]... [--no-units] [--title T] [--course DIR]
classkit material merge ID --into ID [--course DIR]
classkit material remove ID [--course DIR]                 # only a private material, once its source is gone here
classkit doctor [--course DIR]
```

`material apply` and `material set` also accept `audience` (`--audience student|instructor`).

1. **Pre-flight, no processing** — `classkit ingest --preflight` writes nothing. Files found by
   format and total size, total slides and PDF pages, links in `links.md`,
   non-link lines in `links.md`, what changed since the last ingest — **by name and id**, not only counted (F-23; up to 15 per kind) —, files the
   reader complained about (once each), exact copies (merged
   silently), unsupported and media files with their hints, and a rough
   time estimate. Then the command **waits for approval** (§5.2).
2. **Convert** — `classkit ingest` processes only materials that are new or whose source changed
   (plus one whose `.md` is missing). It first applies the bookkeeping — moves, exact duplicates,
   removals — then converts one material at a time, **saving the manifest after each**, so an
   interrupted run resumes where it stopped. If it stopped between writing a `.md` and saving the
   manifest, the next run *adopts* that orphan (same canonical path, same source hash) rather than
   minting a second id.
3. **Classify** — the `material-classifier` agent is **read-only** (`Read`, `Grep`,
   `Glob`; no `Write`, `Edit` or `Bash` — D-039: it reads more untrusted text than any other agent,
   so it can run nothing). It **returns** `kind`, `units` and `audience` for each
   material as a YAML block — flagging any that looks like a published book outside `private/` —
   and may *mention*, as information, that two materials are the same content in two formats
   ("M0012 is the PDF export of M0007 — cite the deck"). The command shows the classification,
   applies the teacher's corrections, and records the block with `classkit material apply` — **all
   or nothing**: every entry is checked (known id, not merged or removed, valid kind and unit ids,
   no unknown keys, no id twice) before any is recorded.
4. **Report** what the course actually covers and where it is thin. **(D-040)** The report
   states its scope — which units the ingested material reaches — and says "no material yet", not
   "thin", for the rest; the volume check and ordering problems apply only to what is covered. After
   the teacher has read it, `/ingest` writes it to **`materials/coverage.md`** through the write
   path, headed by its date and the material ids it covered. A later run replaces it only on the
   teacher's confirmation (the write path refuses and shows what is there), so notes the teacher
   added are never lost silently. It is a dated snapshot: `/plan-unit` reads it as input, not as
   truth.

**Matching** — one function (`reconcile`) shared by the pre-flight, the run, and the validator, so
the three never disagree about what is "not ingested". A known path with the same hash is
unchanged; with a new hash it is *changed* (the canonical source) or *detached* (a merged copy no
longer identical — it stands alone again as a new material). An unknown path whose hash a
material knows is *moved* (if that material's path with the hash is gone) or an *exact duplicate*
(added to its `sources`); whose hash a removed material had, is *restored* under the old id; else
*new*. Identical new files arrive as one material; its canonical path is the shallowest, then
shortest, then alphabetical. When a canonical source disappears, an identical copy takes its place;
if only non-identical copies remain, the material is marked removed and they stand alone. **A
private path is never marked removed or gone this way** (D-040): its missing source means "not
on this machine". The validator calls `reconcile` with private files excluded and private materials
not judged, so `materials_not_ingested` is the same on every clone.

**Same material in two formats is not detected, and nobody is asked** (D-040, reversing that part
of D-035). Only *exact* copies (same hash) are merged, silently. A deck and its PDF export stay two
materials: both are valid to cite, nothing breaks, and asking about it at every run cost more than
the problem it prevented — Avin's hand test produced 13 suspected pairs, all false. The one
preference is the agents': **when the same content exists as a deck and as a PDF, cite the deck**
(a slide is more precise, and the deck is what the teacher edits). If deduplication is ever needed —
most likely when an exporter bundles knowledge files — it is solved there, where it bites.

**Merging** is optional, never prompted (`material merge ID --into TARGET`) — the target keeps its canonical source and so its
anchors; the merged material's sources (and their hashes) join it; the merged record is marked
`merged_into` and its `.md` is left in place. A locator to the retired id is then an error that names
the target. Merge into the material whose anchors you want: the deck, not its PDF export.

**Hand edits are preserved.** A teacher may fix a bad extraction in `ingested/`. A material whose
source has not changed is never re-converted, so its edit is simply left alone. If the source *has*
changed and the file's hash no longer matches `ingested_hash`, re-ingest **does not regenerate it
silently** — it writes through the write path (§8.6) without `overwrite`, which refuses; the run
exits `3` (as `classkit write` does) and lists the refusals. **(D-040)** For each one it
shows **what replacing would change**: the differences between the current file and a fresh
extraction of the new source, grouped by anchor ("Slide 9: … → …"). It cannot say which differences
are the teacher's edit and which the source's change — only a hash of the old extraction is kept —
but it shows exactly what `--overwrite` would lose and gain, which is the decision being asked. The front
matter and the opening note are left out (they say where the text came from); at most ten anchors,
fourteen lines each, are shown, with a count of the rest. The
command shows the teacher the edit and asks, then re-runs with the answer: `--overwrite ID` (replace
the edit with a fresh extraction) or `--keep ID` (keep it; the changed source is marked as seen).
Until then the material stays outstanding (`materials_not_ingested`). Replacing ingest's *own*
unedited output passes `overwrite` — the hash proves nothing a teacher wrote is lost.

**What `material_locator_resolves` reads.** Locators are found by pattern (`M` + four digits, not
inside a longer word or URL path, optionally `#anchor`) in the fields listed in the validator's
`LOCATOR_FIELDS`: a guiding question's `answer[].ref`, a study path's `ref`, and an activity's
`materials`. The rule fails a locator
whose id is not in the manifest (or there is no manifest), was merged or removed, or names an
anchor that is not a heading of the material's `.md` — read as it is now, hand edits included —
or names any anchor of a material that has none (link, media, unsupported). A textbook-key
citation (`"CLRS ch.6"`) is not a locator and is not checked.

**Locators in prose (D-040).** `material_locator_in_text` (warn) applies the same check to
`M<NNNN>#anchor` found in the Markdown **bodies** of the course's own files — syllabus, units,
sessions, in-class, items, and `materials/coverage.md` — but not `LOG.md` (history: a locator to a
since-removed material is a true record) or `ingested/` (derived text). A warning, not an error,
though it names something that does not exist: front matter is data that tools act on, prose is read
by people and may be a dated snapshot that legitimately goes stale. Agents always write locators
**fully qualified** (`M0005#page-39`, never `#page-39`); the shorthand cannot be caught by code,
because `#section` is also an ordinary Markdown link. Only locators with an anchor are read in prose — a bare
`M0007` in a sentence may be anything — and text inside HTML comments (a template's instructions)
is skipped.

**Logging** (D-039). Ingest changes the course, so **every run that changes something is a log
entry** (§8.8) — including a run by hand, which nothing else would record. `classkit ingest` appends
one itself: `classkit ingest` as the title, what changed by material id (new, updated, moved,
removed, merged copies, kept edits), and `--why` (default "run by hand"). A run that changes nothing,
or only refuses, writes no entry. `/ingest` passes `--no-log` and logs each approved step itself with
`classkit log`, since it knows the why. (Unlike `validate`, which changes nothing and never logs.)

**A removed source** is marked in the manifest, never deleted: locators pointing at it must fail
validation visibly rather than disappear.

### 8.8 The course log (D-036)

`LOG.md` at the course root records **what changed in the course and why** — the meaning that
git's history of bytes does not carry. It covers the course only: materials, syllabus, units,
sessions, the hour, items. Never framework development.

Append-only. One entry per non-trivial change:

```markdown
## 2026-10-02 — /build-unit 3, step 1 approved
- **Changed:** U03-S01..S04 created (14 guiding questions)
- **Why:** first design of unit 3; teacher asked for fewer proof-heavy questions
- **Files:** units/03-heaps/sessions/01.md … 04.md
- **Plugin:** Class Kit 0.3.0
```

- **Every approved step of every command is an entry** — the log and the approval gates (§5.2) are
  the same moments. So is each ingest run.
- It is written by **`classkit log`**, not by each agent in its own style, so the format stays
  consistent and parseable:

  ```
  classkit log TITLE --changed TEXT --why TEXT [--file PATH]... [--date YYYY-MM-DD] [--course DIR]
  ```

  `TITLE` is the heading after the date — who or which command, and what happened
  (`"/build-unit 3, step 1 approved"`). `--changed` (what changed, by ID) and `--why` are
  required: an entry without a *why* is what git already records. Each field is one line (runs of
  whitespace, newlines included, collapse to a space); `Files` is comma-separated. The date
  defaults to today. `Plugin` is not an option: `classkit log` adds it — the plugin's display name
  and version, from its `plugin.json` — so the log records which version worked on the course
  (§8.10, Versions).
- **Append-only, structurally, through the write path.** `classkit log` adds entries with the write
  path's append mode (§8.6), which never rewrites existing bytes — so it cannot lose a teacher's
  text, including hand-written entries. If `LOG.md` does not exist it is created (header, then the
  entry) through `write()` (D-038).
- **`classkit scaffold course` starts the log**, create-only like everything scaffold writes, with
  a first entry listing the files that run created. On a course that predates the log, re-running
  scaffold creates it and says that everything else already existed. On a course that has a log, a
  re-run that creates anything (typically `.gitignore` on a course scaffolded before D-040) appends
  an entry naming what it created; one that creates nothing writes nothing.
- Parsing is tolerant: a hand-written heading with no date keeps its whole text as the title, and
  lines that are not a `Changed`/`Why`/`Files` field are kept as notes.
- **Agents read the recent entries before starting work**, so they know what was done last time and
  why — which is what makes year-to-year revision possible without re-deriving intent.
- The teacher may add entries by hand ("taught U03 — students found S02 too long").

### 8.9 Approval and the course's status (D-043)

A milestone the teacher reaches — "the syllabus is approved", later "unit 3 is built" — is a
teacher's act, so it is **recorded**, not derived. It is recorded **in the approved file itself**,
never in a separate progress file, which would duplicate state and drift (a deleted unit still
"built").

- **The record:** `approved: { date: <YYYY-MM-DD>, hash: <sha256 of the file without its own approved
  block> }` in the file's front matter. The hash is taken over the **parsed** front matter
  (canonical JSON, keys sorted, `approved` excluded) followed by the body — so a YAML comment, key
  order or quoting style is not an "edit", and a hand-written record may sit anywhere in any style.
  The body is hashed exactly. Today: `syllabus.md`; and `unit.md` (below).
- **A unit's states (D-046).** *not started* — on the syllabus's map, no directory yet;
  *drafted* — a directory, not yet approved; **planned** — the teacher approved its objectives
  (`/plan-unit`): `approved: {date, stage: planned, hash}` in `unit.md`, the hash over `unit.md`;
  **built** — the teacher approved the whole unit at the end of `/build-unit`: `stage: built` (called
  `designed` until D-050; a record with the old name is read as `built`, and `--stage designed` still works),
  the hash over **the whole unit** — `unit.md`, its sessions, its `in-class.md`, and its entry-quiz
  items (`assessments/items/U<NN>-I*.md` with `usage: in-class-quiz`), each file hashed as above and
  combined in a fixed order (unit.md, sessions by number, in-class.md, items by id), each named
  relative to the unit so renaming its directory's slug is not an edit — so editing any part shows
  "built, edited since". Recorded by **`classkit approve unit N --stage planned|built`**.
  **The stage is required** (D-047): a default "next stage" turned a second "approve unit 3" into
  *built* while the sessions were still placeholders. The chat picks the stage from where the
  unit stands (`classkit status`) and asks if unsure. **Review is not a state**: `/review-syllabus` and `/review-unit` are optional and logged. **Nothing
  is blocked by state**: `/build-unit 3` on a unit not yet planned asks whether to go on.
- **Three routes, one record.** The teacher approves at a command's gate ("approve"), in
  conversation ("approve the syllabus" — the chat runs it), or by hand. The first two run
  **`classkit approve syllabus`** (or **`classkit approve unit N`**), which writes the record through the write path (§8.6) and appends a
  course-log entry. The teacher's "approve" is the explicit confirmation, so it writes with
  `overwrite`; `classkit approve syllabus --diff` shows the change first and writes nothing. Only
  the record's lines change — the teacher's comments survive — and the result is re-parsed: if
  anything else would differ, nothing is written. Approving content already approved with the same
  hash records nothing. By hand, the teacher may write
  `approved: {date: 2026-10-05}` without a hash (a unit's: `{date: 2026-10-05, stage: planned}`).
- **Editing after approval is normal** — the syllabus keeps changing during the semester. Nothing
  is un-approved. The hash only lets the overview say **"approved 5 Oct — edited since"**; without
  a hash it says "approved 5 Oct (edits since cannot be tracked)". Approving again records a new
  date and hash.
- **Approved, not perfect.** Downstream work uses what the teacher approved, even if it is not fully
  consistent; `validate` reports inconsistencies and nothing waits on them. A command that finds the
  syllabus unapproved says so and asks whether to go on; it does not refuse.
- **`classkit status`** — read-only — assembles the overview from the records: the syllabus
  (approved / approved, edited since / draft), the unit map with each unit's state (not started /
  drafted / planned / built, or "edited since"), the materials
  (ingested, outstanding), and **what is still placeholder** (D-048) — derived from the
  scaffold's `TODO` markers, e.g. "U01: plan done, 4 sessions TODO; course.yaml: code not set". A
  placeholder is unfinished work, not a defect, so it is reported here and not by `validate`
  (consistency vs completeness, D-033, D-043). Every command shows it first (§5.2). It reads committed files only, so it
  gives the same answer on every clone (§2.2).

---

### 8.10 The plugin (D-049)

The framework reaches a teacher as the plugin `class-kit` (display name Class Kit), from the
marketplace `class-kit` (D-050; the plugin was `class-agent-kit` until then). This section is what the plugin must provide; the ledger
(`ROADMAP.md`, D-049) says what exists.

#### Layout

| Path in `plugin/` | What |
|---|---|
| `.claude-plugin/plugin.json` | name and **version**; the version changes only at a release |
| `commands/`, `agents/`, `skills/` | the teacher-facing layer (§2.1) |
| `rules/core.md` | the always-on rules, injected at session start (below) |
| `hooks/` | `hooks.json`, `bootstrap.sh`, `rules.sh` and their helpers |
| `bin/classkit` | the `classkit` command, on the Bash tool's path while the plugin is enabled |
| `src/classkit/`, `schemas/`, `templates/`, `methodologies/`, `defaults/` | the tooling and its data; `classkit` finds them beside its own source |
| `requirements.txt` | the Python dependencies |

The marketplace file, `.claude-plugin/marketplace.json`, is at the development repository's root and
lists the plugin by the relative path `./plugin`.

#### Session start

Two SessionStart hooks run at every start, after `/clear` and after compaction:

1. **`bootstrap.sh`** finds Python 3.10 or later (a candidate is run, not only looked up: on Windows
   `python3` may be the Store's placeholder) and makes sure the dependency venv exists in the plugin's
   data folder, `${CLAUDE_PLUGIN_DATA}`, kept across updates. It builds it once, under a lock, and
   publishes its path as `CLASSKIT_VENV` through `CLAUDE_ENV_FILE`. It never blocks a session: every
   path exits 0. When it cannot set up — no Python, or a failed install — it publishes
   `CLASSKIT_SETUP_PROBLEM` (`no-python`, `install-failed`), and `bin/classkit` then says what is
   wrong and what to do.
2. **`rules.sh`** looks for a course wherever `classkit` would (`course.yaml` in the project folder,
   or `course/course.yaml` there or above) and stays silent if there is none. Otherwise it injects
   `rules/core.md` — which must stay under Claude Code's 10,000-character limit for a hook's context —
   with at most one version note — the course log names a newer plugin than the one running; or
   else GitHub publishes a newer one; or else the marketplace's local copy offers another — so that
   Claude tells the teacher, offers the update and runs it only on their word; and a note when
   Python is missing. **The check of GitHub** (finding 18) runs when the plugin came from a GitHub
   marketplace: it reads that marketplace's `marketplace.json` and the plugin's `plugin.json` from
   `raw.githubusercontent.com` at the ref the marketplace was added with, at most once a day (the
   answer, a failure included, is kept in the plugin's data folder), with a 3-second limit and
   `curl` as a fallback. Offline, private, or with no data folder: no check, no note. Claude Code's
   own copy of the marketplace is not touched; `claude plugin update` refreshes it. **Cost:** a
   request to GitHub a day, up to 3 seconds at that session's start when the network is slow, and
   the question again at each new session until the teacher updates.

The rules are read only when a session starts: a course created during a session has none until the
next one, so whatever creates a course says so.

`bin/classkit` installs nothing: it runs `src/classkit` with the venv's Python. Prerequisites are
**Python 3.10 or later** and, on Windows, **Git for Windows** (the hooks are Bash scripts).

#### The course repository's settings

`classkit scaffold course` writes `.claude/settings.json` in the folder that holds `course/` (the one
Claude Code is opened in), create-only:

- `permissions.allow`: `classkit validate`, `status`, `doctor` and `ingest --preflight` (D-045).
- `env.CLAUDE_CODE_USE_POWERSHELL_TOOL = "0"`: on Windows Claude Code would otherwise run commands
  through PowerShell, which cannot run `bin/classkit`.
- `extraKnownMarketplaces.class-kit` (GitHub, `BGU-CSE/class-kit-plugin`, no `ref`: the course is
  not pinned to a version, D-049) and `enabledPlugins` `class-kit@class-kit`, so that a TA who opens
  the course is offered the plugin. The first session that brings it in runs none of its start-up
  hooks (finding 12): no rules until `/clear` or a new session.

#### Names

Commands are `/class-kit:<name>`, agents and skills `class-kit:<name>`. Everything a teacher or
Claude reads names them in full — prompts, templates, schema descriptions, `classkit` messages, the
teacher documents — and a command sends the plugin's agents by their full name
(`tests/test_plugin_names_in_full.py`; Phase 5). **This specification writes them short**
(`/plan-unit`): here a bare name always means the plugin's. Command names follow one verb scheme,
*plan*, *build*, *review* (D-050) — *plan* only where a *build* of the same thing follows, *export* for a file used outside the course (D-051); `/new-course`, `/ingest` and `/write-items` keep theirs. Prompts name the plugin's own
files through `${CLAUDE_PLUGIN_ROOT}` (which Claude Code fills in inside agent and skill text), never
by a path relative to the course repository, which has no `schemas/` or `defaults/`.

#### Versions

The plugin is installed once per computer, so a course is not held on one version (D-049, the cost
accepted). Therefore:

- changes stay **backward compatible**: a newer plugin reads every older course;
- **(target)** every release has a **changelog** entry, with what a teacher must do, if anything;
- the course records which plugin versions worked on it: every entry `classkit log` writes ends with
  `- **Plugin:** Class Kit 0.3.0` (§8.8). When the newest version in `LOG.md` is newer than the
  one running, the session-start note tells Claude to say so first, offer the update — refreshing the
  marketplace's local copy before updating, since it may be stale — and change nothing until the
  teacher has updated or said to go on; `classkit doctor` reports it as an action. A pre-release sorts
  before its release (`0.1.4-spike` < `0.1.4`). **Why the log, not a `course.yaml` field:**
  `course.yaml` and the `approved` blocks are validated with `additionalProperties: false`, so a field
  added there is a schema error for every older plugin — the very case the warning is for — and an
  agent told to fix what `validate` reports might delete it. A log line is read as a note by an older
  parser. **Cost:** the log grows by a line an entry, and a course logs nothing until its first
  command step, so a course last touched without one is not covered.

#### What a teacher may change

Everything a teacher changes lives in the course repository, which updates never touch:

| Change | Where |
|---|---|
| a rule's severity for the whole course | `course.yaml` `rules:` (§8.4) |
| one exception | `accepted:` in the file the finding is about (§8.4) |
| how long studying takes | `course.yaml` `time_constants:` (§8.3) |
| the teaching numbers | their own methodology, `course/methodologies/<name>.yaml`, read before the plugin's; one with a name the plugin ships is warned about (`methodology_replaces_framework`) |
| their own rules for Claude | `CLAUDE.md` in the repository |
| their own commands, agents, skills | `.claude/` in the repository |
| **(target, Phase 11)** one of the plugin's agents, replaced by their own | proposed: `course.yaml` `agents:` — plugin agent name → the teacher's agent |

**Replacing an agent (D-049, 8) — allowed; how is decided and built in Phase 11.** The proposal: a
plugin command that would send one of its agents first reads
`course.yaml` `agents:` and, if the agent is mapped, sends the teacher's instead. The command keeps
the procedure — gates, writing through `classkit write`, logging, the final `classkit validate` — so
invariant 5 and the validator hold whatever the replacement does. `classkit validate` checks the map:
a key that is not a plugin agent is an error; a value not found in the course's `.claude/agents/` is
a warning (it may be a user-level agent). `classkit status` lists the replacements. A teacher's own
agents need no permission: the plugin's are namespaced, so one cannot shadow them, and a plugin
command runs a teacher's agent only through `agents:`.

A change to the plugin itself goes to its repository as an issue or a pull request. Open (D-049):
course-local templates.

#### Evals

`claude plugin eval` runs a case in a sandbox that hides the plugin's data folder from Bash and does
not put the plugin's `bin/` on the path. An eval run therefore starts with the plugin's `bin/` on
`PATH`, and its cases set `EVAL_CLASSKIT_DATA` to a folder inside the plugin, where `bootstrap.sh`
then builds the venv. **(target)** An eval suite, run by hand with a cost ceiling; CI runs `pytest`
and `claude plugin validate --strict` on Windows, macOS and Linux.

### 8.11 The Home Session Companion (D-057)

A unit's **Home Session Companion** is the page students follow at home, session by session: under
each Guiding Question it teaches, what **teaches** it. It is built after the unit, by
`/class-kit:build-companion N`, never inside `/build-unit` — which only asks, at its end, whether the
teacher wants one.

**The content — `units/NN-slug/companion.md`** (`schemas/companion.schema.json`): `unit`, an optional
`title`, and `parts` — one per Guiding Question it teaches:

| Field | Notes |
|---|---|
| `goal` | the Guiding Question, one of the unit's (`companion_goal_reference`) |
| `items[]` | what teaches it, in order. `kind`: **`video`** (`src` — a link, or `media/NAME`; `source` — teacher, youtube, notebooklm, other; `pending: true` until it exists; `brief` — the NotebookLM source text; `questions[]`), **`text`** (`body`, a little Markdown), **`prompt`** (`text`, copied to the Companion Agent). Each with `minutes`, and optionally `title`, `language` |
| `questions[]` | on a video, checked on the page: `multiple-choice` (`choices` with one `correct: true`) or `numeric` (`answer`, `tolerance`), each with an `explanation`. **Practice, never an assessed item**: its key is readable in the page |
| `see_also[]` | `{ref, note, picture}` — where the book treats the question, with its `picture` (`src` as `media/NAME`, `title`, `alt`): the page shows the picture and the reference under it. A reference without one is not shown (`companion_book_reference`). Student-facing (`instructor_material_cited`) |
| `rests_on[]` | the locators a part's content rests on — the critic's to check, not shown |

It may carry `accepted:` and the teacher's `approved: {date, hash}` (`classkit approve companion N`),
like any course file. Its locators are checked with the sessions' (`material_locator_resolves`).

**The page — `classkit export-companion N`** writes `exports/companion/UNN/index.html` and the video
files it shows beside it, in `media/`; `--notebooklm` adds, for each video with a `brief`, its source
as Markdown and PDF (printed by Edge or Chrome). The page is one file with its style and script in it,
loading nothing from elsewhere but the videos it links to: one session at a time; light and dark,
starting from the student's system setting, their choice remembered; the videos' language when they
come in two; a YouTube video embedded (from a page opened as a file it is a link — YouTube refuses to
play there). A pending video is left out and reported, with each session's minutes and each video
file's real length. **It refuses, in code** (§1.1's exporter rule, D-040): a `see_also` to
instructor-only material, a video or picture outside `companion/media/`, a reference it cannot name.
`classkit add-media FILE` copies a video into `companion/media/` through the write path. A prompt
links to the Companion Agent when `agent_repo_url` is set; without it the page tells students to
paste it into any AI assistant, and `/build-companion` asks the teacher whether to keep prompts.

**The page** (2026-12-20). Each part opens with its Guiding Question, labelled; its blocks — *Watch*,
*Read*, *Ask an AI* — run down a line at its side; what goes further is optional, *Go further*: a text
or a prompt in the part's `more`, **never a bare book reference** (a prompt may name the book's
section, and link slides or figures in the students' public repository). A reference in `see_also` is
shown only under its `picture` (2026-12-29) — drawn for the page, or from a material that is not
private; `companion_book_reference` warns about a bare one. **No times are shown** — the items' minutes are the
teacher's, for the session's time check. The colours are the course's theme, `companion.theme`
(terracotta, the default, indigo, teal, violet, forest, burgundy, ocean or amber), each light and dark; it is where the page starts, and a student may pick
another, kept in their browser.

**One guiding question at a time** (2026-12-29). Two panes: at the left the question, which holds still,
with its *I can answer this question*; at the right what teaches it, which scrolls by, each block's sign
standing on a line, with *Back* and *Next* as arrows at the foot (*Next* takes the colour once the question is marked) and,
in a section of another colour, *Help us improve this page*: a rating for each block and a comment, said there to be anonymous (no name is asked or sent; a random id per browser is). Beside them the sessions, each opening and closing on its questions,
numbered stations on a line: a thin rail of numbers, wide with the titles under the pointer or by its
button. On a small screen, one column: the rail slides over the page, the session's line stands above
the question, and a bar at the foot keeps *Back* and *Next* always, and the question once it has scrolled away (opened, it shows the whole of it and its tick). The student marks
*I can answer this question*: its station fills, and the bar at the top counts the unit's questions; a
finished session says so. The place and the marks are kept in the student's browser only — nothing is
sent, and a mark is the student's own judgement, not a grade.

**Feedback — the contract.** A rating (`rating`, 1–5) for each block and a comment, together at the end of
each part, shown only when `course.yaml` `companion.api_url` is set. (The contract keeps `vote`, 1 or
-1, which the page no longer sends.) Each is one `POST` to
`<api_url>/v1/feedback`, body JSON sent as `text/plain` (so no preflight), fields `v` (1), `course`
(its code, else its title), `unit`, `session`, `goal`, `item` (the rated block, e.g. `U02-S01-G1-2` — empty
for a comment; optional), `kind` (`vote` / `rating` / `comment`), `value`,
`text`, `client` (a random id kept in the student's browser — not a person) and `at` (ISO time). The
contract is open: any server that accepts this will do; the plugin carries a ready one (below). The Companion Agent's logs are
stage 3, their content Q-047.

**The server — `classkit server`** (stage 3). `deploy` puts the plugin's own — `servers/cloudflare/`:
a Worker and a D1 database: every comment a row of its own, and one like and one rating per browser
(`client`), Guiding Question and block (`item`), a new one replacing the last (a table made before
blocks were rated gains `item` at the next deployment) — on the teacher's own free Cloudflare
account, through Cloudflare's `wrangler` (`npx --yes wrangler@4`, Node.js 22 or newer). The teacher
creates the account and signs `wrangler` in; the plugin handles no token. It keeps an existing
database, creates the table if missing, deploys the current Worker, then checks it, and prints what
`course.yaml` `companion` records: `api_url`, and `server` — the name, the database's id, the account,
the sites whose pages may send (`allowed_origins`; by default the students' repository's
`https://<owner>.github.io`; empty: any site — a filter for browsers, not against a forged request).
The code stays in the plugin; only those settings are the course's. `check URL` tests any server
against the contract — it sends test likes, course `classkit-check` — so a teacher's own server is
analysed before it is chosen. **`classkit feedback N`** is the teacher's view: the unit's likes,
ratings and comments read from the plugin's server with the teacher's own sign-in (`wrangler d1
execute --remote`), counted per Guiding Question and named by its words. The Worker still answers no
reading: nothing about the feedback is public.

**Publishing — `classkit publish-companion N`** (stage 3). The exported page goes into the students'
public repository (`companion.repo`) under `companion/unitN/`, mirrored (a file the export no longer
has is removed), and GitHub Pages serves it at `https://<owner>.github.io/<name>/companion/unitN/` (D-064).
Through GitHub's `gh`, signed in by the teacher, from a clone in `exports/site/`. **It refuses, in
code**: a clone that would enter the course's git, a private repository, one the teacher cannot push
to, a file over GitHub's 100 MB, and a repository that is not there unless `--create` (the teacher's
word). Never the NotebookLM sources. It turns on Pages when it is off, if the sign-in may.

**The flow** — `/class-kit:build-companion N`: (0) once per course, the students' repository, the
server — the plugin's own proposed, or the teacher's analysed with `server check` and recommended on —
and the agent's address; (0a) on the teacher's yes, `server deploy`, its settings recorded;
(1) the `companion-designer` drafts each part and proposes, per video, one of four ways — the teacher
records it, one on YouTube (found and opened by the `topic-researcher`), one the teacher has, or one
made in NotebookLM from a brief; (2) the videos are got, `companion.md` is written and validated;
(3) the page is exported, the `course-critic` reviews the companion, the teacher goes through it in a
browser; (4) the teacher approves; (5) on the teacher's word, asked each time, `publish-companion`.
The standard is the `designing-companion-pages` skill.

**Stages.** 1 — this section. 2 — interactive games, written as code for each one (the teacher's
choice over templates). 3 — the students' repository: the plugin builds the Companion Agent once per
course, as the course's public repository, and what the teacher publishes goes into it — the
companion pages (GitHub Pages from it), the homeworks and, if the teacher wants, the study sessions.
Only what is exported for students: never an answer or a key (HW-D35), never instructor or private
material (D-040), a session's locators turned into references a student can read. The repository is
made by the plugin with the teacher's GitHub sign-in, or by the teacher; push access either way;
every publication asked first. `site_url` and `agent_repo_url` then name one repository. The agent's
logs are stage 3 too (Q-047), and the server: the plugin proposes a Cloudflare one (a Worker and a
D1 database on the teacher's free account, deployed with the teacher's consent, asked first); a
teacher with another server describes it, and the plugin analyses it against the contract,
recommends, and works on the teacher's choice. **Built:** the server and the companion pages'
publication (above). The Companion Agent, the homeworks and the study guides: §8.12. **Not yet:** the
agent's logs.

### 8.12 The students' repository and the AI Mentor (D-058, D-060)

`course.yaml` `companion.repo` names one public repository per course, arranged by unit. What it holds, and from where:

| In the repository | From |
|---|---|
| `AI-mentor/mentor.md` | `course/mentor/mentor.md`, filled from `templates/mentor/mentor.md`; refused while a `{{` is in it |
| `AI-mentor/AGENTS.md`; `AI-mentor/CLAUDE.md` (`@AGENTS.md`) | made by code from `templates/mentor/entry.md`, with the mentor's name and the course's title |
| `syllabus.pdf` | `exports/students/syllabus.*` |
| `companion/unitN/` | `exports/companion/UNN/`, mirrored |
| `unitN/homework/HWNN/…`, `unitN/<anything else>` | the same path under `exports/students/` |
| `README.md`, `unitN/README.md` | indexes, generated between `<!-- class-kit:start -->` and `<!-- class-kit:end -->`; the rest is the teacher's, and what it already does (names `AGENTS.md`, links the units) is not done again. A unit's has its files, a teacher's own included, and its Guiding Questions with their IDs |
| `companion/index.html` | the site's home page (D-061, D-064), generated whole by `students_home.py` with the companion's style and theme; one without the plugin's `generator` mark is the teacher's, until `--replace companion/index.html` |
| the description in `README.md` and the home page | `course/students/about.md`, from `templates/students/about.md`: before `<!-- units -->`, and after it; missing or unfilled, what `course.yaml` knows |
| `AI-mentor/materials.md` | generated whole: what is published, for the mentor |
| `AI-mentor/.class-kit.json` | the paths the plugin wrote, each with its digest |

**What is not the plugin's is not touched.** A path not in the record, or whose content is no longer the recorded one, is
a *conflict* when an item would replace it: the item is left out and named, until `--replace ID`. Nothing is
removed but the plugin's own files: in a companion's folder, and the mentor's of an earlier version (D-062). The folders of the earlier layout are named, not moved.

`classkit students list` compares and prints: new, changed, removed, conflicts, refused, notes (a page older than
its source or not approved; no syllabus), and the plan's number — a digest of every file it would write or remove.
`classkit students push --plan <number>` does exactly that plan, or refuses; `--only <ids>` narrows both; `--create`
makes a missing repository. `classkit students preview` writes the same into `exports/students-preview/`, with no GitHub.

**The prompt protocol.** `companion_export.home_session_prompt` writes `Home session <Guiding Question ID>`, the Guiding
Question, then the companion's own words; the mentor's template says how to read it. An ID that is missing or wrong is
no error: the mentor goes by the question.

**Source and page.** An exported page carries `<meta name="class-kit-source">`, the digest of `companion.md` and the unit's
sessions without their approval records. It says that a page is old; it does not judge whether two texts agree:
that is the critic's work, and the teacher's.

## 9. Known weaknesses and open risks

Honest list, kept current.

- **"The same answer on every clone" holds only between clones with the same plugin version**
  (D-049). The plugin is installed per computer, not pinned per course, so a teacher and a TA can run
  different versions against one course. The version warning makes it visible; it does not prevent it.

- **Parts of this document are specified, not built.** `schemas/`, `src/classkit/` and several agents
  still implement the earlier model; the ledger says exactly which (§1.2). Deliberate and temporary,
  and the most likely thing to mislead.
- **Nobody but the critic checks that study times are honest.** The 25-minute guarantee rides on one
  teacher-approved `est_minutes` per question. Code verifies the arithmetic; only `course-critic` can
  judge whether a number is plausible. It has the time constants as an advisory yardstick (D-025), so
  it is not pure guesswork — but those constants are placeholders (Q-005), so calibration is rough.
  Fallback on record: drop the yardstick and rely on pure judgment.
- **The lecture-reversion guarantee is now a budget, not an absolute.** It used to be "every activity
  references a guiding question, no exceptions". Real hours contain legitimate unmapped activities, so
  D-028 replaced the absolute with a per-hour cap on unmapped time. That is more honest, but it moves
  the guarantee from a bright line to a number someone chose — and since D-031e that number is
  overridable per course, so a teacher can raise it to the full hour and switch the protection off
  entirely. That is deliberate (a course repo is sovereign, D-014) and it means the guarantee is a
  *default*, not something the framework can insist on.
- **The two headline guarantees are advisory.** Since D-037 a class hour drifting into a lecture, or
  a session over its budget, produces a warning, not a failure. The design relies on the teacher
  reading warnings; one who ignores them gets none of the protection §3.3 promises.
- **Some locators cannot be verified.** `material_locator_resolves` proves a slide or page exists,
  not that the answer is on it; and video timestamps and un-ingested textbook citations cannot be
  checked at all. Invariant 7 becomes *partly* mechanical — the critic still owns the rest.
- **"No Write/Edit" is only as strong as Bash.** An agent with `Bash` but no `Write`/`Edit` can still
  write a file; only its prompt forbids it. `material-classifier` therefore has no `Bash` either
  (D-039) — it returns, and the command records. The agents that still have `Bash` are reviewed as
  each is rewritten (G-4 carry-over). The orchestrating session itself has every tool; invariant 5
  is a guarantee of the write path, not a sandbox.
- **Keeping a private book's text out of git rests partly on agents** (D-042). Code writes only an
  index; an agent that reads the full text could still copy it into a committed file. The rule is a
  prompt; `doctor` catches verbatim runs of 12+ words, on a machine with the full text, when run —
  not paraphrase, and not between runs.
- **A course with private material is not self-contained** (D-040). Another clone has the index
  but not the book: agents there can cite and validate it, not read it. A new private file is not
  reported by `validate` (which ignores `private/`, to stay the same on every machine) — only by
  `classkit doctor` and the pre-flight. And a file committed before it was moved into `private/`
  stays in git history; the framework detects it, the teacher cleans it.
- **`materials_not_ingested` hashes every source file on every `validate`.** Correct and simple, and
  fast for a typical course; a course with gigabytes of video in `source/` will feel it.
- **Extraction quality varies.** Slides that are mostly images or diagrams extract to little text, and
  scanned PDFs to none. The teacher can fix a bad extraction by hand (it is preserved), but an agent
  reading a poor extraction will under-rate that material.
- **The agent layer has never been run on a real course.** Every prompt in `.claude/` is untested
  against real materials. Expect substantial revision after the first unit.
- **The pluggable-methodology claim is unverified.** D-011 says another methodology works without code
  changes; nobody has written one. Anything that must change in `src/` to accommodate a second
  methodology is a bug against invariant 3.
- **Exam confidentiality is unresolved** — Assessment phase (Q-002, Q-022).
