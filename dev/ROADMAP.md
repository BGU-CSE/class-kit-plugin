# Roadmap

Ordered by risk, not by appeal: each phase exists to find out whether the phase before it was
built on a wrong assumption. Open questions referenced as `Q-nnn` and decisions as `D-nnn` live in
`_devlog/`.

Status: ✅ done · 🔨 in progress · ⬜ not started

---

## ✅ Phase 0 — Content model and tooling

*Commit `d1decee`.*

The contract everything else writes into: JSON Schemas for course, unit, study session, in-class
session, assessment item and methodology; `question-driven-25` as data rather than code; the
create-only scaffold; the validator with its semantic rules; 14 tests.

Built first because agents need a target format. An agent asked to "design a study session" with
nothing to write into produces prose nobody can check, and you cannot tell a good unit from a
plausible-sounding one.

## ✅ Phase 1 — The agent layer

*Commit `cfde55f`.*

Seven agents, two skills, six teacher-facing commands, and `GETTING-STARTED.md`. The design work
runs in the teacher's own Claude Code, inside their course repo.

**Written but unexercised.** No real course has been built with it.

## 🔨 Build plan — vertical slices, Core first (D-022)

We design → implement → test → update **one coherent slice at a time**, rather than designing the
whole framework before building any of it. Each slice is finished end to end before the next is
designed, so we reach the implement-and-test loop — where the real risk lives — sooner, and each
later slice is designed against a Core that has actually been exercised rather than against
assumptions.

1. **Core** — *design nearly complete.* Course initiation, syllabus, Course Outcomes, units, and the
   whole learning part: study sessions (guiding questions, `answer`, `est_minutes`, the study-path
   pool) and the in-class hour, **including the entry quiz end to end** — generating its questions
   and producing gradeable quizzes. The bar: Core delivers everything needed to *generate and run*
   the learning phase. Content-model decisions locked as **D-019, D-020, D-021** (see the ledger).
   Remaining design: the two open items beside D-019/D-020, and the minors in Q-027.
2. **Assessment** — homework, programming assignments, exams (**Q-026**); fills the syllabus's
   reserved grading block. **Homework is built** (2026-11-07): designed as a separate module and
   brought into the plugin (HW-D35) — its specification, plan and ledger are in `dev/homework/`
   (`HOMEWORK-SPEC.md`, `ROADMAP.md`); a programming assignment is a homework of Coding items. Exams
   and the grading block remain. Depends on Core's guiding questions. (Entry-quiz items are Core; homework
   and exam items are here.) Also consider **Q-029**: using the entry quiz to check *homework*, which
   would give homework the accountability loop it currently lacks — note the cross-unit referencing
   collision recorded there.
3. **Exports** — the Gem *builder*, PPTX, and the **rendered syllabus** (D-032). "Generate an artifact
   from the designed course." (Gem-as-a-study-path is Core; only the builder defers.) Also consider
   **Q-030**: shipping the Gem as a repository students clone and open with Claude Code — read its
   confidentiality constraint before starting.
4. **Metrics** — *later.* Measures to improve a course or its activities, once Core has been built
   and taught enough to know which signals matter.
5. **Lifecycle** — *much later,* after the course has been taught at least once: the semester arc,
   revision, re-offering.

**How this maps to the risk-ordered phases below:** Core's implement-and-test step *is* "Phase 2 —
First real course"; the **Exports** slice is "Phase 4". Pluggability (Phase 3), Moodle (Phase 5) and
multi-teacher hardening (Phase 6) stay as independent later concerns, unchanged.

---

# Implementation plan — the order to work the ledger

The ledger below is grouped **by decision**, which is right for traceability and wrong as a work
plan. This is the order to actually build it.

**Principle: workflow order outside, layer order inside.** Steps follow the teacher's workflow
(`VISION.md` §5); within a step, work layer by layer — schema → template → validator rule → agent /
command → test — and leave the suite green (invariant 6: a fresh scaffold must validate).

*Why not build layer-by-layer across the whole framework?* Because that defers every agent to the
end, and **the agent layer is the riskiest part** — no prompt in `.claude/` has ever run against real
materials (§9). Layer-first would finish the parts we are most confident about and only then expose
the uncertain one. This is the same vertical-slice reasoning as D-022, one level down.

Each step should end in something runnable and inspectable, not just green tests.

| Step | Delivers | Ledger rows drawn from |
|---|---|---|
| **0. Foundation** ✅ | The overwrite-safe write path. Nothing else — this is deliberately thin. | D-031b |
| **1. Initialize** ✅ | `classkit scaffold course` produces a complete, valid course skeleton *including* `syllabus/syllabus.md`. The teacher's first contact with the framework. | D-021 (schema, template, model, scaffold rows), D-031d |
| **2. Ingest + course log** ✅ — **2a ✅** validation re-classification (D-037) + course log (D-036); **2b ✅** ingest (awaiting independent review and Avin's hand test on real materials) | `/ingest` end to end: pre-flight report, `classkit ingest` (extractors, anchors, manifest, incremental, hand-edit detection), classification and duplicate confirmation, `classkit add-url`, `material_locator_resolves`. Plus the course log — `classkit log` — since ingest is its first user. **Designed** (Q-028 → D-035, D-036). D-037 folded in as 2a, since it reworks the validator ingest's rule lands in. | D-035, D-036, D-037 |
| **2c. The hand test's fixes** — **2c-1 ✅** privacy and `classkit doctor` (gap report `reviews/impl-gaps-step-2c-1.md`); **2c-2 ✅** the rest (gap report `reviews/impl-gaps-step-2c-2.md`); **reviewed ✅** (`reviews/impl-review-step-2c.md`; its outcome is D-042). **Step 2 closes after Avin's re-test** with a fresh course | From Avin's hand test of 0–2b (`reviews/manual-test-step-0-2b.md`). 2c-1: `source/private/` (committed index, local full text), `audience` and `instructor_material_cited`, `course/.gitignore`, `private_material_committed`, `classkit doctor`. 2c-2: D-041 (the self-certifying full text, `course_gitignore_missing`, `write.remove()`, permissions, `.DS_Store`), duplicate detection and link harvesting dropped, `units: all`, `materials/coverage.md`, prose locators, refusal diff, `write --diff`, path kinds, and the plain extraction/UX fixes. Two implementation rounds, **one review after 2c-2**. Rows tagged **[2c-1]** / **[2c-2]** in the D-040 ledger block. | D-040 |
| **2d. The real-course test's fixes** (D-048) — **2d-A ✅** plain fixes (background worktree, reviewed, merged); **2d-B ✅** annotations, `roles`, per-item `accepted:`, `code` optional, placeholders in `status` | From `reviews/TEACHER-TESTING-ingest.md`. Re-test: `MANUAL-TESTING.md` "Step 2d", to be run with unit design. | D-048 |
| **3. Syllabus** — the first increment of the re-oriented Core (D-043) | `/plan-syllabus` (syllabus-designer, best effort, gated), `/review-syllabus`, `unit_map`, `classkit approve syllabus`, `classkit status`. **Built (Session 37).** Rows tagged **[3-syllabus]**. Then the units increment (`/plan-units N…`, `classkit approve unit N`, unit states; rows **[units]**, D-046) — **built (Session 40)**. Next: one independent review of both builds, then Avin checks both on a real course. | D-029, D-032, D-040, D-043 |
| **4. Study sessions** ✅ (built 2026-11-16, not yet tried on a course) | `answer`, `est_minutes`, `defer_to_class`, session-level `paths`, the budget rule, `study-session-designer`, the rewritten `estimating-study-time` skill. | D-019, D-020, D-023, D-025 |
| **5. Entry quiz** ✅ (built 2026-11-16) | `model_answer` rename, `usage` scoping, `unit_has_entry_quiz_items`, `assessment-writer` scoped to the entry quiz. | D-031c, D-031g |
| **6. In-class hour** ✅ (built 2026-11-16) | Optional `guiding_questions` + `reason`, the unmapped-time cap and its course override, `activity_item_reference`, `lesson-planner`. | D-028, D-031a, D-031e |
| **7. Review and gates** ✅ (built 2026-11-16) | `course-critic` updates (estimate honesty, deferral abuse, syllabus judgment), approval gates in every command. | D-025, D-029, D-030, D-031h |
| **8. Docs** 🔨 | Re-derive `README.md` and `GETTING-STARTED.md` **from the spec**. Done once (Session 24) ahead of schedule, because Avin follows `GETTING-STARTED.md` when hand-testing — so it has to be true *now*, not at the end. Revisit as later steps land. | D-028, D-030 rows |

**Step 5 must precede step 6** — that is D-031a: the entry-quiz items have to exist before the lesson
plan can reference their ids.

**A real course can be attempted after step 4** (or step 6 for a full unit). That is the first
opportunity to test against real material, which is where the useful information is.

---

# Implementation ledger

**The design draft is finished first; this ledger is worked through afterwards.** The draft is
finished and implementation has started, working the steps in the plan above. The ledger exists so
that no consequence of a decision is forgotten; tick a row in the commit that lands it.

`FRAMEWORK-SPEC.md` describes the **target** design and reads as if it exists. **This ledger is authoritative
for what actually exists.** Anything still marked ⬜ below is designed, not built; when a row lands,
the matching **(target)** tag comes off §8 of the spec in the same commit.

**Rule:** a decision marked `locked (design)` in `_devlog/01-decisions.md` must have a row here in
the same commit. Add rows as the draft continues; tick them as implementation lands.

Status: ⬜ not built · 🔨 in progress · ✅ done

## D-019 — `answer` field on every Guiding Question

| | Artifact | Change |
|---|---|---|
| ✅ | `schemas/study-session.schema.json` | `answer` on each goal: ~~required, `minItems: 1`~~ **optional — D-037: presence is advisory, checked by the rule below**, items `{kind, ref, note?}`, `kind ∈ textbook \| slide \| video \| article \| web \| other` |
| ✅ | `src/classkit/validate.py` | new rule `answer_reference_present`, severity ~~`error`~~ **`warn` (D-037)** |
| ✅ | `methodologies/question-driven-25.yaml` | list the new rule in `rules:` so other methodologies can re-tune its severity — **not needed**: registered in `DEFAULT_SEVERITY`, which any methodology's `rules:` may override; the file lists only departures (step 4) |
| ✅ | `templates/unit/session.md` | an `answer:` block per goal, with a locator example rather than `TODO` |
| ✅ | `.claude/agents/study-session-designer.md` | write answer locators; invariant 7 applies — no invented section or slide numbers |
| ⬜ | `.claude/agents/gem-builder.md` | tutor *toward* the answer refs; they are the Gem's ground truth |
| ✅ | `.claude/agents/assessment-writer.md` | answer refs are the correct-answer / rubric basis — the agent reads the material at the locators; a key they do not support is one it invented (step 5) |
| ✅ | `.claude/agents/course-critic.md` | judge whether locators are precise and reachable — free text, so not code-checkable |
| ✅ | `.claude/skills/writing-guiding-questions/SKILL.md` | the craft of a good locator; and the escape case (see open item below) |
| ✅ | `CLAUDE.md` | glossary: a Guiding Question now carries prompt + est_minutes + answer — now `plugin/rules/core.md` (step 4) |
| ✅ | `tests/test_course_lifecycle.py` | removing `answer` from a scaffolded goal fires the rule |

**Open item — RESOLVED → D-023.** A required field had no honest filler for a judgment question with
no single locator. Resolution: the escape is `defer_to_class: true` (a pre-class thinking prompt whose
answer is deferred to, and resolved in, the meeting), not a fabricated reference. See the D-023 rows
below.

## D-020 — Study Paths move to the session; `est_minutes` moves to the question

| | Artifact | Change |
|---|---|---|
| ✅ | `schemas/study-session.schema.json` | remove `paths` from goal; add optional session-level `paths`; add `est_minutes` to each goal — ~~required~~ **optional** (D-038): a missing estimate makes the budget rule report the session as *unverifiable* (warn) — the per-question `paths` kept as **deprecated**, read but never summed, with `goal_paths_moved` (warn), so an older session stays valid (step 4) |
| ✅ | `src/classkit/validate.py` | rewrite the budget rule: `sum(goal.est_minutes) + overhead ≤ session_minutes`, **with tolerance** (D-020 calls the estimate approximate, so a hard cliff misreads it) |
| ✅ | `src/classkit/validate.py` | **rename `session_path_feasibility`** — paths no longer enter the sum, so the name now misdescribes the rule — now `session_budget_feasibility` (step 4) |
| ✅ | `src/classkit/validate.py` | retire `_estimate_path` and `path_estimate_missing`; both exist only to derive per-path times |
| ✅ | `src/classkit/validate.py` | `min_paths_per_goal` → a soft per-session minimum |
| ✅ | `methodologies/question-driven-25.yaml` | `study_paths.min_paths_per_goal` → per-session; add the budget tolerance |
| ✅ | `defaults/time-constants.yaml` | keep as an **advisory yardstick**, not a validator input: the designer proposes `est_minutes` from it, the critic sanity-checks against it. Annotate as advisory. (D-025, resolves Q-024) |
| ✅ | `templates/unit/session.md` | goals gain `est_minutes`; session gains a `paths:` pool |
| ✅ | `.claude/agents/study-session-designer.md` | rewrite path/time guidance: estimate `est_minutes` per question, *proposing* it from the advisory constants; propose paths per session (D-020/D-025) |
| ✅ | `.claude/agents/course-critic.md` | **new responsibility:** judge each `est_minutes` for plausibility against the material, using the constants as a yardstick (D-020 open item, resolved by D-025) |
| ✅ | `.claude/skills/estimating-study-time/SKILL.md` | substantial rewrite: drop per-path derivation; describe estimating per question and using the constants as an advisory yardstick — the shared standard for both the designer and the critic (D-025) |
| ✅ | `.claude/agents/topic-researcher.md` | its durations now feed an untimed pool; revisit why it loads the estimating skill |
| ✅ | `CLAUDE.md` | glossary — "Study Path: a candidate route… typed and time-estimated" is now wrong on both counts — now `plugin/rules/core.md`, which already said it (step 4) |
| ✅ | `GETTING-STARTED.md` | `time_constants` is described as load-bearing for the 25-minute check; it no longer is |
| ✅ | `tests/test_course_lifecycle.py` | feasibility tests are written against per-path times |

**The responsibility shift this creates.** The budget is now one teacher-typed number per question.
Code can check that the arithmetic adds up; it cannot check that the numbers are honest. That makes
`course-critic` the **only** check on whether an `est_minutes` is real — and its prompt does not
currently say so. This must be written into the critic explicitly, and stated in `FRAMEWORK-SPEC.md §10`,
or the guarantee silently weakens with nobody owning it. **Resolved by D-025:** the check stays human
judgment, but the critic (and the designer) get the time-constants as an *advisory yardstick*, so it
is calibrated rather than pure vibes.

## D-021 — Syllabus as the top layer; Course Outcomes close the coverage chain

| | Artifact | Change |
|---|---|---|
| ✅ | `schemas/syllabus.schema.json` | **new** — `goal`, `outcomes[]` (`CO1…`, statement, optional bloom), `workload` (credits, credit_system, total_hours), `prerequisites`, reserved `assessment` block |
| ✅ | `schemas/unit.schema.json` | `outcomes: [CO1…]` on each Unit Objective — **optional**, per D-037; landed in step 2a because `outcome_reference` needs it. The unit template sets it on its placeholders — `CO1`, `CO2`, the scaffolded syllabus's two outcomes — since the units increment (D-046) |
| ✅ | `src/classkit/model.py` | load `syllabus/syllabus.md` into the course model — `Course.syllabus` and `Course.outcomes` |
| ✅ | `src/classkit/validate.py` | `SCHEMA_FOR` entry so the syllabus is schema-checked |
| ✅ | `src/classkit/validate.py` | **[units]** `objective_maps_to_outcome` (alert, consistency): an objective naming no Course Outcome. **Parked** (D-046): `outcome_coverage` — a completeness rule, useful only once every unit exists, and it needs the completeness mechanism (D-033) first. The integrity half, `outcome_reference`, landed in step 2a |
| ✅ | `templates/course/syllabus.md` | **new** — Bologna-style default, generic (ECTS is one instantiation, not hardcoded — invariant 2). Scaffolds `CO1`/`CO2` to match a scaffolded unit's two objectives, so the step-3 coverage rules land on a clean skeleton |
| ✅ | `src/classkit/scaffold.py` | write the syllabus into the reserved `syllabus/` slot, create-only (the `syllabus/.gitkeep` it replaced is gone) |
| ✅ | `CLAUDE.md` | `CO1` ID convention; glossary entries for Syllabus and Course Outcome |
| ✅ | `.claude/agents/curriculum-architect.md` | **[units]** sets `outcomes` on the objectives it writes. ~~authors the syllabus~~ — superseded by D-043 (syllabus-designer) |
| ✅ | `.claude/commands/plan-units.md` | ~~the syllabus is part of planning the semester~~ — **superseded by D-043**: `/plan-syllabus` (now `/build-syllabus`, D-051) |
| ✅ | `GETTING-STARTED.md` | the syllabus is a thing teachers edit; the settings section names only `course.yaml` |
| ✅ | `tests/test_course_lifecycle.py` | scaffold produces a valid syllabus ✅; **[units]** `objective_maps_to_outcome` fires when broken; `outcome_coverage` parked |

**Later, not now:** `workload.total_hours` enables a course-scope workload check — all home-study
`est_minutes` + in-class + homework against the declared workload. It needs homework (Q-026) first.

## D-023 — A question has a recorded answer, or is explicitly deferred to the in-class meeting

| | Artifact | Change |
|---|---|---|
| ✅ | `schemas/study-session.schema.json` | `defer_to_class: boolean` (default false) on each goal; `answer` ~~required~~ *expected* unless `defer_to_class` is true — **the rule checks it, not the schema (D-037)** |
| ✅ | `src/classkit/validate.py` | `answer_reference_present` fires only when `defer_to_class` is not set |
| ✅ | `src/classkit/validate.py` | new rule `deferred_question_resolved_in_class` — a deferred goal must be referenced by ≥1 in-class activity, so deferring costs contact time |
| ✅ | `methodologies/question-driven-25.yaml` | severities for both; optional cap on deferred goals per session — defaults in `DEFAULT_SEVERITY`; the optional cap on deferred goals is **not built** — the critic judges overuse (step 4) |
| ✅ | `templates/unit/session.md` | one goal shown with `defer_to_class: true` and no `answer`, picked up by an in-class activity |
| ✅ | `.claude/agents/study-session-designer.md` | default to answerable questions; use `defer_to_class` sparingly, as a pre-class thinking prompt |
| ✅ | `.claude/agents/lesson-planner.md` | every deferred question must be resolved by an activity |
| ✅ | `.claude/agents/course-critic.md` | judge deferrals are genuine thinking prompts, not answer-dodges, and not overused |
| ✅ | `.claude/skills/writing-guiding-questions/SKILL.md` | refine "the question that needs the class hour" — allowed only if deferred *and* resolved in class |
| ✅ | `CLAUDE.md` | glossary: a Guiding Question has an `answer` **or** `defer_to_class: true` — now `plugin/rules/core.md` (step 4) |
| ✅ | `tests/test_course_lifecycle.py` | a goal with neither fires `answer_reference_present`; a deferred goal not referenced in-class fires the new rule |

## D-028 — Activity/guiding-question link relaxed; unmapped in-class time capped

| | Artifact | Change |
|---|---|---|
| ✅ | `schemas/in-class-session.schema.json` | `guiding_questions` no longer required on an activity ✅ (step 2a, as D-037 pedagogical presence); add optional `reason` string ⬜ (step 6) — `reason` added (step 6) |
| ✅ | `src/classkit/validate.py` | `activity_references_guiding_question` → **warn** when empty; still **error** when a referenced id is not of this unit. *Amended by D-037 and built so:* empty → `activity_without_guiding_question` (warn); another unit's id → `activity_references_other_unit` (warn); an id that exists nowhere → `activity_references_guiding_question` (error) |
| ✅ | `src/classkit/validate.py` | new rule `in_class_unmapped_time_cap` (~~error~~ **warn, D-037**): Σ duration of activities with no guiding question ≤ `in_class.max_unmapped_minutes` |
| ✅ | `methodologies/question-driven-25.yaml` | add `in_class.max_unmapped_minutes: 15`; severities for both rules — set to 10 (D-031e) (step 6) |
| ✅ | `.claude/agents/lesson-planner.md` | most activities build on guiding questions; unmapped ones need a `reason` and cost against the cap |
| ✅ | `.claude/agents/course-critic.md` | judge whether an unmapped activity's `reason` is legitimate, and whether the hour leans on the cap |
| ✅ | `CLAUDE.md` | invariant 4 reworded (done in the same commit as the spec) |
| ✅ | `README.md` | "every in-class Activity must reference at least one Guiding Question" is now wrong — the README does not say it (step 6) |
| ✅ | `tests/test_course_lifecycle.py` | an unmapped activity warns ✅; exceeding the cap ~~errors~~ **warns (D-037)** ⬜ (step 6); a foreign-unit reference ~~still errors~~ **warns (D-037)** ✅ — the cap warns (step 6) |

## D-029 — `syllabus-designer` agent

| | Artifact | Change |
|---|---|---|
| ✅ | `.claude/agents/syllabus-designer.md` | **[3-syllabus]** **new** — owns `syllabus/syllabus.md`: goal, Course Outcomes, workload, prerequisites (scope widened by D-043) |
| ✅ | `.claude/commands/plan-units.md` | ~~run syllabus-designer and curriculum-architect as one flow~~ — **superseded by D-043**: `/plan-syllabus` is its own command; `/plan-units N…` plans unit objectives (units increment) — done by D-043/D-046: `/build-syllabus` and `/plan-unit` (recorded in step 7) |
| ✅ | `.claude/agents/curriculum-architect.md` | scope narrowed to the unit map and unit objectives; consumes the outcome list — done by D-046 (recorded in step 7) |
| ✅ | `.claude/agents/course-critic.md` | **[3-syllabus]** syllabus judgment: outcomes that are real outcomes not topic labels, a meaningful goal, plausible workload — run by `/review-syllabus` |

## D-030 — Command interaction protocol

| | Artifact | Change |
|---|---|---|
| ✅ | `.claude/commands/*.md` (all) | stepwise execution with an approval gate per step; announce → produce → show → wait — every Core and homework command; `/build-gem` is the Exports phase's (step 7) |
| ✅ | `.claude/agents/*.md` (all writers) | before writing, detect existing content and ask; never silently overwrite — the writers are read-only and the commands ask before the write path's `--overwrite` (steps 4–6) |
| ✅ | `.claude/agents/*.md` (all writers) | revision mode: when output exists, update in place and report the diff; regeneration is explicit — each writer's `rework`, and the chat's revision rounds (D-044) |
| ✅ | `CLAUDE.md` | invariant 5 reworded (done in the same commit as the spec) |
| ✅ | `GETTING-STARTED.md` | describe the stepwise/approval workflow a teacher should expect |
| ✅ | `src/classkit/` | a write path that detects existing content, so the check is not prompt-only. **Upgraded from "consider" to required by D-031b — see its rows below**, where it landed. |

## D-031 — Core spec review findings

Source: `_devlog/../reviews/core-spec-review-01.md`. Some rows amend rows above; implement together.

| | Artifact | Change |
|---|---|---|
| ✅ | `.claude/commands/build-unit.md` | **(a)** swap the order: assessment-writer (entry quiz) runs *before* lesson-planner |
| ✅ | `.claude/agents/lesson-planner.md` | **(a)** read the existing entry-quiz items; put their real ids in the quiz activity's `items`; never invent an id |
| ✅ | `src/classkit/validate.py` | **(a)** new rule `activity_item_reference` (error): every id in `activity.items` resolves to an existing item of that unit — an item of another unit is not a finding (step 6) |
| ✅ | `src/classkit/write.py` (new) | **(b)** a write path that structurally refuses to overwrite existing content without explicit confirmation — generalizes `write_new()` beyond scaffold. **Required, not optional** (supersedes the "(consider)" row under D-030). Built with the `classkit write` CLI surface agents use, and `scaffold.write_new()` refactored onto it; specified in `FRAMEWORK-SPEC.md` §8.6. Tests in `tests/test_write_path.py` |
| ✅ | `.claude/agents/*.md` (all writers) | **(b)** must write through that path — **and drop `Write`/`Edit` from their `tools:` front matter** (G-4). *Done: study-session-designer (step 4), assessment-writer (step 5), lesson-planner (step 6).* Removing the tools is what makes the guarantee structural; leaving them makes `classkit write` merely *available*, which is the prompt-only situation D-031b exists to replace. Each agent is amended in the step where it is touched — all Core writers; `gem-builder` is the Exports phase's |
| ✅ | `methodologies/question-driven-25.yaml` | **(c)** `guiding_question_assessed: off`, with a comment that it turns on in the Assessment phase |
| ✅ | `src/classkit/validate.py` | **(c)** new rule `unit_has_entry_quiz_items` (warn) — skipped for a *planned* unit, as `objective_coverage` (step 5) |
| ✅ | `schemas/syllabus.schema.json` | **(d)** `workload` optional (amends the D-021 row) |
| ✅ | `src/classkit/validate.py` | **(d)** new rule `syllabus_workload_missing` (warn) — also fires when there is no syllabus at all |
| ✅ | `methodologies/question-driven-25.yaml` | **(e)** `in_class.max_unmapped_minutes: 10` (was 15 in D-028) |
| ✅ | `schemas/course.schema.json` | **(e)** new optional `in_class` block with `max_unmapped_minutes` |
| ✅ | `src/classkit/model.py` | **(e)** course-level override wins over the methodology default — `Course.max_unmapped_minutes` (step 6) |
| ✅ | `src/classkit/validate.py` | **(e)** the cap rule reads the effective (overridden) value |
| ✅ | `schemas/assessment-item.schema.json` | **(g)** rename `answer` → `model_answer` — done with homework (HW-D08, HW-D35) |
| ✅ | `templates/assessment/item-open.md` | **(g)** same rename — done with homework |
| ✅ | `.claude/agents/assessment-writer.md` | **(g)** same rename — nothing to change: it names no `answer` field |
| ✅ | `.claude/commands/*.md` (all) | **(h)** approval gates sit in the command, between agent invocations — never inside an agent |
| ✅ | `.claude/commands/plan-units.md` | **(i)** sequential file-based handoff: syllabus written first, architect reads it — done by D-043 (recorded in step 7) |
| ✅ | `.claude/agents/curriculum-architect.md` | **(i)** read outcome ids from `syllabus.md`; never invent one — done by D-046 (recorded in step 7) |
| ✅ | `tests/test_course_lifecycle.py` | tests for `activity_item_reference` and the course-level cap override |
| ✅ | `tests/test_write_path.py` (new) | the overwrite-refusal path — its own file, not the scaffold→validate round-trip (G-6) |

## D-032 — Syllabus completeness (Bologna); rendering deferred

Reopens step 1's artifact — the schema and template exist, these extend them.

| | Artifact | Change |
|---|---|---|
| ✅ | `schemas/syllabus.schema.json` | **[3-syllabus]** add optional `reading {required[], recommended[]}`. ~~`level`, `course_type`, `offered`, `teaching_methods`~~ — **superseded by D-043**: body sections, not fields |
| ✅ | `templates/course/syllabus.md` | **[3-syllabus]** see D-043's template row (it replaces this one) |
| ✅ | `GETTING-STARTED.md` | **[3-syllabus]** the syllabus is where course-descriptor information lives |
| ✅ | `.claude/agents/syllabus-designer.md` | **[3-syllabus]** authors the full descriptor; leaves unknown fields out rather than inventing them (invariant 7) — see D-043 |
| ⬜ | *(Exports slice)* | the **rendered syllabus** — one document combining `syllabus.md` + identity fields from `course.yaml` + a unit overview derived from the units. Deferred; listed here so it is not lost |

## D-033 — Rule states; `syllabus_missing`

All land in **step 3**, with the coverage chain.

| | Artifact | Change |
|---|---|---|
| ⬜ | `src/classkit/validate.py` | a course-complete predicate (`units on disk == course.yaml units`) that completeness rules gate on |
| ⬜ | `src/classkit/validate.py` | `outcome_coverage` runs only when the course is complete; when skipped, `validate` reports it as skipped and why |
| ⬜ | `src/classkit/validate.py` | new rule `syllabus_missing` (~~error~~ **alert, D-037**) |
| ⬜ | `src/classkit/validate.py` | validator output can express "skipped" alongside error/alert/warn |
| ⬜ | `tests/test_course_lifecycle.py` | a fresh scaffold does not fire `outcome_coverage`; a *complete* course with an uncovered outcome does; deleting the syllabus fires `syllabus_missing` |
| ⬜ | `CLAUDE.md` | "Adding a validation rule" must say to declare consistency vs completeness |

## D-035 — Materials and ingest

| | Artifact | Change |
|---|---|---|
| ✅ | `src/classkit/ingest/` (new) | scan `materials/source/` recursively; hash; detect exact duplicates; pre-flight report (counts, pages/slides, duplicates, links, unsupported, time estimate) |
| ✅ | `src/classkit/ingest/` extractors | built-in `md`, `txt`, `pptx`, `pdf`, `docx` → `.md` with anchor headings (`## Slide N`, `## Page N`, own headings); optional pandoc / LibreOffice; registry keyed by extension; `unsupported` / `no-text` / `media` statuses. *Caveat:* the pandoc / LibreOffice **installed** path is written but not exercised — neither tool is on the build machine; the missing-tool path is tested |
| ✅ | `src/classkit/ingest/` manifest | `materials/manifest.yaml`: stable `M<NNNN>` ids, re-match renamed files by hash, merged duplicates, `ingested_hash` for hand-edit detection, removed sources marked not deleted; resumable |
| ✅ | `src/classkit/cli.py` | `classkit ingest [--preflight]`, `classkit add-url URL [--note]`. Also `--overwrite ID` / `--keep ID` (the teacher's answer to a refused hand edit) and `classkit material set\|merge\|duplicates` (how the classifier records without Write/Edit) |
| ✅ | `schemas/manifest.schema.json` (new) | the manifest's fields (spec §8.7), plus `source_hashes`, `removed_at`, `merged_into`, `note`, `duration` (gap report 2b) |
| ✅ | `src/classkit/validate.py` | `material_locator_resolves` (error, consistency) and `materials_not_ingested` (warn). Locators read from `LOCATOR_FIELDS`: study-path `ref`, activity `materials`; the manifest is schema-checked |
| ✅ | `src/classkit/validate.py` (step 4) | add the goal's `answer[].ref` to `LOCATOR_FIELDS`; and when D-020 moves study paths to the session, change `goals[].paths[].ref` (checked today) to `paths[].ref` — one line each, no rule change |
| ✅ | `src/classkit/scaffold.py`, `templates/course/` | scaffold `materials/source/links.md` and `materials/ingested/`; update `materials-source-README.md` |
| ✅ | `pyproject.toml` | extraction dependencies (pptx, pdf, docx readers) — `python-pptx`, `python-docx`, `pypdf` |
| ✅ | `.claude/commands/ingest.md` | pre-flight → gate → convert → classify → confirm duplicates → report; log each approved step |
| ✅ | `.claude/agents/` (ingest classification) | set `kind` and `units`; propose same-material duplicates for confirmation; never modify `source/`. **`material-classifier`**, no Write/Edit — records through `classkit material set` |
| ✅ | `.claude/agents/*` that cite material | prefer `M<NNNN>#anchor` locators (study-session-designer, assessment-writer, topic-researcher, course-critic) — land with each agent's own step — the designer, the writer and the critic (steps 4–7); the researcher finds outside resources, which are not materials |
| ✅ | `GETTING-STARTED.md`, `CLAUDE.md` | materials, `links.md`, `add-url`, locators (also `README.md`, `dev/MANUAL-TESTING.md`) |
| ✅ | `tests/` | extraction anchors per format; incremental re-run; rename keeps id; hand edit refused; duplicate merge; locator rule fires on a missing anchor — `tests/test_ingest.py`, rule tests in `test_course_lifecycle.py` |

## D-036 — The course log

| | Artifact | Change |
|---|---|---|
| ✅ | `src/classkit/log.py` (new), `cli.py` | `classkit log` — append a structured entry (date, actor, changed IDs, why, files) to `LOG.md`. The actor is part of the title, as in the spec's example heading |
| ✅ | `src/classkit/scaffold.py` | create `LOG.md` with a first entry when a course is scaffolded |
| 🔨 | `.claude/commands/*.md` (all) | log each approved step (with the D-030 gates). Done: `/ingest`. The other five land with their steps |
| 🔨 | `.claude/agents/*.md` (writers) | read recent log entries before starting work. Done: `material-classifier` |
| ✅ | `tests/` | append-only; format parseable — `tests/test_course_log.py` |

## D-037 — Teacher authority: integrity vs advisory

| | Artifact | Change |
|---|---|---|
| ✅ | `src/classkit/validate.py` | new severity `alert`: reported first, marked `ALERT`, does not fail; exit 1 only on `error`; `--strict` counts alerts and warnings. `DEFAULT_SEVERITY` is now a **complete** table (errors included) |
| ✅ | `src/classkit/validate.py` | re-classify existing rules per spec §8.4 (demote pedagogical errors to warn/alert); split `activity_references_guiding_question` and `item_reference`; new `outcome_reference`. Split codes: `activity_without_guiding_question`, `activity_references_other_unit`, `item_no_correct_choice`. Also new: `unknown_rule` (warn) — a mistyped rule name in `rules:` or `accepted:` |
| ✅ | `src/classkit/validate.py`, `model.py` | read `course.yaml` `rules:` (wins over methodology); honour `accepted:` per file; print a count of accepted exceptions (and of entries that no longer match anything). A bare YAML `off` — parsed as `false` — is read as `"off"` |
| ✅ | `schemas/*.schema.json` | `accepted: [{rule, reason}]` on every front-matter artifact; `rules:` on course; move pedagogical presence out of `required` (e.g. `answer`, objective `outcomes`). Built: activity `guiding_questions` relaxed; objective `outcomes` added *optional*; `answer` does not exist yet — step 4 must add it optional |
| ✅ | `methodologies/question-driven-25.yaml` | severities consistent with §8.4 — the block now lists only departures from the defaults; `methodology.schema.json` accepts `alert` |
| ⬜ | `.claude/agents/*.md`, `.claude/commands/*.md` | fix what you caused; never add `accepted:` / change `rules:` / raise a threshold unless asked; never overrule a teacher decision; log accepted exceptions |
| ✅ | `tests/` | each demoted rule warns, not errors; alert ordering and exit code; `rules:` override; `accepted:` suppresses and is counted |
| ✅ | `dev/VISION.md`, `FRAMEWORK-SPEC.md`, `CLAUDE.md`, `dev/CLAUDE.md`, `README.md`, `GETTING-STARTED.md` | the principle and the new model, written down (this commit) |

## D-038 — Step 2a review outcomes

| | Artifact | Change |
|---|---|---|
| ✅ | `schemas/*.schema.json` (5 with `accepted:`) | `reason` optional; `rule` not pattern-checked; examples use `in_class_missing` |
| ✅ | `src/classkit/validate.py` | new advisory rule `accepted_without_reason` (warn); blank reason counts as missing |
| ✅ | `src/classkit/write.py`, `cli.py` | `append()` / `classkit write --append` — the write path's append mode |
| ✅ | `src/classkit/log.py` | the course log appends through the write path, not beside it |
| ✅ | `tests/` | reason-less and blank-reason acceptances warn; a capitalised typo is `unknown_rule`, not a schema error; append never rewrites, creates via `write()`, dry-runs, refuses a directory; `--append` and `--overwrite` are exclusive |
| ✅ | `dev/FRAMEWORK-SPEC.md`, `CLAUDE.md`, `dev/CLAUDE.md`, `GETTING-STARTED.md` | §8.2, §8.4, §8.6, §8.8 and the teacher docs; the `accepted:` example uses a rule that exists today |
| ✅ | `src/classkit/validate.py` (step 4) | the budget rule reports a session with a missing `est_minutes` as *unverifiable* (warn), instead of requiring the field |
| ✅ | `schemas/assessment-item.schema.json`, `validate.py` (step 5) | move `rubric`-for-`open` from schema `required` to an advisory rule — `open_item_without_rubric` (warn); a homework item's rubric is in its answers file (step 5) |

## D-039 — Step 2b review outcomes

| | Artifact | Change |
|---|---|---|
| ✅ | `.claude/agents/material-classifier.md` | read-only (`Read, Grep, Glob`); returns its classification as a YAML block; cites books with section / exercise / printed page |
| ✅ | `src/classkit/ingest/core.py`, `cli.py` | `classkit material apply` — a batch of `{id, kind, units, title}`, all or nothing |
| ✅ | `.claude/commands/ingest.md` | passes the suspected pairs to the agent; shows the classification, applies corrections, records with `material apply`; `--no-log` on its `classkit ingest` calls |
| ✅ | `src/classkit/ingest/report.py`, `cli.py` | `classkit ingest` logs every run that changes something (`--why`, `--no-log`) |
| ✅ | `tests/` | the agent's tools; `apply` records, is all or nothing, reads YAML; a hand run is logged, a no-op run and a `--no-log` run are not; moved/removed sources warn; locators read hand-edited anchors |
| ✅ | `dev/FRAMEWORK-SPEC.md`, `CLAUDE.md`, `GETTING-STARTED.md`, `README.md` | §3.1, §5.1, §6, §8.2 (book citations), §8.7 (classify, logging, `units` re-map), §9 |
| ✅ | `.claude/commands/plan-syllabus.md` | **[units]** moved by D-046: an optional step 5 of `/plan-syllabus` — once the map is approved, re-map the materials' `units` through `classkit material apply`; hand-set hints kept unless the teacher agrees |
| ✅ | `.claude/agents/*` that cite books (step 4) | a book citation's `note` gives section, exercise/question number, printed page — the designer and the guiding-questions skill; the critic checks it |
| ⬜ | `src/classkit/validate.py` (step 4, proposed) | advisory: a locator to a `textbook` material with no `note` → warn |

## D-040 — Private and instructor-only material; `classkit doctor`; the hand test's fixes

Tags: **[2c-1]** privacy and `doctor` · **[2c-2]** the rest of the hand test's fixes · **[step 3]**, **[step 4]**, **[Exports]** land with those steps.

| | Artifact | Change |
|---|---|---|
| ✅ | `src/classkit/scaffold.py`, `templates/course/` | **[2c-1]** scaffold `course/.gitignore` covering `materials/source/private/` and `materials/private-text/` (create-only; added to existing courses on re-scaffold) — done; a re-run on a course with a log appends an entry naming what it created |
| ✅ | `src/classkit/ingest/` | **[2c-1]** `private` from the canonical path; a private material's committed `.md` is an index (anchors, printed page labels, sections from the PDF outline or detected headings; `text: index`); full text to `materials/private-text/`; moving into/out of `private/` rewrites both — done; `private/` matched in any case (macOS git ignores `Private/`); a private title is never body text; both files checked before either is written; an unedited local copy is dropped on a move out |
| ✅ | `src/classkit/ingest/` | **[2c-1]** a missing private source is never marked removed; `classkit material remove ID` — done; `remove` refuses a non-private material and one whose source is still here |
| ✅ | `schemas/manifest.schema.json` | **[2c-1]** `private` (boolean), `private_text_hash`, `audience` (`student \| instructor`) |
| ✅ | `src/classkit/ingest/core.py`, `cli.py` | **[2c-1]** `audience` in `material apply` / `material set --audience` |
| ✅ | `src/classkit/validate.py` | **[2c-1]** `instructor_material_cited` (alert) over student-facing locators; `private_material_committed` (warn, via git); `materials_not_ingested` ignores `private/` — done; `STUDENT_FACING_FIELDS`; `git ls-files` with `:(icase)`; `reconcile(local=False)` |
| ✅ | `src/classkit/doctor.py` (new), `cli.py` | **[2c-1]** `classkit doctor` — gitignore, private sources/full texts present or stale, leftovers, dependencies importable, optional converters, mode; read-only — done; also: `course/.gitignore` itself committed (a global excludes file listing `.gitignore` was found on the developer's machine), a `Private/` in another case, a committed copy that is not an index |
| ✅ | `.claude/agents/material-classifier.md`, `.claude/commands/ingest.md` | **[2c-1]** propose `audience` with a reason; flag a published book outside `private/`; `/ingest` runs `doctor` first; agents told when a material is index-only here — done; other agents are told through the root `CLAUDE.md` until their own prompts are rewritten (steps 3, 4) |
| ⬜ | exporters (Exports phase) | **[Exports]** refuse, in code, to bundle or publish `audience: instructor` or private material |
| ✅ | `.claude/commands/ingest.md`, `material-classifier` | **[2c-2]** the coverage report states its scope ("no material yet" ≠ "thin"); `/ingest` writes it to `materials/coverage.md` after the teacher has read it, through the write path |
| ✅ | `src/classkit/write.py`, `cli.py` | **[2c-2]** `classkit write --diff`: a unified diff of what `--overwrite` would change, writing nothing (invariant 5's scope already written into the spec and `dev/CLAUDE.md`) |
| ✅ | `src/classkit/validate.py`, `CLAUDE.md`, agents | **[2c-2]** `material_locator_in_text` (warn) over Markdown bodies (not `LOG.md`, `ingested/`); locators always fully qualified |
| ✅ | `src/classkit/ingest/core.py`, `report.py` | **[2c-2]** a hand-edit refusal shows the diff between the current file and a fresh extraction, grouped by anchor |
| 🔨 | `schemas/study-session.schema.json` | **[2c-2; the rest step 4]** path kinds gain `slides` and `notes` (now) — ✅ done in 2c-2; step 4: one resource-kind vocabulary for paths and `answer`, `kind` optional when `ref` is a material locator |
| ✅ | `schemas/syllabus.schema.json`, template (step 3) | **[3-syllabus]** `unit_map` (number, title, summary, evidence) |
| ✅ | `src/classkit/validate.py` | **[units]** `unit_map_mismatch` (warn, consistency) — a map entry with no directory is *not started*, not a mismatch (D-046) |
| ✅ | `.claude/commands/plan-units.md`, `curriculum-architect` | **[units]** units planned incrementally — `/plan-units 4 5`; reads `materials/coverage.md`. (The course-level half — the map in the syllabus, from evidence — was built in [3-syllabus].) |
| ✅ | `schemas/manifest.schema.json`, `ingest/core.py`, `cli.py`, agent | **[2c-2]** `units: all` (course-wide) in the schema, `apply`, `set --unit all`; the classifier uses it; consumers (designers, the D-039 re-map) treat `all` as every unit |
| ✅ | `src/classkit/ingest/` (extract, core, report), schema, agent | **[2c-2]** stop harvesting URLs from materials; links only from `links.md` / `add-url`; `found_in` retired (kept in the schema for old manifests); the classifier mentions links that look like course resources and suggests `add-url` |
| ✅ | `src/classkit/ingest/`, `cli.py`, `.claude/commands/ingest.md`, agent | **[2c-2]** drop suspected-duplicate detection (name and content), the `material duplicates` verb and the gate-3 duplicate question; exact copies still merge silently; `material merge` stays, optional; the classifier may mention a two-format relation; agents cite the deck over its PDF |
| ✅ | `src/classkit/ingest/` (extract, report), `cli.py`, `pyproject.toml`, templates, docs | **[2c-2]** the hand test's plain fixes: F-01 (MANUAL-TESTING count/commit line), F-02 (plurals), F-03/F-09/F-10 (silence PDF-library noise to one line per file; add fontTools and verify; normalise ligatures), F-06 + F-08 (DOCX text boxes; low-yield warning and empty slide/page counts per material), F-07 (OMML equations as linear text or `[equation]`), F-12 (reject metadata titles like `*.dvi`; prefer the file name), F-14 (time estimate for large PDFs), F-18 (MANUAL-TESTING: ingest before scaffolding a unit), F-20 (session template: "warns", not "fails"), F-23 (pre-flight names what changed), F-25 (after a refusal, `validate` names `--keep`/`--overwrite`), F-27 (docs: `--overwrite` once after F-06) |
| ✅ | `CLAUDE.md`, `GETTING-STARTED.md`, `dev/MANUAL-TESTING.md` | **[2c-1]** private/, audience, doctor (the interim "don't commit book PDFs" warning is in `GETTING-STARTED.md` now) — done; also README, the scaffolded `source/README.md`, `dev/CLAUDE.md` |
| ✅ | `tests/` | **[2c-1]** gitignore scaffolded; private index has no body text and its locators resolve; full text only in `private-text/`; missing private source not removed; `remove`; both rules at their severity; `doctor` reports each case — done: `tests/test_private_material.py`, `tests/test_doctor.py`, lifecycle rule tests |

## D-041 — Step 2c-1 outcomes

| | Artifact | Change |
|---|---|---|
| ✅ | `src/classkit/ingest/`, `schemas/manifest.schema.json` | **[2c-2]** the full text certifies itself (`body_hash` in its front matter); a stale unedited full text is refreshed, not refused; `private_text_hash` retired (kept in the schema for old manifests) — done; `body_hash` covers the whole file but its own line, so a front-matter edit counts too; a pre-D-041 full text is judged by the old hash once |
| ✅ | `src/classkit/doctor.py` | **[2c-2]** a note when this machine's private copy differs from the one the committed index was built from — done; it replaces the earlier ACTION "source changed" for private material |
| ✅ | `src/classkit/validate.py` | **[2c-2]** `course_gitignore_missing` (warn, consistency) |
| ✅ | `src/classkit/write.py`, `ingest/` | **[2c-2]** `write.remove(path, expected_hash)`; ingest's one deletion goes through it; replacing a file keeps its permissions, new files get the umask default (not `0600`) |
| ✅ | `src/classkit/mode.py` | **[2c-2]** `classkit mode developer` also verifies `.gitignore` itself is tracked |
| ✅ | `.gitignore`, `templates/course/` (course `.gitignore`) | **[2c-2]** add `.DS_Store` |
| ✅ | `tests/` | **[2c-2]** a full text from another library version is not an edit; a stale unedited one is refreshed; an edited one refused; the differing-copy note; `course_gitignore_missing` at warn; `remove()` refuses a changed file; permissions kept; mode check refuses an untracked `.gitignore` |

## D-042 — Agents never copy private text into course files

| | Artifact | Change |
|---|---|---|
| ✅ | `src/classkit/doctor.py` | `check_quotation`: a committed course Markdown file sharing 12+ consecutive words with a private full text on this machine is an ACTION (file, material, anchor); the course log included; `source/`, `ingested/`, `private-text/` excluded; skipped where no full text is present |
| ✅ | `CLAUDE.md`, `.claude/agents/material-classifier.md` | the rule: cite by locator, own words, at most a short quoted phrase |
| ✅ | `dev/FRAMEWORK-SPEC.md`, `dev/MANUAL-TESTING.md` | §8.7 and §9; a re-test check |
| ✅ | `tests/test_doctor.py` | a copied sentence flagged with its length and anchor; a paraphrase and a short phrase pass; the log is checked; the index and full text are not; skipped without the full text |
| ✅ | `.claude/agents/` that read material (study-session-designer, lesson-planner, assessment-writer, course-critic, topic-researcher) | state the rule in each, as each is rewritten (steps 4–7); the root `CLAUDE.md` carries it until then — the four that read the course's material; the researcher reads the web |

## D-043 — The syllabus as its own milestone; approvals and status; one verb scheme

Tags: **[3-syllabus]** the first spec-and-build increment of the re-oriented Core (build, then Avin
checks it on a real course) · **[units]** the next increment.

| | Artifact | Change |
|---|---|---|
| ✅ | `.claude/agents/syllabus-designer.md` (new) | **[3-syllabus]** best effort; reads the evidence (old syllabus, `materials/coverage.md`, the book's index, `course.yaml`); drafts goal, outcomes, unit map, workload, prerequisites, reading, grading and the descriptor body mirroring the institution's form; asks rather than invents; always proposes an AI-use policy where AI study paths are used; never copies private text (D-042); read-only — returns, the command writes (like D-039) |
| ✅ | `.claude/commands/plan-syllabus.md` (new) | **[3-syllabus]** shows `classkit status`; evidence → gate → full draft (write path) → gate → revision rounds → approval via `classkit approve syllabus`; each approved step logged |
| ✅ | `.claude/commands/review-syllabus.md` (new) | **[3-syllabus]** runs `course-critic` on the syllabus; optional |
| ✅ | `schemas/syllabus.schema.json` | **[3-syllabus]** `unit_map` (D-040 row), `approved {on, hash?}`, `assessment` description updated (draftable) |
| ✅ | `templates/course/syllabus.md` | **[3-syllabus]** front matter: `unit_map`, `reading`, grading (commented); a default body skeleton of descriptor sections — description, aim, outcomes prose, teaching methods, level/type/when offered, schedule (from the map), workload, grading, reading, policies incl. AI use, staff and office hours |
| ✅ | `src/classkit/approve.py` (new), `cli.py` | **[3-syllabus]** `classkit approve syllabus` — writes `approved {on, hash}` through the write path, logs it |
| ✅ | `src/classkit/status.py` (new), `cli.py` | **[3-syllabus]** `classkit status` — read-only overview: syllabus approved / edited since / draft; the unit map with each unit's state (units: present or not, until the units increment defines states); materials ingested / outstanding |
| ✅ | `.claude/agents/curriculum-architect.md` | **[3-syllabus]** narrow its `description` only — "unit objectives for the units named, under `/plan-units`; the unit map belongs to the syllabus (D-043)" — so Claude Code does not pick it for semester planning; the rewrite is the [units] increment |
| ✅ | `.claude/commands/ingest.md` | **[3-syllabus]** shows `classkit status` first (the other commands as each is rewritten) |
| ✅ | `CLAUDE.md`, `GETTING-STARTED.md`, `README.md`, `dev/MANUAL-TESTING.md` | **[3-syllabus]** `/plan-syllabus`, `/review-syllabus`, approval and status; a hand-test section |
| ✅ | `tests/` | **[3-syllabus]** approve writes on/hash and logs; status reads approved / edited since / no-hash; schema accepts the new fields; a fresh scaffold still validates with 0 errors |
| ✅ | `.claude/commands/plan-units.md`, `curriculum-architect` | **[units]** `/plan-units N…`: objectives for the named units against the approved syllabus; asks (does not refuse) when the syllabus is unapproved |
| ✅ | `.claude/commands/write-items.md`, `build-unit.md` | **[design]** retire `/write-items` from Core (it hands the quiz to `/build-unit N quiz`, step 5); `/build-unit N [session K \| quiz \| class]` — with the home-study and class-hour increments |

## D-044 — Commands, agents, skills; the chat revises; `approved.date`

| | Artifact | Change |
|---|---|---|
| ✅ | `.claude/skills/writing-a-syllabus/SKILL.md` (new) | the syllabus craft, one standard for the designer, the chat and the critic |
| ✅ | `.claude/agents/syllabus-designer.md` | loads the skill; tasks `evidence`, `draft`, `rework` (structural only) |
| ✅ | `.claude/commands/plan-syllabus.md` | step 3: the chat revises with the skill; the agent only for a rework |
| ✅ | `.claude/agents/course-critic.md` | loads the skill for `/review-syllabus` |
| ✅ | `schemas/syllabus.schema.json`, `model.py`, `approve.py`, `status.py`, template, docs | `approved.on` → `approved.date`; an old `on:` still read |
| ✅ | `src/classkit/validate.py` | the unit map's `evidence` locators checked by `material_locator_in_text` (warn) |
| ✅ | `dev/FRAMEWORK-SPEC.md` §2.1, §5.1, §8.4; `dev/CLAUDE.md`, `README.md` | what goes where; the chat revises |
| ✅ | `tests/` | `date` written and read, `on:` still read; an invented evidence locator warns |
| ⬜ | every other agent and command, as each is rewritten (units increment onwards) | apply §2.1: craft into skills, agents return, the chat revises, descriptions name their command |

## D-045 — The teacher works in the chat

| | Artifact | Change |
|---|---|---|
| ✅ | `.claude/settings.json` | pre-allow read-only `classkit` commands (both `classkit` and `.venv/bin/classkit`) |
| ✅ | `CLAUDE.md` | "The teacher works in the chat — you run `classkit`": how, report faithfully, reads vs writes |
| ✅ | `GETTING-STARTED.md` | "You work in the chat"; setup and scaffold as requests to the chat |
| ✅ | `dev/MANUAL-TESTING.md` | the chat convention; the syllabus section in chat style |
| ✅ | `dev/FRAMEWORK-SPEC.md` §5.2 | the principle |
| ⬜ | `dev/MANUAL-TESTING.md`, `GETTING-STARTED.md` (remaining sections) | rewritten in chat style as each is next touched |

## D-046 — The units increment: what a planned unit holds; unit states

Tags: **[units]** this increment · **[design]** the home-study and class-hour increments that follow.

| | Artifact | Change |
|---|---|---|
| ✅ | `.claude/skills/planning-units/SKILL.md` (new) | **[units]** the craft: unit objectives (assessable, 2–4, broad, each naming its outcome), sequencing and prerequisites, the load across weeks, difficulties and their origin |
| ✅ | `.claude/agents/curriculum-architect.md` | **[units]** rewritten per D-044: read-only (Read, Grep, Glob), loads the skill, reads `ingested/` and `coverage.md` (not `source/`, G-30), returns for the named units only |
| ✅ | `.claude/commands/plan-units.md` | **[units]** rewritten: status → architect → gate → scaffold + write `unit.md` → validate → revisions in the chat → `classkit approve unit N` |
| ✅ | `schemas/unit.schema.json`, `templates/unit/unit.md` | **[units]** `difficulties [{text, origin: teacher \| proposed}]` (optional); `approved {date, stage: planned \| designed, hash?}` |
| ✅ | `src/classkit/approve.py`, `cli.py` | **[units]** `classkit approve unit N [--stage planned\|designed]`; *designed* hashes the whole unit (unit.md, sessions, in-class, entry-quiz items) |
| ✅ | `src/classkit/status.py` | **[units]** each unit: not started / planned / designed / edited since |
| ✅ | `course-critic` | **[units]** loads `planning-units` when reviewing a unit's plan |
| ✅ | docs, `dev/MANUAL-TESTING.md` | **[units]** `/plan-units`, unit states; a chat-style hand-test section |
| ✅ | `tests/` | **[units]** approve unit (both stages; the whole-unit hash; edited since), status per unit, `unit_map_mismatch` at warn, schema accepts `difficulties` |

## D-047 — Step 3 finalized: review outcomes

| | Artifact | Change |
|---|---|---|
| ✅ | `.claude/commands/plan-syllabus.md`, `plan-units.md` | step 2 split: 2a asks (turn boundary), 2b writes, validates, shows, waits |
| ✅ | `src/classkit/approve.py`, `cli.py` | `approve unit N` requires `--stage`; no default |
| ✅ | `src/classkit/validate.py` | `objective_coverage` skipped for a unit at stage *planned* |
| ✅ | `templates/unit/unit.md` | placeholders name `CO1` only |
| ✅ | spec §5.1, §8.4, §8.9; `GETTING-STARTED.md`, `dev/MANUAL-TESTING.md` | the above |
| ✅ | `tests/` | stage required (API and CLI); a planned unit is not checked for coverage; fixtures follow the CO1 placeholders |

## D-048 — The real-course test of steps 0–3: plain fixes and five decisions

Tags: **[2d-A]** the plain fixes (built by a background implementation, merged after review) ·
**[2d-B]** the five decisions, built next.

| | Artifact | Change |
|---|---|---|
| ✅ | `src/classkit/ingest/`, `.claude/`, `templates/`, docs | **[2d-A]** ~25 plain fixes from `reviews/TEACHER-TESTING-ingest.md`: ligature repair + garbled-text probe; deck titles from slide 1 / file name; `links.md` template; reader warnings only for files to convert; time estimate; DOCX bold-label anchors; `material apply` echo; `doctor` OK wording and first-run collapse; `status` notes (private files, stale coverage); neutral refusal text; scaffold `private/`, `instructors: []`, `--language`, global-gitignore warning; `scaffold unit` logs; prompts (questions one at a time, every answer logged, "confirm with the teacher", facts trace to the teacher, weeks are history, the chat classifies small increments, `objective_maps_to_outcome` advice); docs and MANUAL-TESTING Built in a background worktree (16 commits), reviewed and adjusted (the repair made document-level; a plural), merged — Session 43 |
| ✅ | `src/classkit/ingest/extract.py`, `report.py` | **[2d-B]** PDF annotations (highlights, comments, stamps) as a block per page; private material: text only in `private-text/`, counts in the index; "N highlights, M comments" per file |
| ✅ | `schemas/manifest.schema.json`, `ingest/core.py`, `cli.py` | **[2d-B]** `roles: [scope, reference]`; in `material apply` / `set --role` |
| ✅ | `.claude/agents/material-classifier.md`, `.claude/commands/ingest.md` | **[2d-B]** propose `roles` (an annotated document → likely `scope`) |
| ✅ | `.claude/commands/plan-units.md`, `.claude/skills/planning-units/` | **[2d-B]** "book only — scope not confirmed": wait or plan provisionally; scope material decides what and how deep |
| ✅ | `schemas/*.schema.json`, `src/classkit/validate.py` | **[2d-B]** `accepted: [{rule, id?, reason?}]` — per-item suppression; findings carry a structured item id |
| ✅ | `schemas/course.schema.json`, `scaffold.py`, `cli.py`, `/plan-syllabus` | **[2d-B]** `code` optional; `--code` optional; asked for at evidence |
| ✅ | `src/classkit/status.py` | **[2d-B]** what is still placeholder |
| ✅ | `.claude/skills/writing-a-syllabus/SKILL.md` | **[2d-B]** other credit systems go in the body's workload section |
| ✅ | `tests/` | **[2d-B]** annotations extracted (generated annotated PDF), kept out of a private index; roles; per-item accepted; code optional; status placeholders |

## D-049 — The framework ships as a Claude Code plugin

Tags: **[plugin]** the migration, `PLUGIN-MIGRATION.md` (its phases in brackets). Progress, measurements
and commits: `PLUGIN-LOG.md`, `reviews/plugin-spike.md`.

| | Artifact | Change |
|---|---|---|
| ✅ | `.claude-plugin/marketplace.json`, `plugin/.claude-plugin/plugin.json` | **[plugin, 1]** the marketplace and the plugin, with a pinned version — `class-agent-kit@agent-based-class` until D-050, now `class-kit@class-kit` |
| ✅ | `plugin/hooks/bootstrap.sh`, `find-python.sh`, `plugin/bin/classkit` | **[plugin, 1]** `classkit` as a plain command; the venv built once in the plugin's data folder, published through `CLAUDE_ENV_FILE` |
| ✅ | `plugin/hooks/rules.sh`, `inject_rules.py`, `plugin/rules/core.md` | **[plugin, 1]** the always-on rules injected where a course is found; the version notice |
| ✅ | `plugin/skills/course-reference/` | **[plugin, 1]** the long reference behind the rules |
| ✅ | `plugin/commands/new-course.md`, `src/classkit/cli.py` | **[plugin, 1]** create a course, then a new session so the rules load |
| ✅ | `plugin/hooks/`, `plugin/bin/classkit` | **[plugin, 4]** a missing Python named to the teacher; `EVAL_CLASSKIT_DATA` for eval runs |
| ✅ | `src/classkit/scaffold.py`, `templates/course/claude-settings.json` | **[plugin, 4]** the course repository's `.claude/settings.json`: read-only `classkit` allowed, PowerShell off |
| ✅ | `src/classkit/model.py`, `status.py`, `validate.py`, prompts | **[plugin, 4]** a teacher's own methodology in `course/methodologies/`, read first; `classkit status` names it; `methodology_replaces_framework` |
| ✅ | agents, skills | **[plugin, 4]** the plugin's files named through `${CLAUDE_PLUGIN_ROOT}`; a test guards it |
| ✅ | `_devlog/01-decisions.md`, `FRAMEWORK-SPEC.md` §2.3, §5.2, §8.6, §8.10, §9, `_devlog/03-open-questions.md` | **[plugin, 2]** D-049; the repository model, the plugin section; Q-007 reframed, Q-031 resolved |
| ✅ | `plugin/`, `pyproject.toml`, `tests/`, root `CLAUDE.md` | **[plugin, 3]** the copies deleted, the originals moved into `plugin/`; the root `CLAUDE.md` becomes the developer's |
| ✅ | `src/classkit/version.py`, `log.py`, `doctor.py`, `hooks/rules.sh`, `inject_rules.py` | **[plugin, 4]** every log entry names the plugin that wrote it; a session-start note and a `doctor` action when the course log names a newer plugin than the one running |
| ✅ | `hooks/inject_rules.py` | **[plugin, 4]** once a day, the version GitHub publishes; when newer, Claude asks the teacher whether to update (finding 18) |
| ✅ | agents | **[plugin, 4]** `skills:` frontmatter instead of "load the X skill first" — without it the agents could not load their skills (finding 19); a test holds the two together |
| ⬜ | docs, prompts | **[plugin, 4]** `.venv/bin/classkit` forms become bare `classkit` |
| ✅ | `templates/course/claude-settings.json` | **[plugin, 4]** `enabledPlugins` (`class-kit@class-kit`) and the marketplace (`BGU-CSE/class-kit-plugin`, no `ref`) |
| ✅ | prompts, templates, schemas, `src/classkit/` messages, teacher docs | **[plugin, 5]** every command named `/class-kit:<name>`, and the agents a command sends by their full name; `tests/test_plugin_names_in_full.py` (D-050) |
| ✅ | `src/classkit/mode.py`, `.claude/hooks/report-mode.sh`, `dev/.developer` | **[plugin, 6]** the two hats removed (D-034 retired): `classkit mode`, its hook and marker, doctor's line |
| ⬜ | commands, `src/classkit/validate.py`, `status.py`, `course.schema.json` | **[plugin, 11]** a plugin agent replaced, as proposed through `course.yaml` `agents:` (D-049, 8; how is decided in Phase 11 first): the commands send the mapped agent; `validate` checks the map (unknown plugin agent → error, agent not in `.claude/agents/` → warn), with tests; `status` lists the replacements; the schema's description says so |
| ⬜ | `.github/workflows/`, `plugin/evals/` | **[plugin, 7]** CI on Windows, macOS and Linux (`pytest`, `validate --strict`); an eval suite |
| ✅ | `CHANGELOG.md` | **[plugin, 7]** an entry per release — started with `0.2.0` |
| ✅ | `GETTING-STARTED.md`, `README.md`, `dev/MANUAL-TESTING.md` | **[plugin, 8]** the plugin flow — install from the marketplace, `/class-kit:new-course`, updating, a colleague on the course; `classkit` on the path instead of the `.venv/` forms. The planned note for course repositories created by cloning was dropped: not needed (the developer, 2026-11-07) |
| ⬜ | the real course repository | **[plugin, 9]** framework files removed, settings written, compared with a saved baseline |

## D-050 — Class Kit; plan, build, review; `/build-unit`

| | Artifact | Change |
|---|---|---|
| ✅ | `plugin/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, every prompt, test and doc | the plugin `class-kit` (Class Kit), the marketplace `class-kit` |
| ✅ | `plugin/commands/build-unit.md` (was `design-unit.md`), prompts, docs | `/design-unit` → `/build-unit` |
| ✅ | `src/classkit/approve.py`, `status.py`, `model.py`, `cli.py`, `schemas/unit.schema.json`, `templates/unit/unit.md` | the stage `designed` → `built`; the old name read as `built`, `--stage designed` accepted |

## D-051 — `/build-syllabus`; `/plan-unit` plans one unit; *export*

| | Artifact | Change |
|---|---|---|
| ✅ | `plugin/commands/build-syllabus.md` (was `plan-syllabus.md`), prompts, `src/classkit/` messages, tests, docs | `/plan-syllabus` → `/build-syllabus` |
| ✅ | `plugin/commands/plan-unit.md` (was `plan-units.md`), `agents/curriculum-architect.md`, `skills/planning-units`, prompts, messages, schema descriptions, templates, tests, docs | `/plan-units N…` → `/plan-unit N`, one unit per run; several numbers → the first, and the next run named |
| ✅ | `FRAMEWORK-SPEC.md` §2.1 verb table, the flow, §8.10 | the verbs: *plan* only before a *build*; *export* for exports (target) |

## D-052 — A session started a week early is said in prose (Q-032)

| | Artifact | Change |
|---|---|---|
| ✅ | `templates/unit/session.md`, `agents/study-session-designer.md`, `commands/build-unit.md` | the session's body says it may be started a week early, when the teacher asks; no field, no rule |

## D-053 — How the class meeting runs is prose the planner reads (Q-033)

| | Artifact | Change |
|---|---|---|
| ✅ | `agents/lesson-planner.md`, `commands/build-unit.md` | the planner reads the syllabus's teaching methods; the command asks once when it does not say; no field |

## D-054 — An id shown to the teacher carries its name

| | Artifact | Change |
|---|---|---|
| ✅ | `plugin/rules/core.md` | after the ID conventions: an id shown to the teacher carries its name the first time in a message |

## D-055 — A syllabus review is logged

| | Artifact | Change |
|---|---|---|
| ✅ | `plugin/commands/review-syllabus.md`, `FRAMEWORK-SPEC.md` | the review is logged once the teacher has answered, even when nothing changes |

## D-056 — The entry quiz comes in versions, from settings the teacher confirms

| | Artifact | Change |
|---|---|---|
| ✅ | `methodologies/question-driven-25.yaml`, `schemas/methodology.schema.json`, `schemas/course.schema.json`, `src/classkit/model.py` | `in_class.quiz` settings; the course's over the methodology's, key by key |
| ✅ | `schemas/assessment-item.schema.json`, `templates/assessment/item-*.md`, `templates/unit/in-class.md`, `src/classkit/scaffold.py` | `quiz_group`; the placeholder hour's quiz takes the settings' minutes |
| ✅ | `src/classkit/validate.py`, `tests/test_course_lifecycle.py` | `quiz_groups`, `quiz_item_shape`, `quiz_group_balance`, `quiz_topic_overlap`, `quiz_minutes`, `multiple_choice_one_correct` — warnings, each with a test |
| ✅ | `commands/build-unit.md`, `agents/assessment-writer.md`, `agents/lesson-planner.md`, `agents/course-critic.md` | the settings confirmed once per course; versions, parallel and on different topics |
| ✅ | `commands/export-quiz.md`, `src/classkit/quiz_export.py`, `src/classkit/cli.py`, `src/classkit/write.py`, `tests/test_quiz_export.py` | the forms script and the slides per version; bytes through the write path; the `qrcode` dependency |
| ⬜ | — | one real run of the forms script in a Google account |

## D-057 — The Home Session Companion: a page that teaches each Guiding Question

| | Artifact | Change |
|---|---|---|
| ✅ | `schemas/companion.schema.json`, `schemas/course.schema.json`, `src/classkit/model.py`, `templates/course/gitignore` | `companion.md` per unit; `course.yaml` `companion` (site, agent repository, server); `companion/media/` out of git |
| ✅ | `src/classkit/validate.py`, `tests/test_course_lifecycle.py` | `companion_goal_reference` (error), `companion_teaches`, `companion_question_key`, `companion_time`, `companion_goal_missing` (warnings), each with a test; the companion's locators checked with the sessions' |
| ✅ | `src/classkit/companion_export.py`, `src/classkit/cli.py`, `src/classkit/approve.py`, `tests/test_companion_export.py` | `classkit export-companion` (the page; NotebookLM sources), `classkit add-media`, `classkit approve companion` |
| ✅ | `commands/build-companion.md`, `agents/companion-designer.md`, `skills/designing-companion-pages/`, `agents/course-critic.md`, `commands/build-unit.md` | the command, its designer and its standard; the critic reviews a companion; build-unit asks |
| ⬜ | — | stage 2: interactive games, written as code for each one |
| ✅ | `servers/cloudflare/`, `src/classkit/companion_server.py`, `src/classkit/cli.py`, `tests/test_companion_server.py` | stage 3, the server: `classkit server deploy` (the plugin's Cloudflare Worker and D1 database on the teacher's account, `wrangler` through npx) and `classkit server check` (any server against the contract); `course.yaml` `companion.server` |
| ✅ | `src/classkit/companion_publish.py`, `src/classkit/cli.py`, `tests/test_companion_publish.py`, `commands/build-companion.md` | stage 3, publishing: `classkit publish-companion N` into the students' repository (`companion.repo`), GitHub Pages turned on; the command's steps 0a and 5 |
| ✅ | `src/classkit/companion_server.py`, `src/classkit/cli.py`, `tests/test_companion_server.py` | stage 3, reading the feedback: `classkit feedback N`, per Guiding Question, with the teacher's Cloudflare sign-in; nothing public |
| ✅ | `src/classkit/companion_export.py`, `servers/cloudflare/`, `schemas/companion.schema.json`, `validate.py` | the page, 2026-12-20: Guiding Question first; a rating per block and a comment per part (contract `item`); *Go further* (`more`) in place of bare book references (`companion_book_reference`); no times shown; one question at a time with its progress; eight colour themes (`companion.theme`) |
| ✅ | `src/classkit/students_repo.py`, `src/classkit/cli.py`, `templates/mentor/`, `commands/build-mentor.md`, `commands/update-mentor.md`, `tests/test_students_repo.py` | stage 3, the AI Mentor and the students' repository (D-058): `classkit students list`, `push`; the README's table and `materials.md` generated |
| ⬜ | — | stage 3, the rest: the agent's logs (Q-047); the mentor tried by a student in Claude Code, Codex and Antigravity |
| ⬜ | — | stage 3 run by a teacher: a real Cloudflare deployment and a real publication from the desktop app |
| ⬜ | — | a teacher's test of stage 1 on a real unit, in the desktop app |

## Cross-cutting

| | Artifact | Change |
|---|---|---|
| ✅ | `FRAMEWORK-SPEC.md §10` | add: parts of this document are designed and not built; the critic now owns estimate honesty — §1.2 and §9 say both (recorded in step 7) |
| ✅ | `templates/course/course.yaml`, `GETTING-STARTED.md` | the `gem` block was scaffolded and documented although Exports is deferred (G-16). **Removed from the template and the settings table** — shipping configuration for a feature that does not exist confuses a teacher reading their own `course.yaml`. The optional field stays in `course.schema.json`, so a course that sets it still validates |
| ⬜ | `tests/` | the scaffold→validate round-trip must stay green at every step — invariant 6 means templates and schemas move together |

**Count as of 2026-10-05 (after [2d-B], D-048 built):** 24 decision blocks, 235 artifact changes,
**143 built, 5 in progress, 87 not started** — counted from the table. Steps 0–3 are built and were
checked by Avin on his real course (`reviews/TEACHER-TESTING-ingest.md`); D-048, its outcome, is
built ([2d-A], [2d-B]). **Next: specify the [design] increments** — home study (step 4), then the
class hour with the entry quiz (steps 5–6), then review (step 7) — and Avin tests D-048's re-test
("Step 2d") together with unit design. (After the units build, Session 40: 219; 127 / 5 / 87.) (After D-046 was designed: 111 / 6 / 102.) (After the syllabus build,
Session 37: 195; 98 / 6 / 91.) (After D-043 was designed:
80 / 6 / 109.) Step 2 is built and
reviewed; it closes after Avin's re-test with a fresh course. (After step 2c-2: 177; 76 / 6 / 95.) Step 2c-2 (every [2c-2] row in
the D-040 and D-041 blocks) is built; the path-kinds row is 🔨 because its step-4 half remains. Next:
one independent review of 2c-1 and 2c-2 together. (After step 2c-1 and D-041: 61 / 5 / 111 of 177.
After step 2c-1 alone: 170; 61 / 5 / 104.)
(After D-040 was designed: 51 / 5 / 114. After step 2b's review, D-039: 147 changes, 51 / 5 / 91.) Steps 0, 1, 2a and 2b
are done (D-032 reopens step 1's syllabus; that lands in step 3), except the rows that belong to
agents and commands of later steps (logging in the other five commands; agents that cite material
prefer `M<NNNN>#anchor`; D-039's step 3 and step 4 rows). Avin's hand test of steps 0–2b is done
(`reviews/manual-test-step-0-2b.md`); D-040 came from it and is designed, not built. Next: finish
going through that report, then build its fixes and D-040 (a step "2c"), then step 3. (Previous count, after step 2b before its review: 45 / 5 / 88 of 138, in 14 blocks — that
line said "15 decisions". After step 2a: 33 / 3 / 101 of 137. The count before that, "14 built, 1 in progress, 88 not
started", did not match its own table — 16/1/112 — and is superseded. D-025 refines D-020 rows and D-031 amends several — no double-counting intended;
D-026/D-027 are documentation decisions, already executed. D-031 rows supersede the "(consider)"
overwrite-helper row under D-030. Rows struck through ~~like this~~ were amended by D-037.)

## 🔨 Phase 2 — First real course

**The phase that will teach us the most, and the one most likely to invalidate earlier work.**

- Run `/ingest` and `/build-unit 1` against the real *Introduction to Data Structures and
  Algorithms* materials. **Blocked on Q-004** — where those materials are and in what format.
- Replace the placeholder numbers in `defaults/time-constants.yaml` with defensible ones
  (**Q-005**). Until then the feasibility check is arithmetic over a guess, which is worse than no
  check because it looks like verification.
- Revise agent prompts against what unit 1 actually exposes. Expect this to be substantial.
- Add validator rules for whatever goes wrong that nothing currently catches.

Exit criterion: one unit good enough to teach, not one unit that validates.

## ⬜ Phase 3 — Prove the methodology is really pluggable

D-011 claims any teacher can supply a different study-session design and the rest keeps working.
**That claim is currently untested**, and it is load-bearing for the whole multi-teacher premise.

Write a genuinely different second methodology — problem-set-first, or case-study, with different
session counts and a non-`question` goal type — and find out what breaks. Anything that has to
change in `src/` to accommodate it is a bug against invariant 3.

Cheapest possible way to discover the contract is wrong. Worth doing before more teachers commit
to it.

## ⬜ Phase 4 — Exports

- **PPTX** (D-006), via `python-pptx`. Deliberately minimal: the 50-minute hour should not be
  slide-driven, so the generator should make few slides the easy path and many slides awkward.
- **Gem bundles** — `gem-builder` drafts them today; this hardens the format and the exclusion
  rules once a real one has been used by real students.

## ⬜ Phase 5 — Moodle

Deferred at D-004. Quiz and item export first (the item schema is already atomic and tagged for
it); full sync only if it proves worth the maintenance.

## ⬜ Phase 6 — Multi-teacher hardening

The questions deliberately left open until someone actually hits them:

- **Q-007** — how framework updates should work once a teacher has edited or added things. The
  interim rule ("want updates? don't edit framework files") is a placeholder, not an answer.
- **Q-020** — move to a GitHub Organization. A personal repo has one permission level, so read-only
  access for teachers who merely clone is impossible, and D-014 cannot be implemented as written.
- **Q-002** — exam confidentiality. Decide before real exam content is committed anywhere; git
  history is permanent.
- Delete `_devlog/`, then make the repo public (**Q-016**).

---

## Not planned

Student-facing anything — submissions, grades, LMS replacement. The framework designs a course; it
does not run one.
