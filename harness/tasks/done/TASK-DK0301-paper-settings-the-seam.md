---
id: TASK-DK0301
title: "Paper settings: the seam between what the owner sets and what the engine composes"
owner: "Dhruv Khatod"
branch: ""
base: "eb6b19d446cac04dbca401c787a1470532b937d7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A design note that names the seam between **what the owner sets** and **what the engine composes**: which settings the
paper takes, how each reaches the contract, and what the plan records so a reader can see whose choice it was.

## Non-goals

- Writing code. This is a design note with a decision table.
- Reader appearance (font, theme, thumbnails) — client-side, already works, and it must keep working on top of a plan.
- Media settings (video, audio). `TASK-DK0302` covers the block model they need.

## Definition

**Reading.** There are three settings layers today and **they do not meet**:

| layer | where it lives | what it reaches |
|---|---|---|
| reader appearance (font, theme, thumbnails) | `frontend/src/lib/reader/ReaderAppearance.svelte` + `settings.ts` | the reader, client-side, per user |
| profile/paper settings (sections, window — now 30d, muted sources) | `profiles.layout` (jsonb) | the **legacy** composer (`services/compose.py`, v8) and selection |
| block/look settings (ADR-0076 intent: look, width, max) | block settings on editions | the **legacy** composer |

`build_intent(material, shape=…, sequence=…, stance=…)` reads **none of them**. So today the owner's settings and the new
engine are disjoint: the engine composes what the material and the stance say, and the profile's knobs never touch it.

**Assumptions.** (1) ADR-0071's three authorities hold — the material decides, the stance decides, the owner **pins** — and a
setting is either an *input* to a decision or a *pin* on an outcome; nothing else. (2) A setting earns its place only if it
changes a perceivable outcome, has a good default, and is explainable in one sentence (the project's rule). (3) The plan must
record who decided what, in the same `{kind, code, params}` shape as every other decision.

**Ambition.** Goal beyond the goal: the owner can sit down, set the paper and see the change — and the plan says *that was
your pin* rather than pretending the material chose it.

**Rewritten ask.** Propose the minimal setting set that matters, each with: what it changes, its default, where it enters
the contract, and what the plan records. Name the ones to **refuse** (too fine, already implied, or a stance's job) with the
reason. Say what must exist in the composer before a setting can work — the page range interacts with placement, the columns
setting with `DK0298`, the stance pick with `voice.py`.

**Falsifiers.**

1. Every proposed setting changes a plan field a reader can see, and the note says which field.
2. Every setting names its default and a one-sentence explanation.
3. The note lists refused settings with reasons, and at least one is refused because it is the stance's job.
4. It says what the owner's **pin** does that a setting cannot — and whether a pin can be overridden by the sequence.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Read the three layers and the intent entry point; list every knob and where it stops.
2. Write the decision table (setting → changes → default → enters at → recorded as).
3. List refusals, then the composer prerequisites in dependency order.

## Progress
- 2026-11-11: note written. Six settings earn a place, nine are refused (one because it is the
  stance's job, three because they belong to another decision-maker), three cannot work yet and
  each names the pass that unblocks it: the page range needs DK0300, columns need DK0298 Phase B,
  and the stance pick needs `voice.py` to record an owner's reason.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

**Two facts decide every row below.** (1) A setting is either an **input to the material** or a
**pin on an outcome** - nothing else. (2) The engine reads exactly four things - material, box,
sequence, stance - so a setting has four doors, and `build_intent(material, shape, sequence,
stance)` opens only the last two. A setting that enters at no door is a preference of a layer that
already owns it.

### The settings that earn a place

| setting | what a reader sees (plan field) | default | enters at | the plan records | why it earns a place |
|---|---|---|---|---|---|
| **window** (days) | which items an edition could print (`material_sha256`, `segments`, `accounting`) | 30 | selection -> material | `source`, and a constraint `window.days` | a paper with no window prints everything ever written |
| **sections** (which desks print) | the section run, and the quiet ones named (`pages[].section`, `structure`) | every subscribed desk | selection + sequence | constraint `sections.allowed`; one row with a reason per desk that had no material | a reader of two desks should not page past three they never read |
| **muted sources** | what is absent, and why (`exclusions`; `held[].code = held.muted-source`) | none muted | selection | the exclusion row with its source and the mute's reason | honesty: the book says what it did not print |
| **page range** (`pages_min`, `pages_max`) | how long the paper is (`pages` length; `held[].code = held.budget` when it cannot reach the floor) | 4-16, the lead's existing ceiling | sequence, as a constraint | the bound, and every held item's number beside it | the owner knows the commute; the engine knows the day |
| **columns** (a *narrowing*, never a raw count) | `body_grid.columns` and `would_be` | the count the stance earns | stance overlay | `pinned-by-owner` when it differs from `would_be` | a picture page wants a different column rhythm than a reading page |
| **stance** (a re-roll) | the whole voice (`stance {name, label, reason}`) | the material's own choice | `voice.plan_shapes(shapes, stance=...)` | `stance.reason` naming the owner, not `null` | today it is the only lever, and it records nothing |

### Cannot work until the composer can honour them

- **page range** needs whole-story placement (`DK0300`): a ceiling that can cut a story prints half
  a piece and reconciles as a split, not a page.
- **columns** needs `DK0298` Phase B: the plan states one column (`body_grid.columns: 1`,
  `would_be: 2`, `pending: "dk0298-phase-b"`) until the paginator fills a grid, because a paper
  drawn in columns it cannot fill is worse than an empty right half.
- **stance** works mechanically today and is dishonest in the record: an override writes
  `stance.reason = null`, so an owner's re-roll is indistinguishable from nobody's evidence. It
  needs `voice.py` to accept an override *with* a reason (`stance.owner-pin`).

### Refused, and why

| refused setting | because |
|---|---|
| body size, measure width, justify, an italic head | **the stance's job.** The sheet is the evidence (`directions-scale.html`); a slider beside it makes the sheet advisory. `[measure] justify` and `[type] title_italic` are *stance* fields for exactly this reason. |
| the type scale as sliders | the same, plus the reading floor: an 11px body is below the one thing the north star calls non-negotiable. |
| turn / photo essay on or off | **the gesture budget's** (ADR-0071 §3). A gesture on every page is no gesture. |
| which item leads, which is featured | **the material's, not a setting** (ADR-0076 amendment 01: *a choice is not an outcome*). A pin may name it; a slider may not. |
| a fill or air target ("fill to 90%") | **the banker's.** An air percentage makes `short-for-material` unreportable. |
| the baseline grid step | unperceivable, internal (2.5px), and every derived leading divides by it. |
| crop ratios, an upscale floor | role-fixed crops and the 300px floor: a slider that lets a 300px picture fill the measure is a page that lies about its material. |
| font, theme, thumbnails | **the reader's**, client-side, and they must keep working over a plan. Refused as *paper* settings, not refused outright. |
| per-section stances | deferred, not refused: ADR-0071 §1 calls it a later setting, and it needs the section run to be a first-class object first. |

### The pin

A setting is a **rule for every edition**; a pin is **this edition's exception**, remembered so an
archive re-renders the same paper. The pin enters as a constraint the plan must obey -
`{kind: "owner", code: "pinned-by-owner", params: {what, value, at}}` - and the field it decided
says so (`pages[].role`, `stance.reason`, `body_grid`).

**A sequence may not override a pin.** If a pin cannot be honoured - the pinned lead has two blocks
- the plan refuses with both names, the pin and what the material offered, instead of falling back.
A silent fallback is the defect the whole reasons discipline exists to stop.

**In one sentence:** settings decide what is in the room, the pin decides *this* paper, and the
material and the stance decide everything else - a slider that reaches into their half is a second
author.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The engine reads four inputs and none of the owner's three settings layers. | `grep -rn "build_intent(" backend/app` -> the signature; `backend/app/composition/intent/contract.py` -> `Contract` fields | `material, shape, sequence, stance`; `Contract` carries `source`/`box`/`constraints`, no profile field | reader appearance reaches the reader by design and is not the engine's to read |
| Each proposed setting names a plan field a reader sees (falsifier 1). | this note's table, column 2 | 6 rows, each a field the plan already prints or a named constraint | a field that does not exist yet ("page range bound") is named as a constraint, not claimed as printed |
| Each refused setting has a reason, and one is the stance's (falsifier 3). | the refusal table | 9 refusals; body size / measure / justify are the stance's | a refusal is a judgement; the owner may cut a row |
| The pin cannot be overridden by the sequence (falsifier 4). | note, "The pin" section | a pin that cannot be honoured refuses with both names; no fallback | nothing enforces it yet: no pin exists in the contract |
| Three settings cannot work yet, each naming its pass. | note, "Cannot work until..." | page range -> DK0300; columns -> DK0298 B; stance -> `voice.py` reason | DK0300's landing state is read from the task, not measured here |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none for the note. The *settings themselves* wait on: `DK0300` (whole-story placement) for the
  page range, `DK0298` Phase B for columns, and a `voice.py` override with a recorded reason for
  the stance pick.

## Terminal Status
- **Current state:** design note delivered; no code, no plan field written.
- **Next action:** the owner accepts or cuts rows, then each accepted setting becomes its own task
  in the pass it enters (selection, sequence, or the stance overlay).
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
