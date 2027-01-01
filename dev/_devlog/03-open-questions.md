# Open questions

When one is answered, move it to `01-decisions.md` as a numbered decision and strike it here.

---

## ~~Q-001 — What is the concrete mechanism for framework/course separation?~~ RESOLVED
**Resolved 2026-08-18 → D-009.** Two repos (option A), with shared git history: a course repo is
a clone of the framework repo with `origin` repointed and `framework` kept as an update remote.
Original analysis kept below for context.

Candidates:

| Option | Shape | Pros | Cons |
|---|---|---|---|
| A. Two repos | `class-framework` (this) + `course-<name>` per teacher | Cleanest separation; each teacher owns their repo; framework updates are a version bump | Two clones; need a documented contract + a way for the framework to find the course |
| B. One repo, split trees | `framework/` and `courses/<name>/` side by side | Single clone, easiest to start | Teachers' content lands in a shared repo; merge pain; contributions get entangled |
| C. Framework as submodule | Course repo contains framework as a submodule | Teacher-centric; natural update path | Submodules are a known usability tax for non-git-expert faculty |

Related sub-questions:
- How does a teacher pull framework updates without a merge conflict in their content?
- Where do *teacher-authored agent improvements* live so they can flow back upstream?
- Should there be a `course.config` at a known path that the framework resolves?

---

## Q-002 — Exam confidentiality
**Re-framed 2026-10-05 by D-040/D-042.** The machinery this question was reaching for now exists for
*source* material: `materials/source/private/` is gitignored by a scaffolded, committed
`course/.gitignore`; `classkit doctor` checks that ignore file is itself committed;
`private_material_committed` reports anything already tracked; and exporters must refuse private and
`audience: instructor` material in code. It does **not** cover *generated* exam items, which live in
`course/assessments/items/` and are committed like everything else. So the question is now: **should
active exam items use the same mechanism** (a gitignored location, or an item-level `private` flag the
same ignore and export rules honour), or a separate private repo or submodule as first asked? Decide
in the Assessment phase, before any real exam item is written. Original framing below.

Live exam items in a repo that other teachers clone is a leak risk, and git history makes it
permanent. Separate private repo/submodule for active exams? Decide before any real exam
content is committed.

---

## Q-003 — PPTX generation toolchain
**Note 2026-10-05:** `python-pptx` is now a hard dependency (`pyproject.toml`), added for ingest's
extraction (D-035). That does not decide the *generation* toolchain, but it tilts it: the library is
already installed and tested in every checkout. Still open; belongs with Exports. Original framing
below.

PPTX is decided (D-006), the mechanism isn't. Options: `python-pptx` from markdown, a template
deck + content injection, or Marp/Quarto → PPTX. Also: must the output be *editable* by the
teacher in PowerPoint, and does BGU have a required template?

---

## ~~Q-004 — Pilot course source materials~~ RESOLVED
**Resolved 2026-10-05 → D-035 (and D-040/D-042).** Its premise, "ingestion design depends on this",
no longer holds: ingest was designed and built without the answer, because it discovers formats
itself — built-in extractors for md, txt, pptx, pdf and docx, optional pandoc and LibreOffice for
the rest, `ingest --preflight` reporting files by format with their page and slide counts, and an
unreadable file recorded as `unsupported` rather than failing the run. Private and copyrighted
material (the textbook PDF, the instructor's manual) is handled by D-040/D-042. Avin's real materials
(CLRS 4e PDF, instructor's manual, syllabus docx, decks) were ingested in the step 0–2b hand test.
What remains is scheduling, not a design input: having the real materials on the machine used for
each real-course check. Original framing below.

What format are the existing *Intro to Data Structures and Algorithms* materials (PPTX / PDF /
Word / Moodle export), and where are they? Ingestion design depends on this.

---

## Q-005 — Time-budget constants for the flip
**Narrowed 2026-08-28 by D-020 and D-025** (annotated 2026-10-05). The mechanism described below no
longer exists. D-020 moved the budget to one teacher-approved `est_minutes` per Guiding Question, so
the 25-minute guarantee sums those and needs no derived constants; D-025 made the constants an
**advisory yardstick** — the designer proposes `est_minutes` from them, the critic sanity-checks
against them, and no validator rule derives or checks time (`course.yaml` says "ADVISORY ONLY").
**Not a blocker.** What remains is calibration: making the placeholder numbers in
`defaults/time-constants.yaml` realistic for technical material, which matters only for the quality
of the agents' proposals and the critic's check — best done from a real course's experience. Same
reasoning as Q-024. Original framing below.

Need realistic constants to budget home study: reading rate (pages or words/min for technical CS
material), video watch rate, exercise time. Per-course tunable in a policy file (proposed: yes).
**Sharpened by D-010/D-012:** these constants are what make the validator's feasibility check real
— *every Study Session must have ≥1 complete Study Path covering all its Guiding Questions within
25 min.* Without defensible constants that check is theater. Not blocking the first push; blocking
the validator.

---

## Q-007 — How should framework updates work after a teacher has edited or added things?
**Reframed by D-049 (2026-11-02).** With the plugin, a course repository holds no framework file,
so an update never conflicts with a teacher's work. What remains is "how does a teacher change how
the plugin behaves?" — answered for rules, exceptions, time constants, their own rules, commands,
agents and methodology (FRAMEWORK-SPEC §8.10). Replacing one of the plugin's agents (`agents:` in
`course.yaml`) and a teacher's own agents: **allowed in principle**, D-049 item 8 (2026-11-02); how
it works is decided in Phase 11 of the plugin migration. **Still open:**
course-local templates.

**Deliberately left open (Avin, 2026-08-20):** *"I'm not sure yet how exactly the framework update
should work."* Governance is settled (D-014: framework repo is permission-controlled, course repos
are sovereign); the *update mechanism* is not.

**Interim rule, currently stated in README.md and D-014:**
> A teacher who wants future framework updates cannot edit framework files. Add new files instead.
> Edit freely only if you never plan to pull.

Still to decide: whether the framework should offer something better than "don't edit" — e.g. a
documented override directory, a config-driven agent-substitution table (`agents:` already exists in
`course.schema.json` for this), or a merge-assist command. Revisit once a second teacher has
actually hit the problem.

Original framing below.

### (original) Q-007 — Course-local customization without editing framework files
D-009 rule 1 says course repos add, never edit. So: where does a teacher put a course-specific
*variant* of an existing framework agent or template? Options: a naming convention
(`.claude/agents/<course>-lesson-planner.md`), a documented override directory the framework
agents defer to, or a config file that selects among framework-provided variants. Needs deciding
alongside the Phase 0 layout.

---

## ~~Q-008 — Scaffold command scope and overwrite behavior~~ RESOLVED
**Resolved 2026-08-20 → D-016.** Avin accepted both recommendations: all four granularities,
create-only. Restated analysis below.

### (superseded) Q-008

The *scaffold* is a framework command a teacher runs **inside their own course repo** to create
new content skeletons from framework templates — e.g. `scaffold unit 5` writes `units/05/unit.yaml`
plus four empty study-session files and an in-class-session file, pre-filled with the right
front-matter fields. It exists because D-009 rule 2 forbids the framework from *shipping* files
into the course tree; templates must be copied in on demand instead. D-015 strengthens this: the
course tree is created **entirely** by scaffold.

Two things to decide:

1. **Granularity** — which of these does it support? `new course` / `new unit` / `new study
   session` / `new assessment item`. Recommendation: all four.
2. **Re-run behavior** — the teacher runs `scaffold unit 5` again six months later, after editing
   unit 5 by hand, because the framework added a new template field. Does it (a) overwrite and
   destroy their work, (b) skip anything that exists, creating only what's missing, or (c) attempt
   a merge? Recommendation: **(b) — create-only, never overwrite.** Safe to re-run at any time;
   the teacher gets any newly-added files and keeps everything they wrote. Report what was skipped.

---

## ~~Q-009 / Q-010 / Q-011~~ RESOLVED
**Resolved 2026-08-20 → D-012.** In-class session is **50 min**; it is **per Unit**; **Unit
Objectives are kept** as a thin abstract layer above the Guiding Questions. D-012 also fixes the
canonical glossary.

---

## Q-022 — Where do *course* repos live now that BGU-CSE exists?
**Partially answered 2026-08-25.** Avin: course repos are **private**, one per teacher. That
settles visibility (and confirms D-009). **Ownership — organization vs personal account — is still
open**, so `GETTING-STARTED.md` uses a neutral `<owner>` placeholder rather than presuming either.

Also decided the same day: `GETTING-STARTED.md` is written for the state it ships in — framework
**public**, course repos **private** — not for the current development state. It is only handed to
teachers after the repo goes public (ROADMAP Phase 6). An HTML comment at the top of the file says
so, to stop a well-meaning developer re-adding an "ask for access" note.

**Raised 2026-08-25 by the org transfer (Q-020).** `GETTING-STARTED.md` still tells a teacher to
create their course repo under their **personal account**, which was the only sensible option when
the framework itself was personal. It is now a real choice.

| | Course repos under `BGU-CSE` | Course repos under personal accounts |
|---|---|---|
| Continuity | Course survives a teacher leaving the university | Course leaves with them, or has to be transferred by hand |
| TA / co-teacher access | Managed with org roles | Ad-hoc collaborator invitations per repo |
| Exam confidentiality (**Q-002**) | Org owners and anyone with org-wide read can reach exam content and its full git history | Exposure limited to people the teacher explicitly invites |
| Teacher autonomy | Org admins can change or remove the repo | The teacher owns it outright |
| Discoverability across the project | All courses visible in one place — useful for a joint project | Scattered |

**The tension is real:** the same property that makes an org good for continuity and collaboration
(other people can see it) is what makes it worse for exam material. D-009 already requires course
repos to be private; that is necessary either way but not sufficient here, since "private" inside an
org still means visible to org owners.

**Possible middle path:** course repos in the org, but exam content in a separate repo owned by the
teacher — which is roughly what Q-002 was heading towards anyway. Worth deciding the two together.

**Blocks nothing yet**, but should be answered before a second teacher creates a course repo, since
moving one later means moving its history too.

---

## Q-021 — Should `scaffold` stay Python, or move into a command/agent?
**Raised 2026-08-25 by Avin: "why do we need the Python code and scripts — can't we do it all with
commands or agents?"** Good question. The answer splits, and only the scaffold half is genuinely open.

**`validate` stays code — settled, see D-018.** Exhaustive cross-referencing, arithmetic,
testability, independence from the agent that wrote the content, and it must be free enough to run
after every edit.

**`scaffold` is the weak case.** 257 of 1,097 lines of Python (August; by 2026-10-05 `scaffold.py` is
326 of ~6,400 lines, most of the growth in ingest and validation, D-035 onwards). An agent could read a template and
write files perfectly well — that *is* what agents do.

| Keep as Python | Move to a command |
|---|---|
| Byte-identical output every time; no drift between runs or teachers | ~257 fewer lines to maintain |
| Create-only guarantee enforced mechanically (D-016), not remembered | Templates could carry prose guidance an agent interprets, e.g. "name the unit after its subject" |
| Works with no model call, in CI, offline | One less reason a teacher needs the Python toolchain at all |
| Already written and tested | Scaffolding a unit is naturally part of `/design-unit` anyway |

**Considerations:**

- The install tax is real. `pip install -e .` is a barrier for a non-technical colleague, paid by
  every teacher who adopts this. But Phase 4's PPTX export needs `python-pptx` regardless, so
  Python arrives eventually either way — dropping scaffold does not remove the dependency, it only
  shrinks it.
- Losing create-only-by-construction matters more than it looks. "Never overwrite" as a prompt
  instruction is a rule that holds until an agent has a plausible reason to break it, and the
  failure destroys a teacher's work silently.
- The templates themselves stay either way. They are the thing being copied; only the copier is
  in question.

**Not blocking anything.** Decide before Phase 2 generates real course content, since that is when
teacher work starts being at risk from an overwrite bug.

---

## ~~Q-020 — Personal account or a GitHub Organization?~~ RESOLVED
**Resolved 2026-08-25.** The repo was transferred to the **`BGU-CSE` organization**
(`github.com/BGU-CSE/class-framework`), still private. GitHub redirects the old personal-account
URL, but existing local clones should `git remote set-url` to the new location. All in-repo
references were updated in the same commit.

**What this unlocks — D-014 can now be implemented as written.** Organization repos have real
roles, so the two audiences can finally be separated:

- **Read** for teachers who only clone the framework to start a course (D-009). This was impossible
  on a personal repo, where the only collaborator level is write.
- **Write** for the developers who maintain agents and tooling.

**Follow-up, not yet done:** assign those roles (or create teams for them), and check whether
branch protection on `main` is available under the organization's plan — it was unavailable for a
private repo on a personal free account, which left `main` unprotected against force-pushes.

Original analysis below.

### (superseded) Q-020
**Raised 2026-08-20 when sharing came up. Blocks proper implementation of D-014.**

A repo owned by a **personal account** has exactly one collaborator permission level: **write**.
Read-only, triage and maintain are organization features. Two consequences:

1. **D-014 cannot be implemented as written.** "Permission-controlled, only developers may update"
   is not expressible — adding someone *is* granting push access to `main`.
2. **The D-009 clone flow has no read-only tier.** A teacher who only wants to clone the framework
   and start a course must be given write access to get any access at all.

Additionally, on the free plan **branch protection is unavailable for private repos** (it is
available for public ones), so `main` currently cannot require PRs or block force-pushes.

**Recommendation:** fine as-is for 2–4 trusted co-developers with a convention that `main` changes
go through a PR. Move to a **free GitHub Organization** as soon as consuming-only teachers appear —
free orgs give real roles (Read for teachers, Write for developers), which is what D-014 actually
describes. Transfer preserves history and redirects existing clones.

Interacts with Q-016: going public would also solve read access and restore branch protection, at
the cost of exposing `_devlog/`.

---

## ~~Q-016 — Repo visibility: public or private?~~ RESOLVED (with a correction)
**Resolved 2026-08-20 → private.** Avin chose private. **Note:** the repo was initially created
public and pushed; caught by an unauthenticated API check (`private: false`) during verification and
flipped afterwards. Nothing sensitive was exposed — `_devlog/` holds design notes only, no
credentials, student data, or exam content. Original analysis below.

### (superseded) Q-016
**Open — Avin asked for a recommendation. Blocks the first push only.** Account confirmed as
personal (`chenavin`); Avin is open to public.

**Recommendation: start private, go public at Phase 1.** The repo currently carries `_devlog/` —
internal design notes, half-settled decisions, open questions — and the design is still churning.
Private→public is a two-click change later; public→private does not un-distribute anything already
cloned. Flip it when `_devlog/` is deleted and the framework is worth being judged on.
If private, collaborators need explicit read access before they can clone-and-repoint (D-009).

---

## ~~Q-017 — How is the framework tested, given no example course?~~ RESOLVED
**Resolved 2026-08-20 → D-015 addendum.** No fixture files were needed: the test suite builds a
throwaway course in `tmp_path` with the scaffold itself, asserts it validates clean, then mutates it
to prove each rule fires. Also tests the templates as a side effect.

---

## ~~Q-018 / Q-019~~ RESOLVED
**Resolved 2026-08-20 → D-017.** Python (`classkit`, `src/` layout, PyYAML + jsonschema);
Markdown + YAML front matter for prose, pure YAML for configuration.

---

## ~~Q-012 — Where does the framework repo live, and under what name/visibility?~~ RESOLVED
**Resolved 2026-08-20 → D-013** (host `chenavin`, name `class-framework`, MIT). Visibility split
out into Q-016. Original analysis below.
**Blocking the first push.** Needed: GitHub account or organization (personal vs a BGU//project
org — matters because other teachers will contribute), repository name (`class-framework`?), and
initial visibility. Recommendation: **personal account, public, named `class-framework`** — the
framework holds no student data and no exam content (course repos are private per D-009), and
public makes the clone-and-repoint flow trivial for collaborators. Move to an org later if the
project grows; transferring a repo preserves history and redirects clones.

---

## ~~Q-013 — License~~ RESOLVED
**Resolved 2026-08-20 → D-013. MIT.** Original analysis below.

### (superseded) Q-013 — License
**Blocking the first push** (adding a license later is messy once others have contributed).
Two different things need covering: framework **code/tooling** and **templates/docs**.
Recommendation: **MIT** for the whole repo — maximally permissive, so any teacher can adapt it and
keep their course content unencumbered. Alternative if contribution-back matters more than
adoption: Apache-2.0 (adds a patent grant and requires change notices).

---

## ~~Q-014 — Does the framework ship an example course as a test fixture?~~ RESOLVED
**Resolved 2026-08-20 → D-015. No.** Developers test against their own real courses. Testing gap
this creates is tracked as Q-017. Original analysis below.

### (superseded) Q-014 — Does the framework ship an example course as a test fixture?
**Blocking the layout.** The validator and agents need something to run against, but D-002 forbids
course-specific content in the framework tree. Recommendation: ship a **tiny synthetic example
course** (2 units, obviously fake subject matter — not Data Structures) under something like
`examples/` or `fixtures/`, clearly marked as a test fixture and excluded from the scaffold. Real
courses never live here.

---

## Q-006 — Other teachers / other courses
**Partly answered by events (2026-10-05).** The framework lives in the `BGU-CSE` organization (Q-020),
course repos are private, one per teacher (Q-022), and the separation mechanism Q-001 asked about is
real, not planned (D-009, D-015, D-034). Work by a second contributor has begun (on homework, Q-026,
in a separate branch). Still open: which other teachers and courses, and on what timeline. Original
framing below.

Who else is on the project, what courses, and on what timeline? Affects how soon the
separation mechanism (Q-001) has to be real rather than planned.

---

## ~~Q-023 — "Study Path": per-Guiding-Question route, or per-Study-Session route?~~ RESOLVED
**Resolved 2026-08-28 → D-020.** Per **session**, an open optional pool; feasibility rides on a
teacher-approved `est_minutes` per question, not on paths. Original framing below.

**Raised 2026-08-27 (Session 10, Gap 2).** The vocabulary (CLAUDE.md) defines a Study Path as a
route to answering **a Guiding Question** — per-question. But README/templates promise "one **route**
through all its questions that fits the budget" — a coherent per-session route (all-video, or
all-textbook). The validator implements neither: `check_session_feasibility` takes the *cheapest
path of each goal independently and sums them*, so a session passes on a cherry-picked mix (video
for G1, textbook for G2, Gem for G3) even if no single coherent route fits 25 min. A student who
says "I'll just watch the videos" has no guarantee that route was ever checked. **Decide whether a
path is per-question or a per-session route, and make the feasibility check match.**

---

## ~~Q-024 — The study-time budget is not actually automated~~ RESOLVED
**Resolved 2026-08-28 → D-025.** The time-constants stay as an *advisory yardstick*: the designer
proposes `est_minutes` from them, the critic sanity-checks against them; no validator rule derives or
checks time. Kept, not deleted; advisory, not load-bearing. Original framing below.

**Narrowed 2026-08-28 by D-020.** The *core* 25-min guarantee no longer needs derived constants — it
now sums one teacher-approved `est_minutes` per question. What remains of this question is optional:
whether agents should *derive a proposed* `est_minutes` (or an optional per-path time to help
students choose) from structured quantity fields, or whether teacher-entered estimates are enough.
Much lower stakes than when raised. Original framing below.

**Raised 2026-08-27 (Session 10, Gap 3).** `defaults/time-constants.yaml` defines reading rate,
words/min and a video multiplier, but the validator **never uses them**: `_estimate_path` only has
fallbacks for `gem` and `exercise`; for `textbook`/`video`/`article` it returns `None` unless
`est_minutes` is typed by hand, because there is no structured page-count / word-count / duration
field to multiply against (the `ref` is free text like `"CLRS ch.3 pp.45-52"`). So the constants are
dead and the feasibility check is only as honest as hand-entered numbers. **Decide: give paths
structured quantity fields (pages / words / minutes) so derivation works, or make `est_minutes`
mandatory and admit the constants file is theater.** Overlaps Q-005 (which is about the *numbers*);
this is about the *schema* that would let them be used.

---

## ~~Q-025 — Nothing sits above Unit Objectives~~ RESOLVED
**Resolved 2026-08-28 → D-021.** The course-level top layer is `syllabus/syllabus.md` (a Bologna-style
document); **Course Outcomes** (`CO1…`) are the roof, and every Unit Objective rolls up to ≥1 of them.
Original framing below.

**Raised 2026-08-27 (Session 10, Gap 4).** Objectives are unit-local; there are no course-level
outcomes for units to roll up to. So "do the 13 units *together* cover what the course promised?" is
unanswerable and uncheckable — the two-way coverage guarantee we enforce inside a unit stops at the
unit boundary. For a framework whose selling point is mechanical coherence, the top of the pyramid is
missing. **Decide whether to add a course-outcomes layer (and a coverage rule objectives→outcomes).**

(The minor sibling gaps once parked here — session `duration_minutes` unconstrained, no home-study
sum check, no goal priority marker — moved to Q-027 so they survive this resolution.)

---

## Q-026 — Homework (including programming assignments) is undesigned
**Raised 2026-08-27 (Session 10).** Homework is a **distinct section** from the flipped-class study,
and the content model has no first-class notion of it. Avin's framing: homework is at-home work *in
addition to* the study sessions; it can span **several units/topics**; it is **not** per-unit or
mandatory every week; its purpose is to **test what has already been learned** (contrast: study
sessions are the week's material, done *before* the in-class meeting). Programming assignments are
the sharp case — multi-part, multi-day, with a spec, starter code, test cases and a grading scheme —
which neither a Study Path (`type: exercise`, an optional *learning* route) nor an Assessment Item (a
single quiz/exam question) models. Whether it needs its own schema, and its own agent (a "homework"
or "programming-assignment" agent — none exists today), is open. To be taken up after the
flipped-class content model is settled.

---

## ~~Q-028 — Ingest is under-specified, and is probably not simple~~ RESOLVED
**Resolved 2026-09-29 → D-035** (spec §8.7): a derived `materials/ingested/` layer, one `.md` per
material keyed by `M<NNNN>`, a manifest, explicit anchors that the validator checks, `links.md` +
`classkit add-url`, code extractors with optional converters, pre-flight report, incremental by hash.
Original framing below.

**Raised 2026-09-10 by Avin, while planning the implementation order.** *"The course starts (after
clone) with a script and the ingest. Both need to be implemented and checked. I suspect the ingest
will not be simple… you put all in one place (slides, exams, old syllabus, links?), there's some
organization, etc. It may also require some post-processing to help the future agents that will use
the material."*

**This is a Core gap.** `/ingest` is listed as a Core command, but the spec gives it one line in §5.1
and one data-flow row in §6. Everything about how it actually works is unspecified. Missed by both
the author and the independent review (Session 19) — the review checked what the spec *said*, and
nothing said anything here to check.

Open, none answered yet:

- **What arrives, and in what shape?** Slides, old exams, a previous syllabus, a textbook reference,
  links, lecture notes. Formats vary (PPTX / PDF / Word / URLs). Overlaps **Q-004**, which asks the
  same thing for the pilot course — answer them together.
- **How is `materials/source/` organized?** A flat drop, or a convention (by unit? by kind?)? Who
  imposes it — the teacher, or `/ingest`?
- **Materials arrive over time**, not once. What happens on the second, fifth, tenth addition — is
  ingest re-run, incremental, or does it maintain an index?
- **Does raw material need post-processing to be usable by later agents?** A 60-slide PPTX is not
  something an agent can cite precisely, but `answer` locators (D-019) demand exactly that precision —
  *"slide 18"* has to mean something. This may be the crux: without some extracted, addressable
  representation, the answer-locator design has nothing solid to point at.
- **What does `/ingest` output?** A report only, or a durable artifact (an index, a coverage map) that
  `/plan-units` and the session designer then read?

**Sequencing:** its own implementation step (Step 2 in the plan in `ROADMAP.md`), and its design has
to be settled before that step can start. Not blocking Steps 0–1.

---

## Q-031 — Should the framework split into two repositories at release?
**Resolved by D-049 (2026-11-02).** The framework ships as a plugin in `plugin/` of the development
repository: teachers get a clean artifact, and the spec, the ledger and the code still change in one
commit.

**Raised and deferred 2026-09-12 → see D-034 for the full comparison.** The idea: a development repo
(spec, devlog, its own `.claude`) and a separate always-ready-to-clone teacher repo, with dev sessions
writing into whichever is appropriate.

**Rejected for now** because it destroys spec↔code atomicity — the "update the spec in the same
commit" and "ledger row in the same commit" rules cannot exist across two repos — invents a release
process, and would hollow the dev repo out to documents only, since code, schemas, templates and
agents must live where teachers clone. The immediate problem it was raised to solve (a teacher
getting the developer's `CLAUDE.md`) turned out to be one file, fixed in D-034.

**Why it should be revisited at release** (ties to **Q-016**, ROADMAP Phase 6): by then the spec will
have stopped moving, so atomicity costs much less; `_devlog/` is being deleted anyway; and "a clean,
public teacher repo" becomes a concrete goal rather than a hypothetical. Two repos would also let the
teacher repo go public while development stays private — which is currently coupled to deleting
`_devlog/`. The trade-offs genuinely invert; do not treat D-034 as settling it forever.

---

## Q-029 — The entry quiz could check homework, not only study sessions
**Raised 2026-09-12 by Avin. Not Core — belongs with the Assessment slice (Q-026).**

Today the entry quiz tests that week's Guiding Questions, and its structural job is to make the class
hour depend on the home study. Once homework exists, the same mechanism could also check homework.

**Why it is attractive.** Homework is *not* mandatory every week and spans several units (Q-026), so
it has no built-in accountability loop — nothing structurally notices whether it was done. The entry
quiz is an accountability mechanism that already exists and already costs class time that is already
budgeted. This would give homework the same structural grip the flip gives study sessions.

**Narrowed 2026-09-29 by D-037** (annotated 2026-10-05): the collision below no longer fails
validation. D-037 split the rule: a Guiding Question that exists but belongs to another unit is now
`activity_references_other_unit`, a **warning** — split precisely for this case — and only an id that
exists nowhere is an error. A homework-checking quiz now validates with a warning the teacher may
accept. What remains open is the design question itself (a referencing route through homework, and
the two items in the last paragraph). Original text below.

**The concrete collision to remember.** Homework spans *several* units, but
`activity_references_guiding_question` **errors** when an activity references a Guiding Question that
is not of the current unit (§8.4). A quiz item checking homework covering units 1–3 would do exactly
that. So this idea requires either a cross-unit exception for homework-checking activities, or a
different referencing route (item → homework → its guiding questions). Decide deliberately; do not
let it be discovered as a validation failure.

Also unresolved: whether such an item carries `usage: [in-class-quiz, homework]` (the enum already
allows both), and whether quiz time spent on homework counts as "mapped" against the unmapped-time
cap (D-028).

---

## Q-030 — The class Gem could be a repository students clone and open with Claude Code
**Resolved 2026-12-31 → D-058, D-060.** The students' repository with the AI Mentor is that; the Gem is gone.

**Raised 2026-09-12 by Avin. Not Core — belongs with the Exports slice.**

The Gem is currently a Google Gem: a bundle the `gem-builder` exports, which students use via Gemini
as one study path. The idea is to *also* ship it as a **repository students clone and work in with
Claude Code** — extending the framework's AI-native premise from the teacher to the student.

**Why it fits the project's thesis.** `VISION.md` argues that giving a course an explicit structure
turns it into something agents can operate on. Today that benefit lands entirely on the *teacher's*
side. This is the same bet applied to the student: a study partner that can navigate the actual unit,
its guiding questions and its answer locators, rather than a chat with no map of the course.

**Two constraints to settle before building it:**

1. **Confidentiality — the sharp one.** A student-clonable repo must not carry assessment items with
   their correct answers, distractor rationales, rubrics, or anything exam-related. The course repo
   contains all of that, so this cannot be "the course repo minus a directory" written casually — it
   needs a deliberate *allow*-list, not a deny-list, and git history in the exported repo must not
   contain what the working copy omits. Interacts directly with **Q-002** (exam confidentiality).
2. **Audience.** `VISION.md` §4 scopes the framework to teachers comfortable with git and an AI coding
   tool, and says plainly that is not every teacher. Students are a far broader and less technical
   population, so this would need to be an *additional* study path, never a required one — consistent
   with D-010, where no study path is mandatory.

**Also check it against the boundary** `ROADMAP.md` draws — *"Not planned: student-facing anything…
the framework designs a course; it does not run one."* Distributing study material is arguably still
designing rather than running, but this is the first idea that touches that line, and it should be
crossed deliberately if it is crossed.

---

## Q-027 — Minor flipped-class checks (parked)
**Raised 2026-08-27, relocated here 2026-08-28.** Small structural checks the flipped-class model
does not yet make, none blocking: (1) a session's `duration_minutes` is unconstrained — nothing ties
it to the methodology's `session_minutes`; (2) nothing checks that the sessions' `est_minutes` budgets
*sum* to the declared home-study total (100 min) — *partly covered since D-020: each session's
questions are summed against the session budget (`session_budget_feasibility`, step 4); the unit-level
sum is not*; (3) goals have no core-vs-stretch priority marker.
Pick up after the main content-model and homework passes.

---

## Design-draft agenda — superseded by the vertical-slice plan (D-022, Session 13)
The Session-10 agenda (content model → agent coverage → metrics → lifecycle) is **reorganized** into
vertical slices, each taken design → implement → test → update in turn (see ROADMAP "Build plan" and
D-022). Agent coverage is now settled *within* each slice, not as a separate pass.

- **Core** (now) — content model **done** (D-019, D-020, D-021, D-023, D-025; both the D-019 and
  D-020 open items closed). Remaining: Q-027 (minor, optional). **Core spec is finalized — ready to
  implement + test.**
- **Assessment** — Q-026 (homework, programming assignments, exams).
- **Exports** — Gem builder + PPTX.
- **Metrics** — later; to improve a course/activities once Core is built and taught.
- **Lifecycle** — much later; after the course is taught once.

Q-024 (narrowed) rides along with whichever slice next touches study-time estimation.

---

## ~~Q-032 — Home study that crosses a week boundary~~ RESOLVED
**Resolved 2026-11-16 → D-052: prose only.** Original question kept below.
**Raised 2026-10-05 by Avin's real-course test (D-048).** The teacher wants students to be able to
*start unit N+1's study once unit N's is done* — a light unit absorbing some of a heavy unit's load
(in the test, U02 kept whole and balanced against U03). The methodology fixes four 25-minute
sessions per unit and one unit per week; nothing lets a session be studied a week early, or the load
be balanced across units, so the trade survives only in prose. Decide in the **home-study
increment**: a session flag ("may be started in week N−1"), a per-week rather than per-unit load
check, or prose only.

---

## ~~Q-033 — The class meeting as it really runs: repeated for groups, a TA session, protective quizzes~~ RESOLVED
**Resolved 2026-11-16 → D-053: prose the lesson planner reads**; protective quizzes go to the
Assessment phase. Original question kept below.
**Raised 2026-10-05 by Avin's real-course test (D-048).** Avin teaches the same one-hour class
**three times**, to groups of ≈40 (each student attends one, the same all semester); every student
also has a **weekly one-hour TA session**; and the course uses **protective ("magen") quizzes**,
counting toward the grade only when they help. None has a field: they live in the syllabus body as
prose. They matter to the **lesson planner** (an activity needing whole-class discussion behaves
differently at 40; the TA hour may be where practice happens) and to the workload. Decide in the
**class-hour increment**: a class-format block in `course.yaml` or the methodology (meetings ×
group size), an optional `weekly_components`, or prose the planner reads.


---

## Q-034 — An index of ids and titles in every folder
**Raised 2026-11-21, in the end-to-end run on a test course (`PLUGIN-LOG.md` session 28).**

File names (`02.md`, `U04-I03.md`) say nothing to a teacher who opens the folders herself.
**Proposal:** `classkit index` writes an `INDEX.md` per folder from the files' own titles (id, what,
minutes), run at the end of every command; `validate` warns when one is stale; never edited by hand.
**Cost:** a new command, and generated files in git that show up in every diff.

---

## Q-035 — A `classkit status` that says what is next and what is open
**Raised 2026-11-21, same run.**

The log is history, not state: knowing "where are we" means reading all of `LOG.md`. Open items sit
as prose inside approvals' *Why*, and counts the chat reported itself were wrong in the homework test.
**Proposal:** `status` computes the next step from the files, lists the open items recorded at
approval, and gives every count from code. **Cost:** code in `status.py`; it needs open items in a
form it can read (Q-036).

---

## Q-036 — Log entries: Done · Decided · Open · Next
**Raised 2026-11-21, same run.**

An entry has *Changed, Why, Files*; the teacher's decisions are mixed into *Why*, and nothing records
what is still open. **Seen:** a question the chat raised in one session (is the grade with the bonus
capped at 100?) was in neither the syllabus nor the log, so the next session's list of open items did
not have it. **Proposal:** optional *Decided* and *Open* fields, and *Next*; `status` reads them; old
entries stay valid. **Cost:** amends D-036 — `classkit log`'s flags, every command's log example, tests,
the spec.

---

## Q-037 — Fewer stops: "go ahead" counts as the go-ahead
**Raised 2026-11-21, same run.**

After the teacher has seen a draft and says "go ahead", the chat still asks once more before
writing, and after writing it waits again before logging. **Proposal:** an explicit go-ahead counts
when the write only creates files or replaces placeholders; replacing the teacher's own content still
shows a diff and waits. **Cost:** one safety stop fewer, for new files only; every command's *ask
before writing* text changes.

---

## Q-038 — The class Gem as the default study path before any Gem exists
**Resolved 2026-12-31 → D-060.** There is no Gem; the default path is `kind: mentor`.

**Raised 2026-11-16, in the live run of steps 4–7.**

Every session gets `paths: [{kind: gem, ref: "UNN"}]`, but the Gem is built only in Exports; a review
called it "a path to nothing". **Options:** (a) keep it — the Gem will exist before students see the
course; (b) offer it only when the course has a Gem; (c) keep it, and say in the session that the
Gem is not ready yet. A course may already have a Gem made outside Class Kit (the test course did, and
`/class-kit:build-syllabus` found it). **Cost of (b):** adding the Gem to every session later.

---

## Q-039 — An activity with a reason still warns
**Raised 2026-11-16, same live run; seen again on the test course.**

`activity_without_guiding_question` warns even when the activity gives a `reason`. **Proposal:** no
warning when a reason is given; the unmapped-time cap still applies to all such activities. **Cost:**
amends D-028; the critic still judges whether the reason is a lecture with an excuse.

---

## Q-040 — Protective quizzes and several groups
**Raised 2026-11-16; tested 2026-11-22.**

If the protective quiz is the entry quiz, it carries a grade, and with the same hour taught to three
groups its items reach the next group. **Seen:** asked for variants, `/class-kit:build-unit 1` wrote
twelve items, four per group, one per Guiding Question with the same wrong choices in each group,
and recorded which group takes which items as a note in the quiz activity — no schema change, but
nothing checks it. One item's stem stated another group's answer (caught before writing), and
`/class-kit:review-unit 1` found the variants unequal: one reused the homework's own numbers, another
an exercise's ratio. **Not decided:** whether the entry quiz is the protective quiz; if so, whether a
quiz may hold one item set per group as data, and what checks their equivalence. Otherwise protective
quizzes go to the Assessment phase (D-053).
**Partly resolved by D-056 (2026-12-10):** a quiz holds one version per group as data
(`quiz_group`), and the quiz rules check that the versions are parallel. Whether the entry quiz is
graded is Q-046.

---

## Q-041 — The first class meeting of the semester
**Raised 2026-11-16; tested 2026-11-22.**

Before the first meeting there is no home study yet, and an introduction (the syllabus, logistics)
fits badly in the 10-minute cap. **Seen:** the planner trimmed the introduction to 8 minutes and asked
before raising the cap; its biggest risk was that students would not know about week 1's home study,
which the syllabus never says. **Options:** (a) a "week 0" that is not a unit; (b) the first hour
accepts the cap warning with a reason; (c) a per-unit cap.

---

## Q-042 — Checking that references are correct
**Raised 2026-11-16.**

Code checks that `M0010#page-63` exists, not that the page answers the question, and a free-text
reference ("CLRS §4.5") cannot be checked at all. **Options:** (a) an advisory warning for an answer
that is not a material locator when the book is ingested; (b) rely on the critic, which opens every
answer locator in `/class-kit:review-unit` today. **Cost of (a):** a rule that must stay silent for
courses whose book is not ingested.

---

## Q-043 — Shorter questions to the teacher
**Raised 2026-11-21, in the `/class-kit:build-syllabus` test.**

Each question ran to a screen: the last answer restated, side consequences, several decisions in
one question, sources, a paragraph on what happens if it stays open. **Proposal:** one format for
every command's questions (a rule in `rules/core.md`): one line confirming the last answer; one line
per decision, numbered choices, the recommendation marked; the default in the title; sources only when
asked "why". And ask only what shapes the course; facts the university form needs and no agent uses
(year of study, room, TA, office hours) are TBD by default and listed once at the end — 4 of the 11
questions in the test were of that kind. **Cost:** a teacher who does not ask "why" decides on less
information.

---

## Q-044 — Which units build which outcome, before the units are planned
**Raised 2026-11-21, same test.**

By design (D-021) the link is recorded bottom-up, in each unit objective's outcomes, once the unit is
planned; `unit_map` only says which units exist. Until then the draft's outcomes-against-units table
lives only in the chat — a new session had to guess it again. **Seen:** `/class-kit:plan-unit 1` read
the syllabus body's sentence on which weeks build which outcome and checked its objectives against it.
**Options:** (a) leave it; (b) the draft writes the table into the syllabus body as prose; (c) an
optional `outcomes` list on each `unit_map` entry. **Cost:** (b) can go stale; (c) keeps the link in
two places that can drift, like a unit's title (D-040).

---

## Q-045 — Where the answers and private files are kept
**Raised 2026-11-22, in the `/class-kit:build-homework` test.** **For the homework module too (HW-D35).**

Homework answers (`assessments/answers/`) and private materials are gitignored by design (HW-D35,
D-040): no backup, no history, nothing in a colleague's clone, and a TA gets them only from the
teacher. The command ends with "back them up" and nothing says where. **Not decided:** where a
course keeps them and who may see them; whether the framework knows the place. **Options:** (a) a
private cloud folder, copied by hand; (b) a separate private repository for the teacher and the TAs;
(c) as (b), and `course.yaml` names it, so `classkit doctor` can say what is not backed up.

---

## Q-046 — Is the entry quiz graded?
**Raised 2026-12-10.** Builds on D-056; the open part of Q-040.

`/class-kit:build-unit`, the assessment-writer and the lesson planner call the entry quiz
"diagnosis, not a grade". A quiz that counts for a share of the final grade was asked for. **For:**
students get a reason to do the home study before the meeting. **Against:** a graded quiz invites
guessing and passing answers on — the versions answer the second, not the first. Google Forms gives
no negative points, so a guess is worth more than "I don't know", which then tells the teacher
little. The forms collect a typed email, not a verified one. And grades are student data, which the
framework keeps out of the repository (HW-D33); the roadmap puts "student-facing anything —
submissions, grades" out of scope. **Not decided:** whether the quiz is graded; if so, where its
weight is said (the syllabus's grading section, which the agents read, or a setting), whether a
wrong answer costs points (in the responses' Sheet — the forms cannot), and whether the forms ask
for a verified sign-in.

## Q-047 — What the Companion Agent logs
**Raised 2026-12-17.** Builds on D-057 (stage 3).

The Companion Agent runs on the student's own computer, in Claude Code, Codex or the like, and can
send a record of each session to the course's server (`companion.api_url`) — by a hook where the tool
has one, by an instruction in the agent's repository otherwise. **For a full transcript:** the
teacher sees what students actually asked and where they got stuck. **For a summary** (the unit, the
Guiding Question, the questions asked, the time): far less personal data, and it fits where a
transcript may not. **Not decided:** which; whether sending is opt-in (it should be, and the student
should see what is sent); what is never sent (file contents, paths on the student's computer); and
whether the university must agree first.
