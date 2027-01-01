# Decision log

Newest decisions appended at the bottom. Status: `locked` | `provisional` | `superseded`.

---

## D-001 — Content language: English
**Date:** 2026-08-18 · **Status:** locked (for now)

All framework and course content in English. Hebrew/RTL and bilingual support are explicitly
deferred, not rejected.

**Why:** Simplifies the toolchain (slides, question export, templates) for the first phases.

**Consequence:** Avoid baking in LTR-only assumptions where it's cheap not to — e.g. don't
hardcode text direction in templates. Revisit before any Hebrew-language course joins the project.

---

## D-002 — Hard separation between framework and course content
**Date:** 2026-08-18 · **Status:** locked · **Priority: this is a load-bearing constraint**

The framework (agents, skills, schemas, templates, tooling) and any individual teacher's
course content must live in cleanly separated trees, so that:

- multiple teachers can run their own courses on the same framework;
- a teacher can pull framework updates without touching their content;
- a teacher can improve an agent and contribute it back without dragging their course along;
- no course's materials leak into the framework repo.

**Why:** Joint project. Avin's pilot is *Intro to Data Structures and Algorithms*, but other
teachers will bring their own courses during the build and will want to update agents.

**Consequence / open design point:** the exact mechanism is still open — candidates are
(a) framework repo + course repo, course as consumer; (b) one repo, `framework/` vs `course/`
top-level split with a documented contract; (c) framework as a git submodule inside a course repo.
See Q-001. Whatever we pick, the rule is: **nothing under the framework tree may name a specific
course, and nothing under a course tree may be required for the framework to function.**

---

## D-003 — Claude Code native, for now
**Date:** 2026-08-18 · **Status:** locked (for now)

Agents/skills/commands implemented as Claude Code primitives (`.claude/agents/`,
`.claude/skills/`, `.claude/commands/`). Not a standalone CLI or app.

**Why:** Fastest iteration. Extraction into a portable CLI stays possible later.

**Consequence:** Keep pedagogical logic in data files and skill instructions rather than in
Claude Code-specific plumbing, so the extraction path stays open.

---

## D-004 — Moodle integration deferred
**Date:** 2026-08-18 · **Status:** locked

Moodle synchronization is a later phase. Not designed or built now.

**Consequence:** Don't shape the question-bank schema *around* Moodle, but do keep items
atomic and well-tagged so a Moodle/GIFT/QTI exporter is a straightforward later addition.

---

## D-005 — Google Gem as the student-facing AI artifact
**Date:** 2026-08-18 · **Status:** locked

Export target is a Google Gemini Gem (instructions + knowledge files), per class and/or per unit.

**Why:** Students have free access to Gemini.

**Consequence:** Gem export needs a bundle format: a generated instruction prompt plus a
curated set of knowledge files, scoped to a course or a single unit.

---

## D-006 — Slides: PPTX, and deliberately few
**Date:** 2026-08-18 · **Status:** locked

Slide output is PPTX for now. Explicit design intent: **the 1-hour in-class session should not
be slide-heavy.**

**Consequence:** The session template should treat slides as an optional, minimal supporting
asset — not the backbone of the hour. Whatever generates slides should make it easy to produce
few, and awkward to produce many.

---

## D-007 — Learning objectives are the spine
**Date:** 2026-08-18 · **Status:** provisional (proposed, pending confirmation)

Every artifact — prework item, session activity, quiz question, homework task, exam item —
carries an explicit objective reference in its front matter. Course-level outcomes (CLO) and
unit-level objectives (ULO) are first-class, addressable entities.

**Why:** Makes coverage auditable, makes the flip transform checkable (each objective needs a
home-side acquisition slot *and* a class-side application slot), and makes content reusable
across semesters and teachers.

---

## D-008 — Temporary build log at `_devlog/`
**Date:** 2026-08-18 · **Status:** locked

This folder. Tracks progress and carries context across sessions and agents. Deleted before
first release.

---

## D-009 — Two repos, with shared git history (resolves Q-001)
**Date:** 2026-08-18 · **Status:** locked

**Model:** one framework repo (this one) + one repo per course. A course repo is created by
**cloning the framework repo and repointing `origin`** to a new, private course repo — keeping
the framework as a second remote named `framework`.

```bash
git clone https://github.com/<you>/class-framework.git <course-dir>
cd <course-dir>
git remote rename origin framework
git remote add origin https://github.com/<you>/<course-repo>.git    # private
git push -u origin main

git fetch framework && git merge framework/main   # pull framework updates
git push framework HEAD:<branch>                  # contribute a fix back → PR
```

**Why shared history rather than a GitHub template repo:** a template gives a clean copy with
no common ancestor, which forces manual re-application of every framework update — the exact
cost we're trying to avoid. A fork has shared history but GitHub permits only one fork per
account per repo, which breaks on the second course. Clone-and-repoint has neither limitation.

**Consequences — these are binding on the Phase 0 layout:**

1. **Course repos add, never edit.** Adding a new file under `.claude/agents/` (or anywhere in
   the framework tree) is merge-conflict-free. *Editing* a framework-owned file in a course repo
   guarantees a conflict on every subsequent pull and strands the improvement in one course.
   Framework changes are made as framework commits and pulled down.
2. **The framework must never ship files into the course content tree.** If `course/` contains
   framework-supplied files, every template update collides with teacher content. Templates live
   under the framework tree and are **copied** into `course/` by a scaffold command. In the
   framework repo, `course/` is a skeleton only.
3. **Framework and course trees must be file-disjoint.** This is what makes `git merge
   framework/main` clean. It is now a testable property — the validator should check it.
4. **Course repos are private** (exam confidentiality, Q-002 — partially addressed).
5. Avin's original plan (duplicate, then manually copy agent changes back) is superseded by the
   push-a-branch flow above; the manual path remains available as a fallback.

---

## D-010 — Flipped-class time model and the default study-session methodology
**Date:** 2026-08-18 · **Status:** locked (for Avin's course; see D-011 for other teachers)

A week/unit is **3 academic hours = 150 min** (a university "hour" is 50 min):

```
Week / Unit = 150 min
├── AT HOME  100 min = 2 × 50
│   └── 4 × Study Session, ~25 min each
│       └── 3–5 Study Goals per session, EACH PHRASED AS A QUESTION
│           the student is expected to be able to answer
│           └── student picks their own path: class Gem, video,
│               textbook chapter, article, exercise …
└── IN CLASS  ~50 min (confirm — Q-009): short quiz, discussion,
    critical thinking, worked examples, small-group work
```

**The guiding question is the atomic addressable unit — it supersedes abstract objectives as the
spine (refines D-007).** A question is student-facing, directly assessable, and unambiguous about
what "done" means, in a way that "the student can explain amortized analysis" is not. Everything
else — quiz items, class activities, homework, Gem instructions — references question IDs.

**Consequences:**

1. **The question is the join key between home and class.** ~12–20 guiding questions per week.
   The entry quiz samples them; the discussion agenda is built from the ones students missed;
   group work extends one. The "class hour must not re-lecture the prework" property becomes a
   validator rule: *every in-class activity must reference ≥1 guiding question from that week.*
2. **Resources attach to questions, not sessions.** Each question carries *candidate* paths
   (book+pages, video, Gem prompt, exercise), typed and time-estimated, none mandatory —
   the student's path is their own choice.
3. **Validator rule:** every study session must have ≥1 *complete* path covering all its
   questions within 25 min. Otherwise the "2 hours at home" budget is fiction.
4. **The Gem becomes load-bearing, not an export nicety** (upgrades D-005). If "ask the class
   chatbot" is a first-class study path, the Gem must know that week's guiding questions and be
   instructed to tutor *toward* them rather than answer them outright. Argues for per-unit Gems
   and moves Gem-building earlier in the roadmap.
5. **Terminology, to be used consistently by all agents:** *study session* (the ~25-min at-home
   unit, formerly "topic"), *guiding question* (a study goal), *assessment item* (a quiz/exam
   question). "Topic" and bare "question" are ambiguous — avoid both.

---

## D-011 — The study-session methodology is a pluggable strategy
**Date:** 2026-08-18 · **Status:** locked

D-010 describes **Avin's default methodology**, not the framework's only one. Other teachers will
want different pedagogies, supplied as their own designer agents. The framework therefore defines
a **contract**; `question-driven-25` is the default implementation.

Declared per-course in config, so switching methodology is a config change plus a re-run, not a fork.

**The hard part is the output schema, not the plugin mechanism.** Downstream agents (in-class
session planner, assessment writer, Gem builder) must consume the designer's *output*, never its
methodology. Too tailored to questions and no other pedagogy fits; too generic and downstream
agents can do nothing useful. Proposed shape:

```
StudySession
  duration_minutes: 25
  items[]:                    # 3–5, for question-driven
    id: stable — referenced by quizzes, class activities, Gem
    type: question | task | reading | exercise
    prompt: "<guiding question, or task statement>"
    paths[]: { kind, ref, est_minutes }
```

`question-driven-25` emits `type: question`, 3–5 per session, 4 sessions per unit. Another
methodology emits a different mix. Downstream agents key off `items[]` generically and may
specialize on `type`.

**Consequence:** no downstream agent may hardcode "4 sessions", "25 minutes", or "3–5 questions".
Those are methodology parameters, read from config.

---

## D-012 — Canonical course model and glossary (resolves Q-009, Q-010, Q-011)
**Date:** 2026-08-20 · **Status:** locked

**This is the vocabulary. All agents, schemas, directory names, and docs use these terms and no
synonyms.** Ambiguous words to avoid: "topic" (previously meant both a subtopic and the 25-min
home unit) and bare "question" (meant both a study goal and a quiz item).

```
Semester = 12 or 13 Units          (count is per-course config)
└── Unit — one week's subject, 150 min total
    ├── Unit Objectives — 2–4, abstract layer
    │     for syllabus text, accreditation, cross-unit prerequisites.
    │     Guiding Questions map up to these. NOT the working layer.
    ├── HOME STUDY — 100 min = 2 × 50
    │   └── 4 × Study Session, ~25 min, together covering the subject
    │       └── Session Goals — 3–5 Guiding Questions
    │           (default methodology; other item types allowed, D-011)
    │           └── Study Paths — candidate routes to the answer:
    │               class Gem, video, textbook chapter, article, exercise.
    │               Typed, time-estimated, none mandatory — the student chooses.
    └── IN-CLASS SESSION — default 50 min. Also called the Lesson Plan.
        └── built from Activities — quiz, discussion, critical thinking,
            worked example, small-group work, synthesis.
            Each Activity references ≥1 Guiding Question from that Unit.
```

**Resolutions folded in:**
- **Q-009 → in-class session is 50 min**, matching the 50-min academic hour. Week = 100 home + 50
  class = 150 min.
- **Q-010 → the in-class session is per Unit**, not per Study Session. One weekly meeting covering
  all four of that week's study sessions. (The original brief's "each topic, a Lesson Plan" would
  have implied four lesson plans per week with no time to deliver them.)
- **Q-011 → yes, keep Unit Objectives** as a thin abstract layer above the Guiding Questions.
  Guiding Questions remain the working, addressable layer that quizzes, activities, homework, and
  the Gem all reference.

**Glossary — canonical terms:**

| Term | Meaning |
|---|---|
| **Unit** | One week's subject. 12–13 per semester. The top-level content container. |
| **Unit Objective** | Abstract, teacher-facing goal. 2–4 per unit. |
| **Study Session** | ~25-min at-home unit. 4 per Unit. |
| **Guiding Question** | A session goal phrased as a question the student should be able to answer. 3–5 per session. **The atomic addressable unit.** |
| **Study Path** | A candidate route to answering a Guiding Question (Gem / video / textbook / exercise), typed and time-estimated. |
| **In-Class Session** | The weekly 50-min meeting. Synonym: **Lesson Plan**. One per Unit. |
| **Activity** | A component of an In-Class Session (quiz, discussion, worked example, group work). Has a duration; references ≥1 Guiding Question. |
| **Assessment Item** | A single quiz/homework/exam question. Never called just "question". |

---

## D-013 — Repo home and license (resolves Q-012, Q-013)
**Date:** 2026-08-20 · **Status:** locked

- **Host:** GitHub, personal account **`chenavin`**. Repo name `class-framework`.
- **Visibility:** *see Q-016* — "private git account" was ambiguous between "personal account" and
  "private repo". Defaulting to **private** until confirmed; private→public is trivial later,
  public→private does not un-distribute what was already cloned.
- **License:** **MIT.**

**Consequence:** if the repo is private, every collaborating teacher needs explicit read access
before they can run the clone-and-repoint flow in D-009.

---

## D-014 — Governance: protected framework, sovereign course repos (resolves Q-007, amends D-009)
**Date:** 2026-08-20 · **Status:** locked

Two separate things, previously conflated:

**Governance (decided).** The `class-framework` repo is **permission-controlled** — only
designated developers may push, including edits. Outside contributions arrive as pull requests.
Course repos are **sovereign**: once a teacher duplicates the framework into their own repo, they
may do whatever they like with it, including editing framework files in place.

**Merge hygiene (amends D-009 rule 1) — REMAINS OPEN, see Q-007.** Avin: *"I'm not sure yet how
exactly the framework update should work after a teacher did some edits or additions. Let's leave
it open for now."* The **interim rule**, which is what the docs currently state:

> A teacher who wants future framework updates cannot edit framework files.

"Course repos add, never edit" is therefore **demoted from a binding rule to documented guidance**,
because course repos are sovereign and the framework cannot enforce anything there. The trade-off
is stated honestly in the teacher-facing docs:

> Editing a framework file in place is allowed and sometimes right. The cost is that
> `git merge framework/main` will conflict on exactly those files. If you want painless framework
> updates, add new files instead of editing existing ones. If you never intend to pull framework
> updates, edit freely.

D-009 rule 3 (file-disjointness) survives, and is now *structural* rather than policed — see D-015.

---

## D-015 — No example course; the framework tree contains no course content at all (resolves Q-014)
**Date:** 2026-08-20 · **Status:** locked

The framework repo ships **no example course**. Avin and the other developers will test against
their own real courses in their own course repos.

**Consequence — a welcome simplification:** combined with D-009 rule 2 (the framework never ships
files into the course tree), the framework repo needs **no `course/` directory at all**, not even
an empty skeleton. The course tree is created entirely by the scaffold command in the course repo.
File-disjointness (D-009 rule 3) becomes structurally guaranteed instead of something the validator
has to check.

**Consequence — a real cost, flagged:** with no fixture in the repo, there is nothing for CI to run
the validator and agents against. A framework change can break every course and nobody learns until
they pull. Mitigation proposed in Q-017: ship *schema test fixtures* (a handful of tiny valid and
deliberately-invalid YAML files as unit-test data) rather than an example course — test data, not a
course, so it doesn't conflict with this decision.

**Resolved in Session 6 — better than the proposal:** `tests/test_course_lifecycle.py` builds a
throwaway course in `tmp_path` **using the scaffold itself**, asserts it validates clean, then
mutates it to prove each rule fires. No fixture files, no example course, and it additionally tests
the templates: if a template drifts out of line with a schema or methodology, a fresh scaffold stops
validating clean and CI fails. Q-017 closed.

---

## D-016 — Scaffold: four granularities, create-only (resolves Q-008)
**Date:** 2026-08-20 · **Status:** locked

`classkit scaffold` supports **course / unit / session / item**, and is **create-only — it never
overwrites**. Re-running it produces whatever files are missing, leaves everything that exists
untouched, and reports what it skipped.

**Why create-only:** the teacher will re-run `scaffold unit 5` months later, after hand-editing
unit 5, because the framework added a template field. Overwriting would destroy their work;
attempting a merge is complexity nobody asked for. Create-only makes re-running safe at any time,
which is the property that matters.

Enforced in code by routing every write through `scaffold.write_new()`, and in
`tests/test_course_lifecycle.py::test_scaffold_never_overwrites`.

---

## D-017 — Implementation language and authoring format (resolves Q-018, Q-019)
**Date:** 2026-08-20 · **Status:** locked

- **Tooling: Python** (≥3.10), packaged as **`classkit`** under `src/`, deps PyYAML + jsonschema,
  installed with `pip install -e .`. Chosen mainly because `python-pptx` is the realistic route to
  the PPTX requirement (D-006), and YAML/JSON-Schema tooling is mature.
- **Authoring format: Markdown with YAML front matter** for anything containing prose a teacher
  edits (units, study sessions, in-class sessions, assessment items); **pure YAML** for pure
  configuration (`course.yaml`, methodologies, time constants).

The validator degrades gracefully if `jsonschema` is missing — semantic rules still run, and it
warns that the schema layer was skipped.

---

## D-018 — Code verifies, agents judge
**Date:** 2026-08-25 · **Status:** locked (for `validate`; `scaffold` is Q-021)

The division of labour between the Python tooling and the agent layer, written down because it had
never been recorded and Avin reasonably asked why the Python exists at all.

**Code does verification** — things that must be exhaustive, deterministic, arithmetic, and cheap:

- **Exhaustive cross-referencing.** A 13-unit course is 79 Markdown files with 221 guiding-question
  ID references that must all resolve. An agent re-reading all of them burns context and misses
  references in the middle of long lists — and you cannot tell which ones it missed.
- **Arithmetic.** Fastest-path sums per session against the budget; activity durations against the
  hour. Hundreds of small sums per course. Models approximate, and an approximate feasibility check
  is precisely the failure the check exists to prevent.
- **Testability.** 14 tests prove each rule fires when its defect is present. You cannot unit-test a
  prompt this way, and a rule that silently stops firing is worse than no rule because it
  manufactures confidence.
- **Independence.** The agent that designed a unit must not be the one certifying it; self-review is
  systematically generous and the bias is invisible from the inside.
- **Cost.** Full validation takes 0.09s and no tokens, so it can run after every edit. A check
  nobody runs is not a check.

**Agents do judgment** — things code cannot attempt: whether a guiding question is a topic label in
disguise, whether an activity would still work if nobody did the prework, whether 8 minutes is
honest for 8 pages of proofs. This is why `course-critic` exists and why it is explicitly told not
to repeat what the validator already does.

**The premise this serves:** a course managed like a software project. What makes it one, rather
than a well-organised folder of Markdown, is that something can *fail* — reproducibly, and with a
reason. Remove the validator and you keep a good content model and useful agents, but you lose the
ability to *know* the course holds together as distinct from believing it after something said so.

---

## D-019 — Every Guiding Question carries an `answer`: precise references to where the answer lives
**Date:** 2026-08-27 · **Status:** locked (design) · **implementation pending** (schema, validator,
templates, agents)

The atomic unit stored the *question* (`prompt`) and *routes to learn it* (`paths`) but nothing
recording what answering it looks like. That is a real hole: the guiding-questions skill demands a
question be "answerable and checkable" with "a real answer", the Gem's `tutoring_stance: socratic`
promises to "tutor toward the answer", and the assessment writer needs a ground truth — yet the
answer was written nowhere. The only check on "did the student get it" was the in-class entry quiz,
a separate artifact by a different agent.

**Decision.** Add an `answer` field to each goal: a list of **precise references to where the
correct answer is found**, not the answer in prose.

- Not prose, by design. A written answer would put course content in the repo (against D-002),
  invite the fabrication invariant 7 forbids, and drift from the source. A locator stays checkable
  and content-free. Avin's framing: *"a reference to where the answer can be found — a subsection in
  the textbook, a slide, a Wikipedia page, a video."*
- **Separate field, not a flag on a path** (Avin chose this for clarity). `paths` are *optional*
  learning routes, coarse and time-budgeted, one of which the student picks; `answer` is the
  *authoritative* location of the correct answer, precise (slide 18, §2.3.1, a timestamp), with **no
  time estimate**. They may point at the same resource at different granularity, but answer
  different questions: "how do I get there / how long" vs. "where is the correct answer, exactly".
- **Shape:** each entry is `{ kind, ref, note? }`. `kind` ∈ `textbook | slide | video | article |
  web | other` — `slide` added (teachers have decks), `gem`/`exercise` dropped (an answer is
  *located*, not tutored or practiced).
- **Required, ≥1 per goal.** New validator rule `answer_reference_present` (severity `error`). A
  guiding question with no locatable answer signals the question or the materials are thin — exactly
  what we want to fail loudly.

**Consequence.** Three downstream consumers gain a shared ground truth: the **gem-builder** tutors
toward it, the **assessment-writer** uses it as the correct-answer / rubric basis, the
**course-critic** checks it is precise and reachable. Whether the answer's location is *reachable
from at least one study path* (answer on slide 18 but no path covers those slides — the skill's
"unanswerable-from-its-own-paths" failure mode) stays a **critic-level judgment**, not a code rule,
because locators are free text.

**Not changed:** the name "Guiding Question" was reconsidered this session (it undersells that
knowing the answer is *mandatory* after the session) and deliberately **kept** — reaffirming D-012.

**Amended by D-020:** the time budget now lives on the question (`est_minutes`), not on study paths,
and study paths move to the session. D-019's core (the `answer` field, untimed pointers) stands.

**Open item resolved by D-023:** the escape for a question with no single locator is an explicit
`defer_to_class: true`, not a fabricated reference.

---

## D-020 — Study Path is a per-session optional pool; the 25-min budget rides on per-question study time
**Date:** 2026-08-28 · **Status:** locked (design) · **implementation pending** · resolves Q-023,
narrows Q-024, amends D-019

The original Study Path bundled three jobs: student agency (choose your route), feasibility
arithmetic (timed per-question routes summed against 25 min — the "two hours at home isn't fiction"
guarantee), and the Gem as a first-class route. Once D-019 gave every question an authoritative
`answer`, the "provide a way to reach the answer" job became redundant, and the three jobs came
apart. Avin's reshape: a study path should be *additional* resources, listed *per session* (not per
question), optional and non-exhaustive — students may bring their own (another AI, another video) —
and is teacher-facing for now (an inventory of what students can access), possibly published later.

**Decisions.**

- **The feasibility budget moves from paths onto the questions (option "a").** Each guiding question
  carries `est_minutes` — a single, teacher-approved approximate study time. The session check is
  `sum(goal.est_minutes) + overhead ≤ session_minutes`. Avin: *"an approximate time for studying it
  … approved by the teacher … to ensure the study session is about 25 min"* — and explicitly an
  approximation (students vary), so the check should carry a tolerance, not a hard cliff.
- **`est_minutes` lives on the goal, not on the answer references.** So D-019's answer refs stay pure
  untimed pointers; no conflict. The number is the teacher's estimate for studying the question, not
  a parse of the answer locator.
- **`paths` moves to the Study Session** (a sibling of `goals`), and is an open, optional,
  non-exhaustive pool of alternative resources for the session as a whole. **Not tagged to individual
  questions** (Avin confirmed session-level, not per-question). **Not time-summed** — nothing about
  the budget depends on it. Recommended ≥1 (soft), since the `answer` already guarantees a source.

**Consequences.**

- **Q-023 resolved** (path is a per-session pool; feasibility rides on per-question time).
- **Q-024 narrows sharply.** The core 25-min guarantee no longer needs derived reading-rate
  constants — it is one teacher-approved number per question. `defaults/time-constants.yaml` stops
  being load-bearing for the guarantee (it may still help agents *propose* an `est_minutes`, and
  paths may optionally carry a rough time to help students choose, but nothing sums those).
- **Schema/validator changes deferred** (design-draft phase): move `paths` to session scope; add
  required `est_minutes` to each goal; rewrite `session_path_feasibility` to sum `goal.est_minutes`;
  rename methodology `study_paths.min_paths_per_goal` → a per-session minimum (soft).

---

## D-021 — The Syllabus is the course-level top layer (Bologna-style); Course Outcomes close the coverage chain
**Date:** 2026-08-28 · **Status:** locked (design) · **implementation pending** · resolves Q-025

The framework had no layer above Unit Objectives, so "do the units *together* deliver what the course
promised?" was unanswerable and uncheckable (Q-025). Avin: the top layer of a class should be its
**syllabus**, defaulting to a **Bologna-style** descriptor.

**Decisions.**

- **Two artifacts, no `course.md`.** The syllabus is `syllabus/syllabus.md` — an authored document
  (YAML front matter + prose body), edited exactly like `unit.md`: scaffold writes the skeleton once
  into the already-reserved `syllabus/` slot (see `scaffold.py` `COURSE_DIRECTORIES`) and never
  overwrites. `course.yaml` stays the machine *wiring* (code, methodology, unit count, textbooks).
  It is not YAML-only config because a syllabus is a *document* (prose aim + structured data), which
  is what the front-matter-plus-body `.md` format is for.
- **Bologna-style default front matter, kept generic:** `goal`; `outcomes` — **Course Outcomes**,
  id `CO1…`, `statement`, optional `bloom`; `workload` — `credits`, `credit_system` (ECTS is *one*
  instantiation, not hardcoded — invariant 2), optional `total_hours`; `prerequisites`; and a
  reserved `assessment` block (the grading scheme — its details deferred to **Q-026**).
- **No duplication.** Identity fields (title, code, language, instructors, textbooks) stay in
  `course.yaml`; the *rendered* syllabus pulls them in, plus a **unit overview stitched live from the
  `unit.md` files** — so the overview is generated at render time and cannot drift. The stored
  `syllabus.md` holds only genuinely course-level content.
- **Source vs. view.** `syllabus.md` is edited, never auto-generated. The full published syllabus (for
  students / accreditation) is a generated *view* combining it with the live units.

**The coverage rule this unlocks (the point of Q-025).** Unit Objectives gain an `outcomes: [CO1…]`
reference. Two-way checks, mirroring the objective↔question checks one level up: `outcome_coverage`
(no orphan Course Outcome) and `objective_maps_to_outcome` (no orphan objective). This touches
`unit.schema.json`.

**Bonus.** `workload.total_hours` enables a later *course-scope* workload check — the sum of all
home-study `est_minutes` + in-class + homework against the declared workload, the course-level twin
of the 25-minute session check.

**Consequences / implementation pending** (design-draft phase — no code this session): a new
`syllabus.schema.json`; a Bologna-default `templates/course/syllabus.md`; scaffold writing it into
`syllabus/`; the `outcomes` field on `unit.schema.json` objectives; the two coverage rules; the `CO`
id convention added to `CLAUDE.md`; `curriculum-architect` set to author the syllabus. **Resolves
Q-025;** grading-scheme details stay open under **Q-026**.

---

## D-022 — Design and build in vertical slices; Core first
**Date:** 2026-08-28 · **Status:** locked (process/roadmap) · no ledger row (organizes artifacts,
adds none)

Avin reshaped the plan: rather than finish the whole design draft before any implementation, we run
**design → implement → test → update one coherent slice at a time.** Each slice is completed end to
end before the next is designed, so we reach the implement-and-test loop (where the framework's real
risk lives — untested agents) sooner and on a small surface, and later slices are designed against a
Core that has actually been exercised rather than against assumptions.

**The slices, in order:**

1. **Core** — course initiation, syllabus, Course Outcomes, units, and the whole learning part:
   study sessions (guiding questions, `answer`, `est_minutes`, the study-path pool) and the in-class
   hour, **including the entry quiz end to end** — generating its questions and producing *gradeable*
   quizzes (the items carry answer keys / rubrics; running grading over live submissions stays out,
   per "designs a course, does not run one"). The bar: Core delivers everything needed to *generate
   and run* the learning phase. Its content model is locked as D-019/D-020/D-021.
2. **Assessment** — homework, programming assignments, exams (Q-026); fills the syllabus's reserved
   grading block. The entry quiz's items are Core; homework/exam items are here.
3. **Exports** — the Gem *builder* and PPTX. (Gem-as-a-study-path stays Core; only the builder
   defers.) Named "Exports" so each phase name is honest — a generator, not assessment.
4. **Metrics** — *later*, to improve a course or its activities once Core is built and taught.
5. **Lifecycle** — *much later*, after the course is taught once: semester arc, revision, re-offering.

**Why the split is safe:** the later slices all hang off Core (they consume its guiding questions,
answers, and the syllabus's reserved blocks), so Core does not depend on them. **Naming:** Avin chose
"Core"; "Assessment" and "Exports" over the broader "Extensions" so each name is specific (Session
13). Maps onto the risk-ordered ROADMAP phases: Core's test step is "first real course" (old Phase
2), Exports is old Phase 4; pluggability/Moodle/multi-teacher (Phases 3/5/6) are unchanged.

---

## D-023 — A study-session question either has a recorded answer, or is explicitly deferred to the in-class meeting
**Date:** 2026-08-28 · **Status:** locked (design) · **implementation pending** · resolves D-019's
open item

D-019 made `answer` required at error severity. That has no honest filler for a **judgment /
decision question** with no single locator (*"how would you choose between a heap and a sorted array
here?"*), and the pressure to fill the field is exactly what produces the fabricated reference
invariant 7 forbids. Resolution — a **guarded hybrid** (Avin: "the leading way is B", most questions
have a clear recorded answer, but keep the ability to ask a question that encourages thinking before
class and "defer" the answer/discussion to the meeting):

- **Rule (the norm).** A home-study guiding question carries a recorded `answer` (≥1 locator). This
  is what most study-session questions should look like.
- **Escape (the minority).** A question may instead be marked **`defer_to_class: true`** — a pre-class
  *thinking prompt* whose correct answer / discussion is deliberately deferred to the in-class
  meeting. Such a question carries **no `answer`**, and the student is not expected to know the answer
  after the session; its `est_minutes` is thinking time and still counts toward the budget.
- **Closing the loop (the discipline).** A `defer_to_class` question **must be referenced by ≥1
  in-class activity** — the class must actually resolve it. So deferring *costs contact time*; it is
  not a way to avoid writing an answer. New rule `deferred_question_resolved_in_class`.

**Consistent with existing craft.** The `writing-guiding-questions` skill already flags "the question
that needs the class hour" as a failure mode. D-023 refines it: such a question is allowed *only if*
explicitly deferred **and** resolved in class; otherwise it is a mis-filed in-class activity. The
critic also watches for overuse — a session of all-deferred questions teaches nothing at home.

**Ledger (see ROADMAP):** `defer_to_class` on the goal schema; `answer_reference_present` becomes
conditional on it; new `deferred_question_resolved_in_class` rule; methodology severities; template
example; study-session-designer, lesson-planner and course-critic guidance; the skill's failure-mode
wording; CLAUDE.md glossary; tests.

---

## D-024 — Framework-development docs live under `dev/`; the spec is renamed `FRAMEWORK-SPEC.md`
**Date:** 2026-08-28 · **Status:** locked (process/roadmap) · executed this session (no ledger row —
done, not deferred)

The spec, the roadmap+ledger, and the throwaway build log are framework-*development* artifacts, not
part of a teacher's course. But a course repo is a clone of the framework (D-009), so these files
land in every teacher's clone. To keep the teacher's workspace clean and clearly ignorable, they move
under one directory:

```
dev/
  FRAMEWORK-SPEC.md   (was DESIGN.md)
  ROADMAP.md
  _devlog/
```

- **Rename.** "Design" was ambiguous (visual design? whose design?); `FRAMEWORK-SPEC.md` names the
  role — the specification of the framework, which is how we treat it. H1 and all cross-references
  updated.
- **Honest limits.** A `git clone` still copies `dev/`; truly excluding it would need sparse-checkout
  (too advanced for non-technical teachers) or a separate repo (breaks clone-and-repoint *and* hides
  the spec from developers). `dev/` gives clear separation and a **merge-hygiene bonus** — teachers
  never edit `dev/`, so `git merge framework/main` stays conflict-free there (helps Q-007). That is
  the realistic best, not literal exclusion.
- **Persistence.** Unlike `_devlog/` (deleted at release, D-008), `FRAMEWORK-SPEC.md` and `ROADMAP.md`
  persist — the durable spec and plan.
- **Root now holds** only teacher/product-facing or load-bearing files: `README.md`,
  `GETTING-STARTED.md`, `LICENSE`, **`CLAUDE.md`** (must stay at root — Claude Code auto-loads it as
  the agents' operating context in the course repo), `pyproject.toml`, and the product dirs
  (`src/`, `schemas/`, `methodologies/`, `templates/`, `defaults/`, `.claude/`).
- References updated in `README.md`, `CLAUDE.md`, and the moved files. **Historical progress/decision
  entries were left intact** — a chronological log that said "DESIGN.md" at the time stays as it was.

---

## D-025 — `est_minutes` honesty is human judgment, aided by the time-constants as an advisory yardstick
**Date:** 2026-08-28 · **Status:** locked (design) · **implementation pending** · resolves D-020's
open item and Q-024

Since D-020 the 25-minute guarantee rides on one teacher-typed `est_minutes` per question. Code
checks the *sum*; it cannot check whether any single number is *honest* (type "3 min" for a 15-min
question and the validator still goes green). So the only guard on plausibility is human judgment —
the `course-critic`. The choice was whether that judgment stands alone, or gets a yardstick.

**Decision (Avin chose "option 2", with an explicit fallback to option 1 if it proves fiddly):** the
old time-constants come back as an **advisory yardstick — not a validator input, not a hard rule.**

- `defaults/time-constants.yaml` is **kept and annotated advisory** (not deleted — resolves Q-024's
  "annotate or delete").
- The **study-session-designer** uses the constants to *propose* an `est_minutes` (e.g. "4 pages of
  proofs ≈ 8 min"), which the teacher then approves/adjusts.
- The **course-critic** uses the same constants to *sanity-check* each `est_minutes` against the
  question's material, and flags implausible ones — the D-020 open-item responsibility, now written
  down. The shared standard lives in the `estimating-study-time` skill so designer and critic judge
  by one bar.
- **No validator rule** derives or checks time from the constants; the validator still only sums
  `est_minutes`. Advisory means a bad constant never fails a build — it only guides.

**Honest caveat.** The constants are still placeholder numbers (Q-005), so the yardstick is only
roughly calibrated. Because it is advisory, that is tolerable — a rough anchor beats pure vibes, and
a wrong constant misguides rather than breaks. **Fallback:** if wiring this into the designer/critic
proves more trouble than it is worth, revert to pure judgment (drop the yardstick) — Avin's call,
recorded now so the option is not forgotten.

**Ledger:** woven into the D-020 rows for `time-constants.yaml`, `course-critic.md`,
`study-session-designer.md`, and the `estimating-study-time` skill (tagged D-025). No new artifacts.

---

## D-026 — `FRAMEWORK-SPEC.md` is the standalone normative spec; the decision log is rationale only
**Date:** 2026-08-28 · **Status:** locked (process/doc) · no ledger row

To let a memory-less agent implement or verify a phase from one file, `FRAMEWORK-SPEC.md` was
promoted from a design *overview* to a *normative specification*: it now carries the exact fields,
IDs, validation rules, time model, and methodology contract for the Core phase (new §11 reference
section), with narrative §1–§10 revised for Core scope and deferred parts marked.

**Division of labour going forward:** the **spec** is the normative "what" and is self-sufficient for
implementation (it survives `_devlog/` deletion); the **decision log** keeps the "why/history",
reached by `D-nnn` breadcrumbs that are traceability, not required reading. This deliberately
duplicates the decisions' *outcomes* into the spec — intended, and required by CLAUDE.md's rule that
rationale worth keeping be reflected in the spec. When a decision changes normative content, update
the spec in the same commit.

**Extended by D-027:** the "why" layer was split out into `VISION.md`; the spec keeps the "what".

---

## D-027 — `VISION.md` carries the project's purpose; the spec is restructured top-down
**Date:** 2026-09-10 · **Status:** locked (process/doc) · no ledger row

Avin read the consolidated spec and found the big picture missing: *"the goal of the project and the
framework we are developing is not clear enough — §1 The problem and §2 The one idea are not
expressing my goals well."* Correct. Those sections argued for *flipping a lecture course* and for the
*Guiding Question mechanism* — both true, but scoped to one pedagogical instantiation. Nothing stated
what the framework itself is for. The project-level statement existed only in `README.md`'s opening
line and had never reached the dev docs.

**The goal, as Avin stated it (this is the correction that matters).** The primary driver is **not**
mechanically catching mistakes — that is a *feature*. The driver is **AI-native course development**:
when a teacher builds a new course, changes its methodology, or revises it (which happens every year),
they should have a structural framework plus AI agents that a coding agent can access and use, making
the recurring jobs — writing a quiz, adding a unit, changing goals, searching content — easier and
better-structured. The hope is better courses, and so better learning and teaching. **"A course as a
software project" is the means of execution, not the driver.**

**Decisions.**

- **New `dev/VISION.md`**, for developers and agents (teachers use `README.md` to decide adoption).
  Formal top-down sections: *Project outcome* (the deliverable is a git repository a teacher clones
  and works in with an AI tool — listing what it contains) · *Motivation* · *Approach* (AI-native;
  structure exists to make agents effective; validation exists because agents author) · *Scope and
  audience* (flipped-classroom now, pluggable later as an open door not a claim; for teachers
  comfortable with git and an AI coding tool — not every teacher) · *How the framework is used* (the
  7-step teacher workflow) · *Specification and development process* (spec-driven, Core first, then
  test on a real course and update spec + implementation).
- **`FRAMEWORK-SPEC.md` restructured top-down** and scoped to the "what": §1 Scope of this
  specification (phase table, spec-ahead-of-code note, doc map) · §2 Framework architecture
  (framework-wide: four layers, code-verifies/agents-judge, repository model, authoring format,
  extension points) · §3 The Core phase (what it covers; its pedagogy; the Guiding Question) · §4–§7
  content model, control flow, data flow, invariants · §8 the normative reference · §9 known
  weaknesses.
- **Nothing was discarded.** The old §1/§2 survive as §3.2/§3.3 — demoted from "the project's mission"
  to "Core's pedagogy and Core's mechanism", which is what they always were. The validator keeps its
  design and gains a better justification: agents author, so something must catch what agents get
  wrong.
- **Detail level:** the normative field tables stay at full detail — that is what makes spec-driven
  development possible. The narrative sections carry the top-down clarity.

---

## D-028 — An in-class activity need not reference a guiding question; unmapped time is capped instead
**Date:** 2026-09-10 · **Status:** locked (design) · **implementation pending** · amends invariant 4

Avin: *"an in-class activity doesn't* must *reference a guiding question. This is the default and true
for most activities, but must is too strong. I can discuss the final exam, or present something from
the news that was not in the guiding questions. Let's not make it an error, we can flag it."*

Correct — and the absolute rule was overreaching. But a plain downgrade to `warn` would have gutted
the framework's central structural claim: a 50-minute hour of entirely unmapped activities would pass
with a few warnings, which is exactly the lecture-reversion failure §3.3 exists to catch. So the rule
is **relaxed per activity and enforced per hour** (Avin chose this over the simpler plain-warn):

- **`activity.guiding_questions` is no longer required.** An activity with none is **`warn`**, not
  error. It may carry an optional **`reason`** string (`"exam logistics"`, `"current-events hook"`);
  the critic judges whether the reason is legitimate.
- **Referencing a question from a *different* unit remains an error** — that is a dangling reference,
  not an exception.
- **New rule `in_class_unmapped_time_cap` (error):** the total duration of activities referencing no
  guiding question must be ≤ `in_class.max_unmapped_minutes` (new methodology field, default 15 of
  50). One 8-minute exam discussion is frictionless; an hour that has drifted off the home study
  still fails loudly.

**Invariant 4 is reworded** from "every Activity references ≥1 Guiding Question" to "**the class hour
is built on the home study**; unmapped time is capped — never raise the cap to make a validation
pass." Same intent, honest about exceptions.

**Recorded weakness (§9).** The guarantee moves from a bright line to a number someone chose, and a
methodology can raise it. If the cap is set generously the protection quietly disappears. Accepted
knowingly.

---

## D-029 — The syllabus gets its own agent, run in one flow with unit planning
**Date:** 2026-09-10 · **Status:** locked (design) · **implementation pending**

Avin: the syllabus needs a specific agent to create it and to test it, and a way to update it
partially.

- **New agent `syllabus-designer`** owns `syllabus/syllabus.md` — the course goal, Course Outcomes,
  workload, prerequisites. `curriculum-architect` keeps the unit map and unit objectives.
- **They run as one flow under `/plan-units`, sharing the outcome list.** The coupling is the reason:
  Course Outcomes and Unit Objectives form the coverage chain, so an agent that writes outcomes
  without seeing the unit map (or vice versa) makes the two drift apart. Splitting the *agents* is
  fine; splitting the *flow* is not.
- **Testing it has two halves.** Mechanical: the schema plus `outcome_coverage` and
  `objective_maps_to_outcome` (already specified). Judgment: `course-critic` gains syllabus
  responsibilities — are the outcomes real outcomes rather than topic labels, is the goal meaningful,
  is the declared workload plausible against the course's actual content.
- **Partial update** is not syllabus-specific; it is handled by the general revision rule in D-030.

---

## D-030 — Command interaction protocol: stepwise with approval, never overwrite, revise not regenerate
**Date:** 2026-09-10 · **Status:** locked (design) · **implementation pending** · extends invariant 5

Avin: *"I envision /design-unit as a step-by-step operation where the chat tells the teacher what it
is doing next, gets remarks or approval, produces the step and only after approval moves to the next
step. Also, when running any command, it must check if the output already exists and get permission
to overwrite."*

The spec described commands as pipelines that run start to finish and said nothing about how a
command interacts with the teacher. Three rules now bind **every** command in every phase (new §5.2):

1. **Stepwise, with approval gates.** Announce the step → produce it → show it → **wait for approval
   or correction** → next. `/design-unit N` becomes sessions → *approve* → in-class hour → *approve* →
   entry-quiz items → *approve* → validate. Corrections are applied at the gate, not deferred.
   *Why:* an agent that designs a whole unit before the teacher sees anything compounds a wrong
   assumption across four sessions, an hour and a quiz. Gates keep the blast radius one step wide.
2. **Never overwrite without permission.** Before writing, check whether the target already has
   content; if so, stop and ask, showing what exists and what would replace it. This **generalizes
   invariant 5 from `scaffold` to every agent and command** — agents write files directly, so without
   this a re-run silently destroys a teacher's edits. Silent loss of authored work is the one failure
   the framework must never have.
3. **Revision, not regeneration.** When output exists the default is *update*: change what was asked,
   leave the rest, report the diff. Regeneration is an explicit choice. This is what makes partial
   edits possible — one Course Outcome without rewriting the syllabus, session 3 without touching 1,
   2 and 4 — and it is how a course is maintained year to year (answers D-029's update question).

Invariant 5 is reworded to "nothing overwrites a teacher's work without permission".

**Strengthened by D-031b:** the never-overwrite rule is enforced in code, not by prompt.

---

## D-031 — Core spec review findings adopted
**Date:** 2026-09-10 · **Status:** locked (design) · **implementation pending** · source:
`dev/reviews/core-spec-review-01.md` (independent review, Gemini 3.1 Pro, verdict *yes with changes*)

An independent agent reviewed `VISION.md` + `FRAMEWORK-SPEC.md` with full repo access. Findings were
accepted, with one re-diagnosis. Items are lettered so the spec can cite them precisely.

**(a) The lesson planner now runs *after* the assessment writer.** The reviewer flagged a circular
dependency: `lesson-planner` writes the quiz activity's `items: [U03-I01]`, but `assessment-writer`
had not yet written those items, so the planner must invent ids.

> **Re-diagnosis — the reviewer's mechanism was wrong, and the truth is worse.** It claimed validation
> would fail at step 3 because `item_reference` requires referenced items to exist. It does not:
> `item_reference` only iterates over items that *exist* and checks *their* fields, and nothing
> validates `activity.items` at all. So an invented id does not fail — **it validates clean and leaves
> a dangling reference in the course.** A silent hole, not a workflow deadlock.

Two changes: the design flow swaps steps 3 and 4 (assessment-writer → lesson-planner, which then
reads the real ids), and a **new rule `activity_item_reference` (error)** requires every id in
`activity.items` to resolve to an existing item of that unit. Safe to swap because the entry quiz is
defined by the week's guiding questions (written in step 2), not by the hour's plan.

**(b) The never-overwrite rule is enforced in code.** It was specified as agent behaviour, with a
"(consider)" ledger row for a helper. The reviewer is right that this is too weak for a rule whose
failure is unrecoverable: "do not overwrite" is a negative constraint, and agents violate those on
long runs. `classkit` now *must* provide the write path agents use, and it structurally refuses to
overwrite without explicit confirmation — generalizing the guarantee `write_new()` already gives
`scaffold`. Stated in §5.2 and invariants (spec + `CLAUDE.md`) as the one place the framework does not
trust a prompt.

**(c) `guiding_question_assessed` is `off` in Core.** In Core the only items are entry-quiz items, and
a short quiz cannot test all ~15–20 guiding questions of a unit — so the rule would fire on every
valid unit, training the teacher to ignore all warnings. Switched off in `question-driven-25`'s
`rules:` block; turns on in the Assessment phase. New Core-appropriate `unit_has_entry_quiz_items`
(warn) checks the quiz exists at all.

**(d) Syllabus `workload` is optional.** Requiring it blocked a teacher from validating a syllabus
before credits were settled. Now optional, with `syllabus_workload_missing` (warn) while absent.

**(e) `max_unmapped_minutes`: default 10, and overridable per course.** The reviewer called 15 of 50
(30%) too generous for a guardrail. Avin set the default to **10** and required it be **a parameter in
the config file**, so a teacher can raise it — *"some teacher may decide to put it 50 and ignore it
altogether, which is also fine"*. So: methodology supplies the default, `course.yaml` `in_class:` may
override, the course has the last word (consistent with course sovereignty, D-014). Recorded in §9:
the lecture-reversion guarantee is a *default*, not something the framework can insist on.

**(f) Unit directory naming is specified.** `units/NN-slug/` was implemented in `scaffold.py` but never
written down, so an implementer would guess. Now in §8.2: two-digit number, title slugified
(lowercase, non-alphanumerics → `-`, trimmed, empty → `untitled`); the directory is found by its `NN-`
prefix, so the slug can be renamed by hand.

**(g) The assessment item's `answer` is renamed `model_answer`.** One key meant two things — a *list of
locators* on a guiding question, a *string* on an item. Renamed now because the item schema already
exists in code and renaming after implementation costs a migration.

**(h) Approval gates live in the orchestrating command.** The reviewer asked how gates work given a
command cannot suspend itself. Answer: they are conversational — but a **subagent cannot ask the
teacher anything**, so a gate placed inside an agent silently does nothing. The command runs one
agent, shows the result, waits, then runs the next. Stated in §5.2.

**(i) The `/plan-units` handoff is sequential and file-based.** "They share the outcome list" was prose,
not a mechanism. Now: `syllabus-designer` writes `syllabus.md` to disk first; `curriculum-architect`
reads it and references the outcome ids it finds there. The file is the handoff, so neither agent
invents an outcome id and either can be re-run alone.

**Not adopted:** nothing. The review raised no finding we rejected.

---

## D-034 — One repo, two hats: `CLAUDE.md` is teacher-facing, `dev/CLAUDE.md` is the developer's
**Date:** 2026-09-12 · **Status:** locked · **executed this session** · amends D-024

Preparing to hand-test as a teacher, Avin noticed that a fresh clone hands the teacher the
*developer's* `CLAUDE.md`, and asked whether the framework should be **split into two repositories**
— one for development (spec, devlog, its own `.claude`), one always-ready-to-clone for teachers, with
dev sessions writing into whichever is appropriate.

**Rejected, after a rigorous comparison. The problem is one file, not the topology.**

Checking what a clone actually contains: **`.claude/` is entirely teacher-facing and correct** —
`curriculum-architect`, `/design-unit`, `writing-guiding-questions` are the teacher's agents,
commands and skills. `dev/` was already accepted as tolerable clutter (D-024). `tests/`, `src/`,
`pyproject.toml` are either required or invisible. **Only `CLAUDE.md` was misaddressed.**

**The case for two repos** (recorded fairly, because it is not silly): a pristine teacher clone;
unambiguous hats; teacher history not polluted by ~45 framework-design commits; and it would let the
teacher repo go public while the dev repo stayed private, decoupling Q-016 from deleting `_devlog`.

**Why it loses today:**

1. **It destroys spec↔code atomicity, the discipline that has kept this project coherent.** The rule
   "alter structure → update `FRAMEWORK-SPEC.md` in the same commit", and "a locked decision gets a
   ledger row in the same commit", *cannot exist* when the schema is in one repo and the spec in
   another. A mechanical guarantee would degrade into a convention, and this project's own history
   (the spec-ahead-of-code gap needing a whole ledger to stay honest) is the evidence that
   conventions rot.
2. **It invents a release process** — cross-repo propagation for every change to code, templates or
   agents, with drift to detect and machinery to maintain, before Core is even finished.
3. **The dev repo would hollow out.** Code, schemas, templates, agents and tests must live where
   teachers clone, so repo A would hold only documents — meaning real development happens in the
   teacher repo anyway and the hats are not actually separated.
4. It duplicates the inner loop for a person who is both developer and teacher, and it is a large
   change to a model D-009, D-015 and D-024 all rest on, made mid-implementation.

**Decision: stay with one repo, fix the hat.**

- **Root `CLAUDE.md` is now teacher-facing** — vocabulary, IDs, the commands, how commands should
  behave, the rules agents follow. Correct by base rate: there is one framework repo and *many*
  course repos.
- **`dev/CLAUDE.md` is new** and holds the developer content: invariants, layout, the spec-update
  rule, how to add a validation rule, the agent-editing rules, how to run tests.
- **Vocabulary and ID conventions stay in the root file only**, with `dev/CLAUDE.md` pointing at
  them. Both hats need them; two copies would drift.

**How a session knows its hat (Avin's requirement: "every session should have a clear hat").**

The key constraint, which rules out the obvious answer: a teacher's repo *is* a clone of the
framework, so **anything the framework ships also lands in the teacher's repo** — a committed marker
file cannot discriminate, and neither can "`dev/` exists" (teachers have it too). What works:

1. **Default teacher.** Right by base rate, and it fails safe: a developer wrongly in teacher mode
   writes a course file, while a teacher wrongly in developer mode is told about pytest and the
   ledger at the moment they are most lost.
2. **A gitignored `dev/.developer` marker** — deterministic, and because gitignored files never
   clone, it exists only in a developer's checkout. Created once per checkout; forgetting it lands
   you in teacher mode, which is harmless and obvious.
3. **Task escalation** — asked to change framework internals, read `dev/CLAUDE.md` regardless.

**Mode reporting (also Avin's request).** Two mechanisms, because they fail differently:

- **A `SessionStart` hook**, `.claude/hooks/report-mode.sh` + `.claude/settings.json`: mechanical,
  fires every session. It both prints a line for the human (`systemMessage`) *and* injects the mode
  into the model's context (`additionalContext`) — so the model is *told* its hat rather than left to
  infer it. Tested in both modes; emits valid JSON.
- **An instruction in `CLAUDE.md`** to state the mode in the first reply and whenever it changes.
  This is the fallback if the hook does not run, and it is the only thing that can announce a
  *mid-session* change, which a start-of-session hook cannot see.

Honest cost: a project hook may prompt a teacher for approval on first open. Judged acceptable — it
is one "yes", the script is four lines of readable shell, and a teacher arguably *should* be told
what runs in their repo.

**Switching hats is a command, not a ritual (added 2026-09-12, Avin's suggestion).** The setup step
was `touch dev/.developer` — folklore a new developer had to find, with nothing checking that the
marker was actually ignored. That is exactly the bug this session hit: `.gitignore` turned out to be
untracked on this machine (a global exclude of `.gitignore` itself), so the rule existed only
locally. So the switch moved into the tooling:

- `classkit mode` — report the current hat
- `classkit mode developer` — **verify the ignore rule first**, then create the marker; refuse with an
  explanation if the rule is missing, because a committed marker would put every teacher's clone into
  framework-developer mode
- `classkit mode teacher` — remove it

**Code, not a slash command**, deliberately (D-018: code verifies): the ignore check is mechanical and
must not be skippable, and a `/developer-mode` command in `.claude/commands/` would also appear in
every teacher's command list. Documented as step 1 of `dev/CLAUDE.md`'s setup. Six tests in
`tests/test_mode.py`, including one that asserts the marker is ignored **in the real checkout**, so
the rule cannot be silently dropped again. The command also prints that a running session must be
restarted — the hook reads the marker once, at startup.

**Two repos revisited at release,** not discarded: see Q-031.

---

## D-032 — `syllabus.md` is a complete Bologna descriptor; *rendering* it is deferred to Exports
**Date:** 2026-09-10 · **Status:** locked (design) · **implementation pending** · amends D-021 ·
resolves gap **G-15** from `reviews/impl-gaps-step-0-1.md`

The implementation gap report found "the rendered syllabus" referenced three times in the spec and
specified nowhere — no command, no format, no phase, no ledger row — while being load-bearing in the
*argument* for why identity fields are not repeated in the syllabus.

Avin drew the distinction: *"If by rendering you mean creating a PDF for students (from the .md file)
then we can defer it to later. But the .md file needs to contain potentially all the information the
Bologna style has (even if we fill it in steps, or decide to skip some information)."*

**Two separate things, split accordingly.**

1. **Rendering — deferred to Exports.** Producing one human-readable document (PDF or similar) that
   combines `syllabus.md`, the identity fields from `course.yaml`, and a unit overview derived from
   the units. It is a *generator*, like PPTX and the Gem bundle, so it belongs with them. Added to the
   Exports row in §1.1, and the three references that implied it already exists were reworded.
2. **The `.md` itself must be a complete Bologna descriptor — now.** The previous field set (goal,
   outcomes, workload, prerequisites, reserved assessment) was short of what a Bologna course
   descriptor carries, which would have forced a teacher to keep syllabus information somewhere
   outside the framework. Added, all optional: `level`, `course_type`, `offered` (year/semester),
   `teaching_methods`, `reading` (required/recommended, preferring `textbooks[].key` references).

**`teaching_methods` is the one that earns its place pedagogically** — for a flipped course it is the
field that actually says what the course *is*, and Bologna descriptors expect it.

**Only `goal` and `outcomes` stay required**; everything else may be filled in stages or skipped
deliberately (Avin's condition).

**The rule that decides what is a field here** — worth stating because it recurs: **authored content
is a field in `syllabus.md`; derived content is assembled at render time.** So identity and
configuration (title, code, institution, instructors, language, textbook list) stay in `course.yaml`
as the single source of truth, and the unit overview stays derived from the `unit.md` files. Copying
either into the syllabus would create exactly the drift D-021 was designed to prevent.

---

## D-033 — Validation rules declare which course *state* they judge; `syllabus_missing` is an error
**Date:** 2026-09-10 · **Status:** locked (design) · **implementation pending** · resolves gaps
**G-12** and **G-9** from `reviews/impl-gaps-step-0-1.md`

Both gaps came out of implementing steps 0–1, and both are instances of one omission: **§8.4 defined
every rule against a *finished* course**, while a course spends almost all of its life half built —
every implementation step, and a teacher's whole authoring semester. Invariant 6 even *requires* a
freshly scaffolded course to validate clean.

**(1) Rules are of two kinds, and each must say which it is.**

- **Consistency rules — always active.** Does what is *present* hold together? Schema, ids, dangling
  references, duration sums, counts against methodology ranges. A half-written course can still be
  internally consistent.
- **Completeness rules — active only when the course is complete.** Has everything promised been
  delivered? Unanswerable while material is still being written.

**The course is complete when units on disk == `course.yaml` `units`** — the condition `unit_count`
already computes. While incomplete, a completeness rule does not fire and `classkit validate`
**reports that it was skipped, and why**, so the gap is visible rather than silent.

**`outcome_coverage` is the completeness case.** Read against a 3-of-13-unit course, every
not-yet-covered outcome is an error: it would fail every scaffolded course (breaking invariant 6 at
step 3's first commit) and shout through an entire authoring semester until the teacher turned it
off. A rule teachers disable protects nothing.

**The asymmetry this creates in the coverage chain is deliberate and worth keeping in mind:**
*objective → outcome* is a **consistency** rule (an objective rolling up to nothing is wrong the
moment it is written), while *outcome → objective* is a **completeness** rule (an outcome nothing
covers yet is just unfinished work). Both directions are still checked — they simply become
meaningful at different times.

**(2) `syllabus_missing` — new rule, severity `error`.** There was `in_class_missing` for a unit and
nothing for the syllabus, although §4 makes it a required artifact. Two reasons error is right rather
than warn: `scaffold course` always creates it, so absence means deletion, not drafting; and a course
with no syllabus has **no Course Outcomes**, making `outcome_coverage` *vacuously true* — the rule
that closes the coverage chain would pass most confidently exactly when the roof is gone. That is the
same class of silent hole as the dangling `activity.items` reference found in D-031a.

Both rules land in **step 3**, with the rest of the coverage chain.

---

## D-035 — Ingest: a derived, addressable layer over whatever the teacher has
**Date:** 2026-09-29 · **Status:** locked (design) · **implementation pending** · resolves **Q-028**

**Sequencing first.** Claude proposed implementing step 3 (`/plan-units`) before designing ingest,
on the grounds that step 3 does not structurally depend on it and would teach us what ingest needs.
Avin disagreed and was right: **the organization of materials is the input contract for every agent
downstream**, so building `/plan-units` against an unspecified heap means reworking it once ingest
defines the contract; and a teacher never runs step 3 without step 2, so testing it without ingest
would test a workflow nobody follows. It is also simply the "workflow order outside" principle.

**Assumptions (Avin):** the framework is general, not DS&A-shaped; the teacher is **not** assumed to
be organized — one folder of everything or a tidy tree; material may be duplicated (a PPTX and its
PDF); any format may appear; material is added over time.

**Decisions** (full normative text in spec §8.7):

- **Two layers.** `materials/source/` is the teacher's and agents never modify it;
  `materials/ingested/` is derived — **one `.md` per material, flat, keyed by a stable id `M<NNNN>`**
  (not `S`, which already means Study Session). Flat rather than mirroring `source/` so that renaming
  or moving a file never breaks a locator; the manifest re-matches it by content hash.
- **A manifest** (`materials/manifest.yaml`) records every material: id, title, format, kind,
  source paths (plural, for merged duplicates), the canonical source, hashes, status, likely units.
- **Explicit anchors** — one heading per slide or page, or the document's own headings — so a locator
  like `M0007#slide-18` names a place that demonstrably exists. **New rule
  `material_locator_resolves` (error)** makes invariant 7 *partly mechanical* for the first time: a
  fabricated "slide 18" in a 12-slide deck now fails validation instead of reaching a student.
- **Links:** `materials/source/links.md`, one URL per line with an optional note, plus **`classkit
  add-url`** (Avin's request) to append safely; URLs found *inside* documents are collected too. Core
  records links and fetchable metadata, not their content.
- **Extraction is code** (D-018 — anchors must be reproducible): built in for md/txt/pptx/pdf/docx;
  pandoc and LibreOffice used *if installed* for odt/rtf/html/epub/ppt/doc/odp; anything else is
  recorded `unsupported`, reported, never fatal. Proactive for common formats, reactive for the rest;
  a new format is one extractor registered by extension. Scanned PDFs (`no-text`) and audio/video
  (`media`) are flagged, not handled, in Core. This also keeps the install light — the heavy tools
  are optional.
- **Classification and duplicate *confirmation* are agent work**; exact duplicates merge by hash
  without asking, suspected same-material duplicates are confirmed by the teacher.
- **Pre-flight report first** (Avin's point: ingest can be long) — counts, duplicates, links,
  unsupported files, a time estimate — then an approval gate. **Incremental and resumable** by hash.
- **Ingested text is editable** (Avin): a hand edit is detected by `ingested_hash` and preserved —
  re-ingest goes through the write path, which refuses, and the teacher is asked.
- **A removed source is marked, never deleted**, so locators to it fail visibly.

---

## D-036 — The course log
**Date:** 2026-09-29 · **Status:** locked (design) · **implementation pending**

Avin's idea: a log of every non-trivial change to the course — syllabus added, unit created, session
changed, materials added — "such a log can help agents in the future". **Scope, per Avin: the course
only**, never framework development.

Why it is not redundant with git: git records *which bytes changed*; the log records **what the
change meant and why** ("reworked U03-S02 — students found it too long"). An agent revising a course
next year needs the second.

- `LOG.md` at the course root, append-only, one entry per non-trivial change: date, which command or
  who, what changed **by ID**, why, files.
- **Every approved step of every command is an entry** — the log entries and the approval gates of
  D-030 are the same moments. Each ingest run is an entry.
- Written by **`classkit log`**, so the format is consistent and parseable, not left to each agent.
- Agents read recent entries before starting work. The teacher may add entries by hand.

Cross-cutting (every command writes to it), but lands with step 2 because ingest is its first user.

---

## D-037 — The teacher is the authority: validation informs, it does not overrule
**Date:** 2026-09-29 · **Status:** locked (design) · **implementation pending** · amends D-021,
D-028, D-031e, D-033 (severities) and the wording of invariant 4

Avin: *"I think you over-push for validation tools… I'm afraid they may cause problems for a teacher
to make progress. The teacher is the authority, and it is his responsibility to check everything he
delivers to students. I don't want the framework to be too strict in preventing out-of-the-box
solutions or some inconsistencies (which are sometimes ok in class)."*

Correct, and Claude owned it: `VISION.md` already said validation is a *feature* that exists to catch
what **agents** get wrong, yet decision after decision promoted pedagogical checks to `error` —
`syllabus_missing`, the unmapped-time cap, coverage. Each looked reasonable alone; together they
turned a teacher's deliberate choices into failures.

**Principle:** validation checks the agents' work and reports on the teacher's; it never overrules
the teacher. *Code verifies; agents judge; the teacher decides.*

**Two kinds of rule, split by a mechanical line.** *Names something that does not exist, or cannot be
read* → **integrity → `error`** (dangling ids, missing items, a locator to a nonexistent slide,
unparseable front matter — almost never intentional, and agents cannot reason over them). *Something
missing, or a departure from the methodology* → **advisory → `warn`**. One concern can yield both: an
objective naming a nonexistent `CO9` is integrity; an objective naming no outcome is advisory.

**A third severity, `alert`** — high-priority advisory, reported first, never failing `validate`.
Avin's call for coverage: *"advisory, since this could be a temporary glitch and it is still the
teacher's responsibility, but a HIGH-priority alert."* Alert: `outcome_coverage`,
`objective_coverage`, `objective_maps_to_outcome`, `syllabus_missing`.

**Demoted from error to warn:** `session_count`, `goal_count`, `goal_type`, `in_class_missing` (a
holiday or online week is legitimate), `in_class_duration_match`, `activity_count`, `activity_type`,
`require_opening_quiz`, `answer_reference_present`, `deferred_question_resolved_in_class`,
`session_budget_feasibility`, `in_class_unmapped_time_cap`. Split: an activity naming a guiding
question from *another* unit becomes advisory (also unblocks Q-029's homework-checking quiz); an item
with no correct choice becomes advisory. New integrity rule `outcome_reference`.

**Exceptions stop nagging** (a warning that always fires trains the teacher to ignore all warnings):
`course.yaml` `rules:` overrides any rule course-wide — the teacher's last word, above the
methodology; and `accepted: [{rule, reason}]` in any artifact's front matter suppresses one rule for
that file. Accepted exceptions are counted in `validate`'s output (never invisible) and logged.

**Agents fix what they caused and never overrule the teacher:** they resolve or surface findings
from their own output, never add `accepted:`, change `rules:` or raise a threshold unless asked, and
never "correct" a teacher's decision. Invariant 4's "never raise the cap to make a validation pass"
becomes a rule about agents, not teachers.

**Schemas check shape, not pedagogy** — otherwise a schema `required` turns advice back into an
error by the back door (e.g. `answer` and `outcomes` presence move from schema to advisory rules).

**Unchanged and deliberately so:** never-overwrite (invariant 5) is not validation. It constrains
nothing the teacher chooses; it protects the teacher's work from an agent.

---

## D-038 — Step 2a review outcomes: the teacher's own exceptions are advice; one write path
**Date:** 2026-09-29 · **Status:** locked (design + implemented) · sources:
`reviews/impl-gaps-step-2a.md` (implementer), `reviews/impl-review-step-2a.md` (Gemini review)

Step 2a (D-037 re-classification, D-036 course log) was implemented in a fresh session and reviewed
by an independent agent. Avin accepted Claude's consolidated recommendations. Claude's assessment of
the review itself: its main finding was right and was reached independently, but it was thinner than
it looked — it skipped the test-quality check, covered only one invariant, and reported "no nits";
reading one schema file surfaced two things it missed (findings 1–2 below).

**Decided:**

- **G-6 — `reason` in `accepted:` is optional**; a missing or blank one is the new advisory rule
  `accepted_without_reason` (warn). The implementer had made it a schema error. The reviewer and
  Claude both flagged that this contradicts the implementer's own G-10 reasoning — a mistake in a
  teacher's *own exception* should not fail the build — and D-037.
- **Review miss 2 — `rule` is no longer pattern-checked.** The schema pattern made a capitalised typo
  a schema error while a lowercase typo was only an `unknown_rule` warning — the same inconsistency
  as G-6. Now every mistyped code is `unknown_rule`.
- **Review miss 1 — the documented `accepted:` example used `session_budget_feasibility`**, a rule
  that does not exist until step 4; a teacher copying it got `unknown_rule`. The example is now
  `in_class_missing` ("holiday week"), in `unit.md` — a rule that exists and the better case anyway.
- **G-17 — the course log appends *through* the write path.** Rather than document the log as an
  exception to "every write goes through `classkit.write`", the write path gained an append mode
  (`append()`, `classkit write --append`), so the rule stays literally true. The reviewer offered
  both options; Claude preferred this one as keeping a single path.
- **G-1** split-rule names kept; **G-10** `unknown_rule` stays warn; **G-13** wording — only an
  acceptance an *agent* adds at the teacher's request is logged; `validate` is read-only.
- **Ratified** the implementer's own design decisions G-7 (unit-level findings accepted in
  `unit.md`), G-9 (what the accepted count reports), G-11 (every rule registered; an unregistered
  code raises), G-14 (`classkit log` arguments; cost accepted: `--changed` is required even for a
  simple CLI entry — hand-editing `LOG.md` has no such constraint), G-15, G-16.
- **Recorded ahead of time:** G-20 — a goal's `est_minutes` is not schema-required; step 4's budget
  rule reports a missing estimate as *unverifiable*. G-19 — an `open` item's `rubric` moves from
  schema `required` to an advisory rule in step 5.
- **Kept deliberately (review question):** a unit's `objectives` stays schema-required, ≥1. Without
  objectives the coverage chain cannot even be expressed for that unit — shape, not pedagogy.

99 tests (92 + 7).

## D-039 — Step 2b review outcomes: a read-only classifier; ingest logs itself; book citations
**Date:** 2026-10-01 · **Status:** locked (design + implemented) · sources:
`reviews/impl-gaps-step-2b.md` (implementer), `reviews/impl-review-step-2b.md` (Gemini review)

Step 2b (ingest, D-035) was implemented in a fresh session and reviewed by an independent agent.
Avin decided the open items one by one. Claude's assessment of the review: its blocking finding
pointed at a real hole but overstated it ("breaks the entire safety model": the orchestrating
session has every tool anyway, and four other agents have Bash, so invariant 5 guarantees the write
path, not a sandbox). Both test gaps it named were real, and verified. It accepted G-7 and G-6
without engaging the reasons against; Claude disagreed with both, and Avin sided with Claude.

**Decided:**

- **G-1 → the classifier is read-only.** `material-classifier` has `Read, Grep, Glob` only — no
  Bash. It *returns* its classification as a YAML block; `/ingest` shows it, applies the teacher's
  corrections, and records it with the new **`classkit material apply`** (all or nothing). Why this
  agent first: it reads more untrusted text than any other (the teacher's files and what they
  quote), so it is the strongest case for a structural guarantee, and the price was small. Costs: one
  more CLI verb; the agent cannot check its own recording; the command passes it the suspected
  pairs. Side benefit: the teacher sees the classification *before* it is recorded. The other
  agents' Bash is decided as each is rewritten (G-4 carry-over), not now.
- **G-7 → `classkit ingest` logs itself.** Every run that changes something appends an entry (title
  `classkit ingest`, what changed by material id, `--why`, default "run by hand"); a run that changes
  nothing, or only refuses, does not. `/ingest` passes `--no-log` and writes its own entries. The
  implementer had argued by analogy with `validate` (D-038); that does not hold, since `validate`
  changes nothing while ingest assigns ids, adds and removes materials — and §8.8 says "so is each
  ingest run". Cost: one more flag; a forgotten `--no-log` doubles an entry (noise, not loss).
- **G-3 → PDF anchors stay physical pages**, plus Avin's rule: **every book citation carries the
  book's own coordinates in its `note`** — section, exercise or question number where there is one,
  and the printed page: `ref: "M0003#page-63"`, `note: "CLRS §6.2, Exercise 6.2-3 (printed p. 45)"`.
  Why: a wrong physical page still validates (the page exists); the note is what a student with a
  paper copy, or a teacher checking, can verify. Cost: a prompt-level convention until step 4, where
  an advisory rule (a locator to a `textbook` material without a `note` → warn) is proposed.
- **G-6 → `/plan-units` re-maps the materials' `units`** once the unit map is approved — a gated
  step, recorded through `classkit material apply`. The reviewer called this churn; Claude argued
  that a confidently wrong hint ("Lecture 3" → U03 after units were merged) is worse than none,
  because the designer agent trusts it. How to protect a hint the teacher corrected by hand is
  decided in step 3.
- **Ratified:** G-2 (five extra manifest fields), G-4 (merge keeps the target's anchors; the
  retired `.md` stays), G-5 (a changed merged copy is split off; only an identical copy inherits a
  deleted canonical's id), G-8 (lxml/Pillow wheels). G-22 (declined duplicates not remembered) and
  G-26 (manifest comments lost) left as they are until the hand test shows whether they matter.
- **Review test gaps, fixed:** `materials_not_ingested` on a moved and on a removed source; a locator
  checked against a hand-edited `.md` (an added heading resolves, a removed one fails).

173 tests (163 + 10).

## D-040 — Private and instructor-only material; `validate` judges the course, `doctor` the machine
**Date:** 2026-10-01 · **Status:** locked (design) · sources: `reviews/manual-test-step-0-2b.md`
(Avin's hand test of steps 0–2b: F-04, F-05, F-16, F-22, P-4, F-09)

The hand test ingested CLRS 4e (1312 pp.), its instructor's manual and its selected solutions.
Two problems surfaced, and a third neither the test nor earlier sessions had flagged: **nothing in a
course repo is gitignored**, so the first `git push` puts every book PDF *and its full extracted
text* on GitHub, permanently in history. Avin's question — does a famous book need an ingested
`.md` at all, given Claude cites CLRS well from memory? Claude's answer: memory is good for content
and section numbers of famous books, unreliable for pages and editions (the test itself found a
3rd/4th-edition mix), and useless for less famous material; the test's best classifier results (the
+22 page offset checked on 40 sections, the manual→deck derivation, the "posted publicly" markers)
needed the text. But citing and checking need only an **index**, and reading needs the text only
locally. Decided (Avin, one at a time):

1. **Storage — `source/private/`, gitignored.** Its materials get a committed **index** in
   `ingested/` (every anchor, printed page label, sections from the PDF outline — no body text) and
   their **full text in `materials/private-text/`**, gitignored, this machine only. Locators
   validate against the index everywhere. Cost accepted: on another clone agents can cite and
   validate a private book but not read it.
2. **Audience — `audience: student | instructor`** in the manifest, default `student`, proposed by
   the classifier and confirmed at gate 3. Independent of `private` (CLRS is private but `student`).
   Citing an instructor material from a **student-facing** place (study path, `answer`, later the
   Gem) is an **alert**, `instructor_material_cited` — not the in-class plan or a model answer.
   **The hard guarantee is at publication:** every exporter refuses, in code, to bundle instructor
   or private material. Claude first suggested an alert in `validate` alone, then argued for the
   export gate: a study path in the repo reaches no student until it is published, so that is where
   the guarantee belongs; an `error` in `validate` would add little (the teacher may accept it,
   G-12) and fail every run over something that is not yet a leak.
3. **A missing private source is "not on this machine", never "removed"** — a TA's clone and a
   deleted file are indistinguishable from inside a checkout. Removal is explicit:
   `classkit material remove ID`. Cost: a book deleted on the teacher's own machine keeps its record
   until removed.
4. **Scaffold writes `course/.gitignore`** (in `course/`, so it never conflicts with a framework
   update) covering `private/` and `private-text/`; and `private_material_committed` (warn) reports
   anything git already tracks there. Detecting is the framework's; cleaning history is the
   teacher's.
5. **`classkit doctor`** (Avin's proposal: a local-consistency check), with the principle it made
   explicit: **`validate` judges the course** — committed state, the same answer on every clone —
   **and `doctor` judges this machine**: private sources and full texts present or stale, the
   `.gitignore`, dependencies importable (would have caught F-09's missing fontTools), optional
   converters, the mode. Read-only; `/ingest` runs it first. So `materials_not_ingested` now ignores
   `private/`.

Meanwhile `GETTING-STARTED.md` warns teachers not to commit book PDFs until this is built.

**Added to D-040 the same day — two-format duplicates are no longer detected (reverses part of
D-035).** The hand test's 13 suspected pairs were all false (F-11): the content check compared
vocabularies with no size limit, so any short document "duplicated" a 1312-page book. Claude first
proposed a narrower detector plus remembered dismissals (F-15). Avin asked what a duplicate actually
breaks. Claude's analysis: nothing — `M0007#slide-18` and `M0012#page-18` are both correct citations;
the rest (a slightly less precise page, a stale export, a redundant study path, a bigger Gem) is
preference, critic territory, or an exporter's concern. Claude had treated "detect duplicates" as a
requirement because D-035 listed it, without asking what it protects. **Decided:** drop
suspected-duplicate detection (name and content) and its gate-3 question; keep the silent merge of
exact copies; keep `classkit material merge` as an optional, never-prompted tool; the classifier may
*mention* a two-format relation; agents cite the deck over its PDF. F-15 and G-22 are moot. Cost: the
manifest keeps both copies, the classifier reads both; deduplication, if ever needed, happens in the
exporter.

**Added to D-040 — links are not harvested from materials (F-13).** Ingest recorded every URL found
inside slides and documents as a material: in the hand test, 10 of 11 came from the book's and
manual's bibliography, two were truncated at line wraps, and the course Gem link was buried. Same
question as for duplicates — what does harvesting protect? Little: a link inside a deck is already
readable in its ingested text. **Decided (a):** a link becomes a material only when the teacher lists
it (`links.md` / `add-url`); the classifier *mentions* links that look like course resources and
suggests `add-url`. Rejected: (b) harvest only from the teacher's own materials — `kind` is not known
at conversion time, so it needs a second pass; (c) a separate link pool — still noise nobody asked
for. Cost: an unlisted link is not a citable material; `found_in` and the harvesting code retire.

**Added to D-040 — `units: all` (F-17).** The classifier could not say "course-wide" for the textbook
or the course Gem: `[]` reads as "no unit", and listing every unit looks per-unit and gives the D-039
re-map twelve entries meaning one thing. Low stakes, but both readings mislead a designer filtering
by unit. **Decided (a):** `units` is a list of units or the word `all`; `[]` keeps meaning "no
particular unit". Rejected: (b) a separate `scope` field — two fields that can contradict; (c) a
convention on `[]` + `kind: textbook` — fails for a course-wide item that is not a book. Cost: a
two-shaped field every consumer must handle.

**Added to D-040 — the coverage report is persisted, and planning works on partial material (F-19,
Avin).** F-19: the coverage report existed only in chat, though `/plan-units` needs it. Decided:
`/ingest` writes it to `materials/coverage.md` after the teacher has read it (write path; a later run
replaces it only on confirmation; a dated snapshot, input not truth). Avin then raised the normal
case the spec ignored: material for only some units, and wanting to start on the syllabus and the
first unit. Decided:

- The report **states its scope**: which units the material reaches; "no material yet", never
  "thin", for the rest.
- **The course level is always whole but needs evidence** (Avin): goal, outcomes and the **unit
  map** come from something ingested that spans the course — an old syllabus, a book's table of
  contents — plus the teacher; with none, `/plan-units` asks rather than drafting from memory. **The
  unit level is incremental**: objectives come later, from each unit's own slides or the book's
  chapters read in depth; `/plan-units 4 5` plans more units as material arrives.
- **Where an unplanned unit lives — (ii), the syllabus.** A `unit_map` (number, title, summary,
  evidence) in the syllabus front matter, authoritative for which units exist; a `units/NN-slug/`
  directory only once a unit is planned. Rejected (i), a `unit.md` with no objectives: it reverses
  D-038's deliberate "objectives required", and eleven unplanned units would each fire session and
  in-class warnings unless those rules learned "unplanned". Cost of (ii): a unit's title lives in the
  map and in `unit.md` (and the count in `course.yaml`) — `unit_map_mismatch` (warn) catches drift;
  D-032's "overview derived from the units" becomes "from the map and the units".

**Added to D-040 — one resource-kind vocabulary (F-21).** A study path could not be of kind `slide`;
there were three overlapping lists (material kinds, path kinds, D-019's planned answer kinds, with
`slide` vs `slides`). And when `ref` is a material locator, the manifest already knows the kind, so a
`kind` there can only repeat or contradict it. **Decided:** now (2c) add `slides` and `notes` to
path kinds; in step 4, one vocabulary (material kinds + `gem`, `web`) for paths and answers, and
`kind` optional when `ref` is a locator. Cost: an agent reading a path must look up the manifest to
know its kind. (F-21's side note — schema violations print as `warn` — did not reproduce: they are
`error`.)

**Added to D-040 — a refusal shows what replacing would change (F-24).** The hand-edit refusal
previewed the file's first lines (its front matter), not the edit. The old extraction is not kept
(only its hash), so the teacher's edit alone cannot be shown. **Decided (a):** show the diff between
the current file and a fresh extraction of the new source, grouped by anchor — exactly what
`--overwrite` would change. Cost: it cannot attribute differences to the teacher or the source.
Rejected for now: (b) per-anchor hashes to label sections (extra state; 1312 hashes for one book);
(c) keeping full copies of every extraction. (b) can be added later if this confuses.

**Added to D-040 — locators in prose are checked (F-26).** `material_locator_resolves` reads only
front matter, but locators also appear in prose — 65 in the hand test's coverage report, now a
permanent file — and the agent once wrote shorthand (`#page-39`) that resolves against the wrong
material. **Decided:** agents always write locators fully qualified (instruction only: `#section` is
also an ordinary Markdown link, so code cannot catch the shorthand); and a new
`material_locator_in_text` (**warn**) checks `M<NNNN>#anchor` in the bodies of the course's own files
and `coverage.md`, not `LOG.md` or `ingested/`. A deliberate departure from D-037's mechanical line —
front matter is data tools act on, prose is read by people and may be a dated snapshot that
legitimately goes stale. Cost: a non-locator string like "M2024" warns (acceptable, and acceptable
per file).

**Added to D-040 — invariant 5's scope, and `classkit write --diff` (P-2).** In the hand test the
agent edited `course.yaml` at the teacher's request with its own Edit tool and `sed`, outside the
write path, because `classkit write` replaces whole files. Claude's analysis: invariant 5 protects
against *silent loss of the teacher's work* by the framework's own writes; a targeted edit the
teacher asked for, made with a tool that shows its diff, is not that. **Decided:** (1) invariant 5's
scope is stated — the framework's commands and agents; a direct teacher-requested edit is the
teacher's. (2a) `classkit write --diff` prints exactly what `--overwrite` would change; a command
changing part of a file shows it, then writes on approval. Rejected (2b), a key-level YAML editor:
keeping a commented `course.yaml`'s comments needs a new dependency and a path syntax. Cost: the
invariant now openly says what it never covered.

## D-041 — Step 2c-1 outcomes: the local full text certifies itself; several machines; one more guard
**Date:** 2026-10-01 · **Status:** locked (design) · sources: `reviews/impl-gaps-step-2c-1.md`

Step 2c-1 (privacy and `doctor`, D-040) was implemented in a fresh session (233 tests). Its gap
report found that D-040's spec reasoned about one machine plus a clone without the file, not about
several machines with the file. It also caught an error of Claude's: the spec claimed extraction "is
the same on every machine", true only for one library version. The review is deferred to after 2c-2
(Avin: two implementation rounds, one review). Avin decided:

- **G-1/G-3 (b) — the local full text certifies itself.** Its front matter carries `body_hash`; a
  body that matches is ingest's output and is replaced freely, including a stale one (refreshed, no
  longer refused); one that does not is an edit, protected. `private_text_hash` retires from the
  committed manifest. Why: it follows D-040's own principle — what differs per machine stays on the
  machine. Cost: one front-matter field; an edit to that front matter counts as an edit.
- **G-2 (c) — last machine wins, plus a `doctor` note** when this machine's copy differs from the
  one the index was built from. Accepted while one person usually ingests; an explicit
  `ingest --reindex ID` (b) is on record if several people do.
- **G-4 — `course_gitignore_missing` (warn).** "Is `course/.gitignore` there and does it cover
  `private/`" is committed state, so `validate` checks it too; `doctor` (asking git) still catches
  "present but never committed". Found: Avin's `~/.gitignore_global` ignored `.gitignore` itself, so
  no course created on his machine would have shipped its ignore rules. Avin deleted the file.
  Follow-ups: `.DS_Store` into the framework's and the course's `.gitignore` (it surfaced at once);
  `classkit mode developer`'s safety check must verify `.gitignore` is tracked.
- **G-5 — accepted as built**, now stated in the spec: an identical copy across the `private/`
  boundary leaves the material public; `doctor` says delete the public copy.
- **G-6 (a) — `material remove` does not log itself**, like the other `material` verbs; `/ingest`
  logs it. Claude leaned (b) for a simpler rule; Avin kept the smaller surface.
- **Plain fixes:** G-16 — a guarded `write.remove()` so the one deletion goes through the write
  path; G-22 — replacing a file keeps its permissions (the write path was leaving `0600`).
- Ratified as built: G-7 … G-15, G-17 (recorded in the spec by the implementer).

**Added to D-041 — step 2c-2's ⚑ items, accepted as built** (`reviews/impl-gaps-step-2c-2.md`):
G-1 — links harvested by an earlier version are marked removed on the next ingest unless
`links.md` lists them; `add-url` restores one under its old id (cost: eleven materials disappear
from the test course; the Gem must be re-added). G-2 — a changed private source is a `doctor`
**note**, not an ACTION (follows from D-041; cost: a teacher who really updated the book gets exit
0). G-3 — re-ingest never replaces a title, including ingest's own bad ones (cost: the re-test uses a
fresh course). Also recorded: the spec's claim that hyperlinks were readable in the ingested text was
false — Claude's error, the second unverified claim about the code in two rounds (after "extraction
is the same on every machine"); the implementer fixed the extraction. Claude now verifies a claim
about the code before writing it into the spec.

## D-042 — Agents never copy private text into course files; `doctor` checks for it
**Date:** 2026-10-01 · **Status:** locked (design + implemented) · sources:
`reviews/impl-review-step-2c.md` (Gemini review of 2c-1 + 2c-2) and Claude's own check of it

The independent review of 2c-1 and 2c-2 found nothing blocking or should-fix (two nits, both
already resolved or known). Claude's assessment: thin — it did not say how it searched committed
files for the book's text, and it missed the one real gap although the review prompt named the place.
**The gap:** D-040's guarantee ("no body text of a private material reaches a committed file") is
enforced in code only for what *code* writes. Agents read the full text and write committed files —
the coverage report (now saved, `materials/coverage.md`), and from steps 4–6 sessions, answers'
notes, activities — and nothing told them not to quote. Neither implementer nor the reviewer caught
it. **Decided (Avin):** both layers —
1. **the rule**, in the root `CLAUDE.md`, the classifier and §8.7: cite by locator, own words, at
   most a short quoted phrase;
2. **the check**, in `classkit doctor` (only a machine with the full text can make it): any
   committed course Markdown file sharing **12+ consecutive words** with a private full text is an
   ACTION naming the file, material and anchor; the course log is included; skipped, and said so,
   where no full text is present.
Cost: catches verbatim copying only; 12 is a first guess; a few seconds and ~150 MB on a book-sized
text. 294 tests (+5). Review nits: (1) the deletion is already through `write.remove()`; (2) a
globally-ignored `.gitignore` is caught only by `doctor` — the stated cost of D-041.

## D-043 — The syllabus is its own milestone; approvals; one verb scheme for commands
**Date:** 2026-10-03 · **Status:** locked (design) — spec §3.1, §5.1, §5.2, §8.2, §8.9; ledger D-043

Context: Avin re-oriented Core (2026-10-02): finish the spec incrementally **in the order a teacher
can check it**, stopping to build and test on a real course; agents are the point, scripts and
corner cases are not; the teacher manages consistency, as before the framework. Claude agreed, and
named its own share of the drift (turning each finding into a mechanism). First increment: the
syllabus, because it is established — and often uploaded to the university — before any unit.

Decided so far (Avin):
1. **A separate command for the syllabus, `/plan-syllabus`.** It drafts, revises and approves the
   whole syllabus: goal, Course Outcomes, the unit map (D-040), every descriptor field.
   `/plan-units N…` then plans unit objectives against it. **Supersedes D-029's "one flow"**: its
   reason (outcomes and objectives drifting apart) no longer holds once D-040 put the unit map in
   the syllabus and made unit objectives incremental.
2. **Grading may be drafted by the agent.** `assessment` is no longer "reserved, leave empty in
   Core": the agent proposes a grading scheme (from the old syllabus, or by asking); nothing
   validates its content; approving or editing it is the teacher's responsibility. Cost: the
   Assessment phase's later structure may require converting what was written freely.
3. **Approval is recorded in the approved file itself** — a status, the date and a hash of the
   content at approval — and **`classkit status`** assembles the course's overview from those;
   every command shows it at start. Chosen over a separate progress file (b over a/c), which would
   duplicate state and drift. The hash lets the overview say "approved 5 Oct — edited since"
   instead of un-approving behind the teacher's back. Unit states are decided with the unit steps.
4. **One meaning per verb.** *ingest* — read the materials; *plan* — what is taught and in what
   order (`/plan-syllabus`, `/plan-units N…`); *design* — how students learn it
   (`/design-unit N [session K | quiz | class]`, a part revisable alone); *review* — an independent
   critique (`/review-syllabus`, `/review-unit N`); *build* — something produced for others
   (Exports: `/build-gem`, later the syllabus PDF and slides). **`/write-items` is retired from
   Core** (the entry quiz is `/design-unit N quiz`); writing homework and exam items returns with
   the Assessment phase. A study session has no command of its own.
5. **Best effort, not a form (Avin).** The agent drafts as well as the evidence allows; the teacher
   edits in conversation or by hand; approval may come by hand, in conversation or at a command's
   gate; **downstream works with what is approved, even if not 100% consistent** — `validate`
   reports, nothing waits; an unapproved syllabus makes a command ask, not refuse.
6. **Front matter holds what tools or agents use; body sections what only people read.** D-032's
   `level`, `course_type`, `offered`, `teaching_methods` move to body sections (unbuilt, unused);
   the agent mirrors the institution's form (old syllabus, else a default skeleton); it always
   proposes an AI-use policy where AI study paths are used. Cost: body sections are unchecked; a
   future PDF export works from Markdown sections.
7. **`/plan-syllabus` runs in four gated steps:** evidence and open questions → a full draft →
   revision rounds in conversation → approval (`classkit approve syllabus`, hash recorded);
   `/review-syllabus` optional. **Uploading to the university**: copy from `syllabus.md` for now;
   a formatted document stays in Exports.

**The re-oriented process (Avin, 2026-10-02/03):** the remaining Core spec is written in increments,
in the order a teacher can check them — syllabus, then units, then the unit's design — each one
specified, built in a fresh session, and checked by Avin **on a real course**, the agents' output
judged by him and the prompts revised. New validation rules only where the real course shows a
need; already-designed unbuilt rules are parked, not cut. One independent review at the end of Core,
not per increment.

## D-044 — Commands, agents, skills: what goes where; the chat revises; `approved.date`
**Date:** 2026-10-03 · **Status:** locked (design + implemented) · sources: Avin's question
("commands vs agents keep confusing me"), `reviews/impl-gaps-step-3-syllabus.md`

Avin asked to see the command/agent split in line with Claude before the teacher-facing tools grow.
Claude laid it out (a command is the procedure in the teacher's conversation and can hold gates; an
agent is a worker with a fresh context and its own tools that cannot talk to the teacher; a skill is
craft either can load) and named where it was loose — including that commands, like agents, can be
started by Claude Code itself when a request matches (`plan-syllabus` appears among the skills).
Decided (Avin):

1. **What goes where.** Command = procedure, gates, writing, logging, and the revisions made with the
   teacher. Agent = work needing a fresh context (heavy reading, a first draft, a structural rework)
   or independence (the critic); it returns, and the command writes. Skill = the craft, loaded by the
   chat and the agents, so all work to one standard. Every description names its command. Spec §2.1.
2. **The agent drafts; the chat revises.** An agent re-sent for every revision starts cold and loses
   the conversation's nuance; the chat has it. Applied to the just-built syllabus increment:
   **`writing-a-syllabus`** skill (the craft moved out of `syllabus-designer` and the critic's
   syllabus section, into one place); `syllabus-designer`'s `revise` task became **`rework`**, for
   structural changes only; `/plan-syllabus` step 3 — the chat loads the skill and revises itself;
   `course-critic` loads the skill for `/review-syllabus`.
3. **Gap report ⚑, accepted:** G-1 — `approved.on` renamed **`approved.date`**: YAML 1.1 reads a
   bare `on` as `true`. Claude's spec error, the same trap as `off` in step 2a, walked into again; an
   old `on:` record is still read. G-2 — the unit map's `evidence` locators are checked by
   `material_locator_in_text` (warn): the one place code beats a prompt is catching an invented
   reference. The rest of the report accepted as built.

320 tests (+2).

## D-045 — The teacher works in the chat; the chat runs `classkit`
**Date:** 2026-10-03 · **Status:** locked (design + implemented)

Avin asked whether every `classkit` command must be run in a terminal: in his hand tests he preferred
to work only in the chat. Claude's view: the chat can run any of them (its Bash tool), and should be
the default — it reads the output and explains it, which is the framework's premise. Found: the docs
were terminal-first, nothing told the chat how to run `classkit` (`.venv`), and no permission rules
existed, so every check prompted. Costs named: the chat may summarise findings away (→ a "report
faithfully" rule); the first `git clone` stays outside. **Decided (Avin):**
1. **Principle: the teacher never needs the terminal** — spec §5.2, the root `CLAUDE.md`,
   `GETTING-STARTED.md` (a "You work in the chat" section; setup and scaffold as requests).
2. **The root `CLAUDE.md` tells the chat** how to run `classkit`, to report every alert and error
   and count the warnings, and to show the full output on request.
3. **`.claude/settings.json` pre-allows read-only commands** — `validate`, `status`, `doctor`,
   `ingest --preflight`, `mode` alone; anything that writes still asks.
4. **`dev/MANUAL-TESTING.md`**: a "work in the chat" convention for every section; the syllabus
   section rewritten that way (and its stale "nothing checks the evidence locators" corrected, D-044).

## D-046 — The units increment: what a planned unit holds; unit states
**Date:** 2026-10-03 · **Status:** locked (design) — spec §3.1, §5.1, §8.2, §8.4, §8.9; ledger D-046

The second increment of the re-oriented Core (D-043). Decided with Avin:
1. **`difficulties`, optional** — what students find hard in the unit. Avin: in a newly flipped
   course the teacher may not know them yet; planning continues without. The agent may **propose**
   classic ones for a well-known subject, recorded only if the teacher accepts and marked
   `origin: proposed` (vs `teacher`), so the quiz and class-hour agents know which are guesses.
2. **Two unit states, the syllabus's mechanism:** *planned* (objectives approved at `/plan-units`)
   and *designed* (the whole unit approved at the end of `/design-unit`, the hash over unit.md,
   sessions, in-class and entry-quiz items). *Not started* = on the map, no directory. Review is not
   a state; nothing is blocked by state. One approval per milestone, over per-part approvals.
3. **Re-mapping the materials' unit hints (D-039) moves to `/plan-syllabus`**, an optional step
   after the map is approved — the map now lives in the syllabus.
4. **`unit_map_mismatch` (warn) is built now** — a unit's number and title live in the map and in
   `unit.md`; the one place duplication makes drift likely. A map entry with no directory is *not
   started*, not a mismatch.
5. **`planning-units` skill** (D-044): objectives, sequencing, load, difficulties; loaded by
   `curriculum-architect` (rewritten read-only, reading `ingested/` and `coverage.md`), the chat
   revising, and the critic.
Also: retiring `/write-items` and `/design-unit N [part]` move to the design increments.
6. **Coverage alerts (Avin):** `objective_maps_to_outcome` (alert) is built with this increment — it
   fires exactly when `/plan-units` writes objectives; `outcome_coverage` stays **parked** — a
   completeness rule that can say nothing until every unit is planned, and it needs D-033's
   completeness mechanism first. Then: the units build, one independent review of the syllabus and
   units builds together, then Avin tests both on a real course (syllabus; planning the first units).

## D-047 — Step 3 finalized for the teacher's check: review outcomes
**Date:** 2026-10-04 · **Status:** locked (design + implemented) · sources:
`reviews/impl-gaps-step-3-units.md`, `reviews/impl-review-step-3.md` (Gemini, syllabus + units)

The units increment was built (Session 40) and one independent review covered both the syllabus
and units builds. Claude's check of the review: its "blocking" finding (two waits in one step) is
real but overstated — a muddled structure, not a correctness bug; its nit (unit-map evidence
unchecked) was stale — D-044 had built it. Avin approved the consolidated fixes:
1. **Step 2 split into 2a / 2b** in `/plan-syllabus` and `/plan-units`: 2a asks before writing over
   the placeholders and ends the turn; 2b writes, validates, fixes what it caused, shows, waits.
2. **G-1 — `classkit approve unit N` requires `--stage`.** The default "next stage" made a second
   "approve unit 3" mark a placeholder unit *designed*. Changes §8.9's "defaults to the next one".
   The chat picks the stage from the status and asks if unsure.
3. **G-2 — `objective_coverage` is skipped for a unit whose recorded stage is *planned*.** It asks
   whether guiding questions address each objective — no answer before design; an alert that
   always fires in that state trains teachers to ignore alerts (D-033). Cost: one rule depends on
   state.
4. **G-4 — the scaffolded unit's placeholders name `CO1` only**: every real syllabus has a CO1, so
   `scaffold unit` alone never raises `outcome_reference`.
5. **G-3 kept as built** (step 5 asks the teacher which hints they set; no provenance field — a new
   mechanism for a low-stakes hint). G-5 … G-11 accepted as built.
353 tests.

## D-048 — Avin's real-course test of steps 0–3: what ingest missed, and what the teacher decided
**Date:** 2026-10-05 · **Status:** locked (design) · sources: `reviews/TEACHER-TESTING-ingest.md`

Avin ran steps 0–3 on his real course (last year's BGU syllabus, four decks, CLRS 4e, its Instructor's
Manual, his annotated publisher lecture notes): an approved syllabus and two approved unit plans,
nothing invented that survived review, every checked locator right, the gates held. Claude triaged
the report: ~25 **plain fixes** (ligature repair and a garbled-text probe, deck titles from slide 1,
the `links.md` template contradicting D-040, every teacher answer logged and the critic saying "not
in the evidence or the log — confirm" rather than "invented", questions one at a time, and more) —
handed to a background implementation; and five **decisions**, taken with Avin:

1. **The teacher's PDF annotations are extracted** — highlights (the text under them), comments,
   stamps — as a block after each page's text, not inline marks. For a private material, only into
   the local full text; the committed index gets per-page counts only. Reported per file in "Check
   these extractions". (The hand test's top finding: 140 highlights and 16 comments in one chapter,
   the teacher's scope and level signal, seen by no agent.)
2. **`roles: [scope, reference]`** on materials (Avin: a material may be both). `scope` = the
   teacher's material that sets what and how deep; `reference` = the fuller source. Proposed by the
   classifier, confirmed at gate 3. `/plan-units` checks a `scope` material reaches each unit, else
   says "book only — scope not confirmed" and offers to wait or plan provisionally (what Avin chose
   by hand for U07). Chosen over a course-level setting, which cannot say *which* files are the notes.
3. **`accepted:` may name one item** (`id:`); without it, the whole file as before. Cost: rules
   report a structured item id, a one-time change across rules.
4. **Two credit systems: no field** (a). By D-043's rule nothing uses the second figure; it belongs in
   the body's workload section. One line in `writing-a-syllabus`. (b), an `equivalents` field, waits
   for a syllabus export that would read it.
5. **`code` optional** (schema and scaffold; nothing uses it; `/plan-syllabus` asks) and **placeholders
   reported by `classkit status`**, not `validate` (unfinished ≠ inconsistent, D-033/D-043).

**Deferred to the design increments** (open questions Q-032, Q-033): home study that crosses a week
boundary; a class meeting repeated for groups, the weekly TA session, protective quizzes.
**Declined:** `status` cross-checking approval hashes against the log (restoring files outside the
tools is rare; the log is history, not state).
6. **No `--language` scaffold option (Avin, b).** The plain-fix build had added one; it conflicts with
   D-001 (English only, for now) and would invite a value no agent or template handles. Removed; the
   comment on `language:` in `course.yaml` stays, saying what it will control and that other
   languages are deferred, not rejected. Hebrew comes back as one decision when wanted.


## D-049 — The framework ships as a Claude Code plugin, Class Agent Kit (retires D-009 and D-034; amends D-014 and D-045; resolves Q-031)
**Date:** 2026-11-02 · **Status:** locked (design), with the open items listed below · sources:
`reviews/plugin-migration-assessment.md`, `reviews/plugin-spike.md`, `PLUGIN-MIGRATION.md`, `PLUGIN-LOG.md`

The assessment of 2026-10-11 recommended moving the framework into a Claude Code plugin, gated on a
trial. The trial (Phase 1, checks C1–C7) passed: Gate 1 was **GO** on 2026-10-31. This records the
choices it settled and the costs accepted with them.

**What a teacher receives.** A plugin, `class-agent-kit` (display name "Class Agent Kit"), from a
marketplace — `agent-based-class`, a provisional name. A course repository holds only the course
(`course/`), its Claude Code settings (`.claude/settings.json`) and whatever the teacher adds; it no
longer carries the framework. The plugin lives in `plugin/` of the development repository, so `dev/`,
`tests/` and the developer's `CLAUDE.md` are never shipped (assessment §6.8).

1. **Install once per computer** (finding 14). A course does not pin a plugin version: a marketplace
   added for the whole computer overrides a course's pin, and the desktop app's own Add marketplace
   adds it that way. Versions move by release; at session start the plugin compares its version with
   the marketplace's — and, once a day, with the version GitHub publishes — and offers the update,
   never updating without the teacher's word (built). **Cost, accepted (assessment §5.3):** a course is
   not held on one version, so `classkit validate` gives "the same answer on every clone" only between
   clones with the same plugin version, and a teacher and a TA may differ. Mitigation, not a guarantee:
   the course records the version that last wrote it — in its log, a line per entry (built, Phase 4)
   — and the plugin warns when the running one is older; changes stay backward compatible; every release has a changelog entry.
2. **`classkit` runs from the plugin (assessment §6.1, option B).** `bin/classkit` is a plain command
   while the plugin is enabled; a SessionStart hook builds the dependency venv once, in the plugin's
   data folder, and publishes it through `CLAUDE_ENV_FILE`. Prompts and tooling are always the same
   version. Prerequisites: Python 3.10 or later, and on Windows Git for Windows (Git Bash); a missing
   Python is named to the teacher. Teachers use the plugin in **Claude Code** — the terminal or the
   desktop app — since claude.ai and Cowork do not install a plugin with a `bin/` (to be confirmed).
   **Confirmed for claude.ai (2026-12-10):** `claude plugin validate` (CLI 2.1.341) warns that
   claude.ai refuses a plugin with files in `bin/`, though Claude Code loads it, so `--strict` fails
   on it. `bin/` stays. Cowork is not confirmed.
3. **The always-on rules come from a hook, not a `CLAUDE.md`** (assessment §6.2). `rules/core.md`
   (under Claude Code's 10,000-character limit) is injected at session start wherever `classkit` finds
   a course, and nowhere else; the long reference is the `course-reference` skill. The teacher's own
   `CLAUDE.md` is theirs. A course created mid-session has no rules until a new session, so creating
   one (`/class-agent-kit:new-course`, or `classkit scaffold course`) ends by saying so.
4. **The course repository's settings are scaffolded** (amends D-045). `classkit scaffold course`
   writes `.claude/settings.json` beside `course/`, create-only: the read-only `classkit` commands
   allowed without a prompt, and the PowerShell tool off, so that on Windows `classkit` runs through
   Bash. `enabledPlugins` and the marketplace join it once the repository's home and the marketplace
   name are settled.
5. **Names are namespaced** (assessment §5.4, §6.6): commands `/class-agent-kit:<name>`, agents and
   skills `class-agent-kit:<name>`. The command-line tool stays `classkit`. Any rename of the plugin
   is decided before the namespacing pass (Phase 5), which writes the full name everywhere; a test
   then checks every prompt names the plugin as `plugin.json` does.
6. **A teacher customizes through the course, never by editing the plugin** (amends D-014; reframes
   Q-007). Updates replace the plugin's folder and never touch the course repository. What a teacher
   may change there: `course.yaml` (`rules:`, `time_constants:`), `accepted:` in a file, their own
   `CLAUDE.md`, commands, agents and skills in `.claude/`, and **their own methodology** in
   `course/methodologies/`, which `classkit` reads before the plugin's (D-011 kept true; a file with
   the plugin's name is warned about, `methodology_replaces_framework`). A change to the plugin
   itself goes to its repository as an issue or a pull request.
7. **Agents are testable** (assessment §4.4). `classkit` runs inside `claude plugin eval` (C2, Linux),
   with the plugin's `bin/` on the path and the venv where the sandbox can read it
   (`EVAL_CLASSKIT_DATA`). An eval suite and CI on Windows, macOS and Linux are Phase 7.
8. **A teacher may replace a plugin agent, and may add their own** — decided in principle
   (2026-11-02, by the developer; closes two of the open items below). **How** is decided in a phase
   of its own, **Phase 11** (2026-11-05); what follows is the proposal it starts from, not a design
   that is settled. **Replacing:** `agents:` in `course.yaml` maps a
   plugin agent's name (`lesson-planner`) to the teacher's agent; a plugin command that would send its
   agent sends the teacher's instead. The command keeps the procedure — its gates, writing through
   `classkit write`, logging and the final `classkit validate` — so the overwrite guard (invariant 5)
   and the validator hold whatever the replacement does. `classkit validate` checks the map: a key that
   is not a plugin agent is an error (it names something that does not exist); a value not found in
   the course's `.claude/agents/` is a warning, since it may be the teacher's user-level agent.
   `classkit status` lists the replacements. **Own agents:** allowed, with no block and no prompt.
   They cannot shadow a plugin agent, whose name is namespaced (`class-kit:<name>`), and a plugin
   command runs one only through `agents:`. **Costs named so far:** a replacement gets no plugin updates —
   when an agent's contract changes, the teacher's copy drifts silently, so the changelog names every
   agent whose contract changed; replacing `course-critic` gives up the critic's independence, which is
   the teacher's right (D-014) and is shown by `status`; a same-named agent of the teacher's (an
   un-namespaced `lesson-planner`) can make "use the lesson planner" in conversation ambiguous. Phase
   11 decides the mechanism — this proposal or another — and then builds it. Phase 5 (names in full)
   was done without it, so Phase 11 goes through each command's dispatch again.

**Retired:** D-009 (a course repository as a clone of the framework, kept up to date by merging) —
replaced by a marketplace install; D-034 (the two hats, `classkit mode`, `dev/.developer`) — the
problem no longer exists, removed in Phase 6. **Amended:** D-014 (the course side stays sovereign but
holds only the course; "edit freely" becomes the mechanisms in 6), D-045 (the pre-allowed read-only
commands move into the course's settings, 4). **Resolved:** Q-031 — a plugin in a subdirectory gives
teachers a clean artifact while spec, ledger and code stay in one repository and one commit.

**The repository.** Development continues in `shiraradshilo/agent-based-class-plugin` until Phase 5,
then moves to its long-term home (open, below); `BGU-CSE/class-framework` stays as it is for now.

**Open — to be decided:**
- ~~Where the repository moves; public or private~~ — **decided 2026-11-02: its own repository, public;**
  **since 2026-11-05 `BGU-CSE/class-kit-plugin`.**
- ~~How development runs there~~ — **decided 2026-11-05:** work lands in `dev`: the owner pushes to
  it, everyone else opens a pull request into it, from a branch or a fork. `main` is protected and
  takes only releases — a pull request from `dev` with the version and a changelog entry — and stays
  the default branch, because an install follows it. An urgent fix branches from `main`, is released,
  and is merged back into `dev`.
- Course-local templates, read before the plugin's (as the methodology is).
- ~~The marketplace name~~ — **decided 2026-11-05: `class-kit`** (D-050).
- The empty `policies/` folder every course gets: remove it, or give it a use.

---

## D-050 — The plugin is Class Kit; commands are plan, build, review; `/design-unit` becomes `/build-unit` (amends D-043 and D-049)
**Date:** 2026-11-05 · **Status:** locked (design + implemented) · sources: the developer, before the
repository's move; `PLUGIN-LOG.md` session 21

Decided before the move to the new repository, while every install has to be made again anyway.

1. **The plugin is `class-kit`** (display name **Class Kit**), and its marketplace is **`class-kit`**:
   the install id is `class-kit@class-kit`. It was `class-agent-kit@agent-based-class`. The command
   the plugin ships keeps its name, `classkit`, and so does the Python package.
2. **Commands follow one verb scheme: plan, build, review.** `/design-unit` becomes **`/build-unit`**
   — the verb *design* (D-043: how students learn it) becomes *build*, which D-043 kept for exports
   (`/build-gem`); both now mean "produce it". `/new-course`, `/ingest` and `/write-items` keep their
   names: they set a course up or read its materials, which is not planning, building or reviewing.
3. **A unit's stage `designed` becomes `built`** (`classkit approve unit N --stage built`, `classkit
   status`), so the command and the state it records use one word. A record with the old name is read
   as `built`, and `--stage designed` still works: a course approved before 0.3.0 keeps working.
4. **Names in full** (Phase 5): everything a teacher or Claude reads names a command
   `/class-kit:<name>` and an agent `class-kit:<name>`; a test holds the plugin to it. The development
   documents keep the short names.
5. **The two hats are gone** (Phase 6): `classkit mode`, its hook, its marker and doctor's line,
   as D-049 already retired D-034.

**Costs, accepted.** Every install is made again (remove the old marketplace, add the new one,
install `class-kit@class-kit`). A plugin older than 0.3.0 reports a course approved as `built` as a
schema error — from 0.2.1 on, the course-log note asks the teacher to update first, and not to "fix" it. The course
logs and history keep the old names (`/design-unit`), which are history. The `dev/` documents stay as
they are, names and test reports included, though the repository will be public.


## D-051 — `/plan-syllabus` becomes `/build-syllabus`; `/plan-unit` plans one unit; *export* for exports (amends D-043, D-046 and D-050)
**Date:** 2026-11-16 · **Status:** locked (design + implemented) · sources: the developer, with the
co-developer's agreement; `PLUGIN-LOG.md` session 26

1. **`/plan-syllabus` becomes `/build-syllabus`.** The verbs now say how many steps a thing takes:
   *plan* only where a *build* of the same thing follows (`/plan-unit` → `/build-unit`,
   `/plan-homework` → `/build-homework`); a thing made in one command is *built*. The syllabus is
   made in one command, so it is built. D-043's reading — *plan* is **what** is taught, *build* is
   **how** — no longer holds for the syllabus, which is *what* and is built.
2. **`/plan-units N…` becomes `/plan-unit N`, and plans one unit** (amends D-046, which planned "the
   units named, a few at a time"). Given several numbers, it says so, plans the first and names the
   next run. One unit per run is one plan, one diff, one log entry and one approval — the same shape
   as `/build-unit N`, and the teacher never answers questions about two units at once.
3. **A command that makes a file for use outside the course uses the verb *export*** (the Gem, the
   syllabus document, slides — none built as such). `/build-gem` and `/write-items` keep their names
   for now; they are renamed, if at all, when their own work is taken up.

**Costs, accepted.** Planning several units takes several runs, and each run reads the course and
sends the agent again; the agent no longer writes a note on how the units planned together fit
(order, shared prerequisites, load from week to week) — it still compares a unit with the units
already planned. A teacher who types an old name gets no command; the course logs keep the old
names, which are history, and so do the `dev/` documents other than the specification and
`MANUAL-TESTING.md`. Both renames reach courses at the next release.

## D-052 — A session students may start a week early is said in prose (resolves Q-032)
**Date:** 2026-11-16 · **Status:** locked (design + implemented) · sources: the developer;
`PLUGIN-LOG.md` session 26

Avin's real-course test (D-048) wanted a light unit to absorb part of a heavy one: students who
finish unit N's sessions may start unit N+1's first session the same week. Three ways were weighed —
a session flag (`may_start_early`), a per-week load check, or prose. **Prose:** the session's body
says, in a sentence the student reads, that it may be started a week early; the study-session
designer writes it when the teacher asks; nothing reads or checks it.

**Costs, accepted.** No tool can see the arrangement: a later export cannot show "available from
week 2" without parsing prose, and the per-unit checks stay as they are — a unit with a different
number of sessions still gets `session_count`, which the teacher accepts with a reason. A field can
be added later without changing anything written now; a per-week check would need a model of weeks
the framework does not have (not even the unit-level sum of Q-027 is built).

## D-053 — How the class meeting really runs is prose the lesson planner reads (resolves Q-033)
**Date:** 2026-11-16 · **Status:** locked (design + implemented) · sources: the developer;
`PLUGIN-LOG.md` session 26

Avin teaches the same hour three times to groups of about forty, his students have a weekly TA
session, and the course uses protective quizzes (D-048). Three ways were weighed — a class-format
block in `course.yaml` (meetings per week, group size, TA minutes), prose the planner reads, or
leaving it. **Prose:** the syllabus's *teaching methods* section says how the meeting runs; the
lesson planner reads it and plans for that room (an activity for forty, practice moved to the TA
session, a quiz item one group may pass to the next); `/class-kit:build-unit` asks the teacher once,
before the class step, when the syllabus does not say. **Protective quizzes** are grading, so they
belong to the Assessment phase; nothing here covers them.

**Costs, accepted.** No tool can read an exact group size or meeting count: a later workload check
cannot add the TA hour, and `status` cannot show the format. In exchange the facts live in one
place — a block in `course.yaml` would repeat what the syllabus already says, and the two could
drift. A block can be added later from the same prose.

## D-054 — An id shown to the teacher carries its name
**Date:** 2026-11-21 · **Status:** implemented, open to review · sources: `PLUGIN-LOG.md` session 28

In the `/class-kit:build-syllabus` test the chat showed ids — `M0006`, `CO6` — that the teacher could
not read. One rule in `rules/core.md`, after the ID conventions: whenever an id is shown to the
teacher, its name stands beside it the first time it appears in a message, taken from the file that
defines it — `M0006 (Unit 4 slides — Divide and Conquer)`, `CO6 (analyse running times)`; never an id
alone in a table or a question the teacher must answer. Files are unchanged; ids stay the contract
between files and tools.

**Costs, accepted.** Longer messages; the rule is a prompt, so nothing enforces it. In the test that
followed it held almost everywhere (a range such as `CO1–CO7` was once shown bare). An index per folder
(Q-034) would serve the teacher who opens the files herself; this rule serves only the chat.
**Extended 2026-12-10**, after the quiz test showed item ids bare in headings, guiding questions bare
in a list and difficulties by a number the chat gave them: the rule has an item's example (its name
is what it asks), names headings and lists, and says a difficulty is named by its words.

## D-055 — A syllabus review is logged, as a unit review is
**Date:** 2026-11-21 · **Status:** implemented, open to review · sources: `PLUGIN-LOG.md` session 28

`/class-kit:review-syllabus` logged nothing when the teacher changed nothing, while
`/class-kit:review-unit` logs every review. In the test, findings the teacher kept for later would
have been lost when the conversation ended. `/class-kit:review-syllabus` now logs the review once the
teacher has answered — the findings, what is fixed and what is kept, and why — even when nothing
changes; fixes are still logged by `/class-kit:build-syllabus`. The specification says both reviews
are logged.

**Costs, accepted.** One more log entry per review, including reviews that change nothing.

## D-056 — The entry quiz comes in versions, from settings the teacher confirms (resolves part of Q-040)
**Date:** 2026-12-10 · **Status:** implemented, open to review · sources: a design meeting;
`PLUGIN-LOG.md` session 29

The same hour is taught to several groups, so a quiz seen by the first group reaches the next
(Q-040). In the test the versions were a note in the quiz activity, and nothing checked them. Decided:

1. **Settings.** The methodology's `in_class.quiz`, which a course overrides key by key in
   `course.yaml`. `question-driven-25`: 3 versions (`groups`, one per group that meets separately),
   2 items per version, 5 minutes, `multiple-choice` (one correct choice) with 4 choices, an
   "I don't know" choice, and the export's defaults (`script: true`, `slides: pptx`).
   `/class-kit:build-unit` asks the teacher to confirm them on the course's first quiz and writes the
   answer into `course.yaml` with every key, so a later change to the methodology does not change a
   course silently.
2. **Versions are data.** Each item names its version in `quiz_group`. Within a version the items
   differ in difficulty and every version has the same mix; no guiding question is tested twice,
   and a version's items come from different study sessions. Advisory consistency rules check it —
   `quiz_groups`, `quiz_item_shape`, `quiz_group_balance`, `quiz_topic_overlap`, `quiz_minutes` —
   with `multiple_choice_one_correct` for any multiple-choice item.
3. **"I don't know" is the export's.** It is added to every choice item when the settings ask for
   it, and is never in the item file and never correct, so an item's choices stay its real ones.
4. **The export** (`/class-kit:export-quiz`). The questions are shown on the board; per version,
   slides: the form's QR code, then its items two to a slide, never the key — PPTX, HTML or PDF, each
   page a 16:9 slide (a PDF is the HTML printed by Edge or Chrome, else the PPTX by LibreOffice).
   The form is an **answer sheet**: "Question 1", "Question 2" with the choices' letters and
   "I don't know", keyed from the item files, so Google Forms marks it — one point a question, none
   taken off. An Apps Script the teacher runs once with their own Google account creates the forms,
   or the teacher makes them and gives their links. The forms and the responses belong to that
   account; the plugin holds no Google credentials and never sees a mark. `exports/` is kept out of
   git, in the clone's `.git/info/exclude`.
5. **Still diagnosis, not a grade.** Whether the quiz counts toward the grade is open (Q-046).

**Costs, accepted.** Two steps by hand — running the script and giving back its links. The script is
not run against Google by the tests (only against a stub), so one real run is still owed. The script
holds the answer key. The forms collect a typed email, not a verified one. An item changed after its
forms were made needs new forms. A unit's quiz grows to six items for the teacher to review. A unit
built before this has no `quiz_group`, so the rules warn there until its quiz is rebuilt.

## D-057 — The Home Session Companion: a page that teaches each Guiding Question
**Date:** 2026-12-17 · **Status:** stage 1 implemented; stage 3's server and publishing implemented
(2026-12-19); open to review · sources: a design meeting; `PLUGIN-LOG.md` sessions 30–31

A unit's study sessions say *where* each Guiding Question's answer is found — a slide, a page of the
book. Students were asked to follow that alone, and a design meeting asked for a page that teaches
instead: videos, interactive games, questions on the videos, a check of the time, and a way for
students to rate it. Decided:

1. **A page per unit, after it is built.** `/class-kit:build-companion N`, a command of its own —
   `/class-kit:build-unit` only asks, at its end, whether the teacher wants one. The content is
   `units/NN-slug/companion.md`: one **part** per Guiding Question it teaches, each with its items.
   `classkit export-companion N` makes it a web page, `exports/companion/UNN/`, that runs anywhere.
2. **Every part teaches; the book is a supplement.** A part has a video (with questions the page
   checks), a short text written for it, or a prompt the student copies to the **Companion Agent**
   (the course's public agent repository, run in Claude Code, Codex or the like). A book reference is
   shown only as *Read more*. `companion_teaches` warns about a part that only points.
3. **Videos, four ways**, the teacher's choice per video: they record it; one on YouTube, found and
   opened by the topic researcher; one they have (a file — `classkit add-media` — or a link); or one
   made in NotebookLM from a brief the designer writes, exported as a PDF. A video not there yet is
   `pending` and left out of the page. Video files live in `course/companion/media/`, out of git.
4. **The time is checked** against the session's budget: the companion's minutes for the questions
   it teaches, the others' estimates, the overhead (`companion_time`) — numbers from the methodology,
   never fixed ones (invariant 2). The export reports each video file's real length.
5. **Feedback without a server yet.** A like, a rating and a comment at the end of each part — sent
   to `course.yaml` `companion.api_url` by a fixed contract (spec §8.11), so any server will do.
   Without a server the page shows none of it. The addresses (`site_url`, `agent_repo_url`,
   `api_url`) are asked once per course. Students never configure anything. *(2026-12-20, at the teacher's word: a rating under each
   block and a comment on each question — no like; the contract keeps `vote`. What goes further is
   a text or a prompt, never a bare book reference; no times shown; a colour theme per course.
   2026-12-29: a book reference may stand on the page with its picture, never alone.)*
6. **The page**: one session at a time, light and dark (the student's system setting first, then
   their choice), the videos' language when they come in two, a copy button for prompts. Nothing is
   loaded from elsewhere but the videos it links to.
7. **Stages.** 1 — the above (session 30). 2 — interactive games, which the teacher chose to have
   written as code for each one rather than from templates. 3 — **the students' repository**: the
   plugin builds the Companion Agent once per course, as the course's public repository, and what
   the teacher publishes goes into it — the companion pages (served from it by GitHub Pages), the
   homeworks and, if the teacher wants, the study sessions. Only what is exported for students:
   never an answer or a key (a homework's answers stay out of git, HW-D35), never instructor or
   private material (D-040) — a session's locators become references a student can read, as a
   companion's `see_also` already does. Who creates the repository and turns on Pages — the plugin
   with the teacher's GitHub sign-in, or the teacher — is the teacher's choice, asked then; either
   way the plugin needs push access, and every publication asks first. `site_url` and
   `agent_repo_url` then name one repository; whether `course.yaml` keeps both fields is decided
   then. Stage 3 also has the agent's logs, whose content is Q-047. Until the agent exists, a page's
   prompts tell students to use any AI assistant. **The server, too:** the plugin proposes a
   Cloudflare one — a Worker and a D1 database on the teacher's free account, which the teacher
   creates; the plugin signs in with the teacher's consent and deploys it, asking first. A teacher
   who has another server describes it; the plugin analyses it against the contract, recommends, and
   works on the teacher's choice. The contract stays open: whatever server, only `api_url` changes.
   **Built (session 31):** the server (`classkit server deploy`, `check`) and the pages'
   publication (`classkit publish-companion`); the agent in the repository, the homeworks and
   sessions published there, and the agent's logs are still to come.

**Costs, accepted.** A companion's text, prompts and questions replace the book for the student, so
their correctness matters more than a locator's: the critic checks them against `rests_on`, and the
validator cannot. The questions' keys are readable in the page — practice only, never an assessed
item. Video files are out of git, so a colleague's clone has the page without its videos. A YouTube
video does not play in a page opened from a file (it shows as a link). Games written as code for each
one must each be tested, and may break mid-semester. The feedback contract is fixed before any server
exists. Student comments, and later logs, are student data: the teacher must tell students what is
collected, and may need the university's agreement. The students' repository is public and keeps
its history: a file published by mistake stays readable after it is deleted, so the export, not the
teacher's care, must keep answers and private material out. A server the plugin deploys needs
Node.js (for Cloudflare's `wrangler`), which the plugin did not need before, and ties a part of the
plugin to one vendor's tools, to be kept working when they change.

---

## D-058 — The AI Mentor and the students' repository: list, approve, push
**Status:** locked · 2026-12-30 · Builds on D-057 (stage 3), D-040, HW-D35

The Companion Agent is built, under the name students see: the course's **AI Mentor**.

1. **One set of rules**, `course/mentor/AGENTS.md`, for every unit — not a file per unit. A prompt from a
   companion carries its own question, and `materials.md` lists what is published. `AGENTS.md` is read by
   Codex, Cursor, Copilot, Antigravity and Claude Code; a one-line `CLAUDE.md` and
   `.gemini/settings.json` point older Claude Code and Gemini CLI to it. No `GEMINI.md`: Antigravity adds up every
   rules file it finds, and would read the rules twice.
2. **Two commands.** `/class-kit:build-mentor`, once: the defaults said in two lines, one approval, then
   the rules built from a template and tried, the repository (created on the teacher's word). `/class-kit:update-mentor`, as often as wanted: look, list, ask, push.
   Commands, not an agent: every step is a gate in the teacher's conversation (D-044).
3. **Folders by type** — `companion/`, `sessions/`, `homework/` — not by unit: a homework may cover several
   units, and the published companion addresses stay.
4. **One door for documents**, `exports/students/`. Nothing is picked up from the rest of `exports/`,
   where answers and teacher guides are too; a name that says teacher, answers, solution, quiz, exam … is
   refused even there. Claude reads each document before it goes in.
5. **What is pushed is what was approved.** `classkit students list` gives its list a number, a digest of the
   contents; `push` takes the number and refuses when anything has changed.
6. **The README is the teacher's**, but for the part between two marks, generated from what the repository
   holds: how to start the mentor, a table of units with links, the homeworks. Nothing is removed but
   inside a companion's own folder, and the list says what.

**Costs, accepted.** A name check does not read a file: a wrong document under a good name goes out if
Claude and the teacher both miss it, and git keeps it. Students on a chat in the browser must be given
the rules by hand. A student can get round the rules; the mentor is help, not a guard. The clone in
`exports/site/` holds a `CLAUDE.md` meant for students, which the teacher's own Claude could load by
opening files there: the command says not to. `publish-companion` stays, for one page alone.

**Open:** the agent's logs (Q-047); a short prompt for the mentor beside the full one on the companion's pages;
whether `/class-kit:build-gem` is retired.

---

## D-059 — A guiding question asks for understanding; practice goes elsewhere
**Status:** locked · 2026-12-31 · Refines D-010

A **guiding question** asks for an idea the student needs to learn ("Why does merge sort need to divide the
problem?"). A **practice question** asks them to carry something out ("Run merge sort on an array of seven
elements"). A session's guiding questions are never practice questions: home study time is mostly for
learning the material, not for exercising it. Small exercises are welcome under a guiding question on the
companion's page, as long as they do not take its place; practice also belongs in the class hour, the
quizzes and homework.

The test is what the student has at the end: an explanation that holds for any input, or a result for one.
Following a worked example to reach an idea is not practice.

**Where:** the `writing-guiding-questions` skill (the table and the test), which the designer and the critic
both work to; the critic's checks of a unit and of a companion.

**Costs, accepted.** It is a judgement, so no validator rule checks it: a practice question the critic misses
passes. Home study holds less exercise, so skill at carrying out an algorithm rests on the class hour and
homework. Units already built are not checked again by themselves: `/class-kit:review-unit N` does it.

---

## D-060 — The mentor is correct first; the students' repository is by unit; no Gem
**Status:** locked · 2026-12-31 · Refines D-058 (its points 1, 3 and 5), D-057; replaces D-005's Gem

After a review of the first drafts with the course's teacher.

1. **The mentor's goal and its first rule.** A learning companion for the whole course, above all for the home
   sessions. Being rigorous and correct comes before everything else it does, checking in proportion: a proof or a
   running time is worked out again, a simple fact is not. Friendly and patient; no character to play.
2. **How, what, where.** The mentor's rules say how to teach; the published files say what; the companion's page is
   where a student meets it. Objectives, units and the book are no longer copied into the rules: the mentor looks
   them up in the syllabus and in the unit's index.
3. **One file of rules, `agents/mentor.md`, and a short `AGENTS.md` made by code.** `AGENTS.md` holds the few rules
   that must not be missed, and an import: Claude Code and Gemini CLI load the file by it; Codex loads only
   `AGENTS.md`, and Antigravity passes a reference on, so for them it says to open the file. Not split
   further: one coherent file is read, three may not be.
4. **One protocol.** A prompt from the page begins `Home session U02-S04-G2`; `classkit` writes that line and the
   Guiding Question, the same way every time, and `companion.md` holds only what the student wants to do. The ID is
   looked up in `unit2/README.md`. The question stays in the prompt, for a chat that cannot open the files.
5. **By unit** — `unit2/companion/`, `unit2/home-sessions/`, `unit2/slides/`, `unit2/homework/HW01/` — with an index for
   the course and for each unit, all made from one inventory. This reverses D-058's folders by type: a student
   works through one unit at a time, and so does the mentor.
6. **What the plugin did not write, it does not touch.** `.class-kit.json` records what it wrote, with digests. Anything
   else in the way, or edited on GitHub since, is a conflict, replaced only by `--replace` on the teacher's word.
7. **The source is the source.** An exported page carries the digest of `companion.md` and the sessions; the list
   and the publication say when it is old, or not approved.
8. **The critic is the companion's content reviewer:** correctness first, worked out again; findings by severity; what to
   look at first; what was not checked.
9. **No Gem.** The command, the agent and the settings are gone. `kind: gem` in an older course still validates, and
   means `kind: mentor`.

**Costs, accepted.** A published companion's address changes (`companion/U02/` → `unit2/companion/`), with no forwarding:
nothing is in use by students yet. There is no migration of an old repository: the old folders are named, and the
teacher deletes them or starts again. A homework that covers several units is in one of them. In Codex the full rules
load only if the model opens the file. No rule makes a model correct: the mentor and the reviewer can both be
wrong, and the tests check what the files say, not how a model behaves. A document (a PDF) carries no record of
its source: only the date says whether it is old.

---

## D-061 — The students' README and home page say what the course is
**Status:** locked · 2027-01-01 · Refines D-060

The repository's README opens with the course — code, semester, staff, what it is about, how a week works, the
textbook — and the site has a home page, `index.html`, in the companion's own style and theme. Both are made from one
file the teacher owns, `course/students/about.md`, filled from a template; while it is missing or unfilled, from what
`course.yaml` knows. The README links the home page; the units come before the mentor's guide.

**Costs, accepted.** One more file for the teacher to keep, which can drift from the syllabus. A home page made by hand
stays until the teacher says to replace it.

---

## D-062 — The mentor's folder is `AI-mentor/`; only two small files stay at the top
**Status:** locked · 2027-01-01 · Refines D-060 (its point 3)

The mentor's rules are in `AI-mentor/mentor.md` (before: `agents/mentor.md`), a name a student understands, and the README's
first prompt names it. `AGENTS.md` and `CLAUDE.md` stay at the top of the repository: tools look for them in the folder a
student opens, and without them the mentor would be there only in a chat that starts with the prompt.
`.gemini/settings.json` is gone. The next push removes the old files, where they are still the plugin's own.

**Cost, accepted.** Gemini CLI no longer loads the mentor by itself: its student asks it to read the file. A link to
the old address stops working.

---

## D-063 — The mentor's list and the plugin's record are in `AI-mentor/` too
**Status:** locked · 2027-01-01 · Refines D-060, D-062

`materials.md` and `.class-kit.json` are in `AI-mentor/`: no student needs them, and the top of the repository holds only
what a student opens, and the two files the tools look for. The old places are still read, and the next push moves them.

**Cost, accepted.** A course's own `course/mentor/mentor.md`, built before, names `materials.md` without its folder: it is
corrected by hand, or by `/class-kit:build-mentor`. A companion published without a mentor makes the folder for the record.

---

## D-064 — One folder for the companion pages, one for all that is the mentor's
**Status:** locked · 2027-01-01 · Replaces D-060's place of the companion, D-062's place of the entry files

The students' repository has at its top only `README.md`, the syllabus and folders: `companion/` with the site's home page
(`companion/index.html`) and a folder for each unit's page (`companion/unit2/`); `AI-mentor/` with the rules, `AGENTS.md`,
`CLAUDE.md`, `materials.md` and the plugin's record; and `unit2/`, … for the units' documents. What the plugin wrote at the
old places is removed by the next push.

**Costs, accepted.** Tools look for `AGENTS.md` and `CLAUDE.md` in the folder a student opens, so **the mentor no longer
loads by itself**: the README gives a line to paste first in every new chat, and a student who forgets it has an
ordinary AI, which may solve homework. A unit's page is apart from its documents; the unit's index links it. The
site's short address shows the README, not the home page. Published addresses change.
