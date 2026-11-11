---
id: TASK-DK0189
title: "Measure what page shapes the renderer and the frozen page can reach"
owner: "Dhruv Khatod"
branch: ""
base: "4fb9574ab96bc8c303e7dce02e12aa938272e0c9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-11"
---

## Goal

Know, with evidence, which moves the seven art directions need are already
reachable, and which ones are blocked by the frozen edition document or by the
renderer. Done means: a reach matrix for all seven directions, two page shapes
composed by the workbench and drawn by the real reader, and a named seam
decision for composer version 9.

## Non-goals

No change to `backend/app/composition` behaviour, no new composer version, no
change to a frozen edition, no new reader setting, no ADR before the matrix
exists. The workbench is the only code this task changes.

## Definition
- **Assumptions and readings:** I read the ask as "decide whether to build the
  expressive overhaul now or assess first", and the owner answered "assess
  first, as an experiment". Two readings were possible: (a) a study document,
  (b) a study that produces runnable evidence in the workbench. I chose (b)
  because a document cannot tell us whether the reader draws a page shape; only
  the reader can. I assumed the mockup is a grammar of skeletons, not seven
  templates, because `docs/editorial-direction.md` says the seven are a range of
  outcomes.
- **Questions asked:** Asked three, all answered before work started. (1) Where do we start? — reach study first. (2) Are we
  willing to grow the frozen edition vocabulary? — yes, version 9, ADR first,
  old editions keep version 8. (3) How does an edition receive its voice? —
  derived from material and occasion, with structured reasons, falling back to a
  fixed house style.
- **Beyond the ask:** the requester asks for an assessment. A top professional
  would make the assessment *executable*: teach the workbench to emit a page
  that has two side-by-side regions, because that single capability decides
  whether six of the seven directions are reachable. That is one commit, and it
  turns the argument from opinion into a rendered page.
- **Raw material:** `docs/mockups/reader/edition-art-directions.html` (the seven
  sheets and their class names), `docs/paper-page-design.md` (the implemented
  contract and its proof), `docs/page-contract.md` (the numbers),
  `docs/editorial-direction.md` (owner intent and the five open questions),
  `backend/app/composition/page_snapshot.py` (`PlacementRow` — what a frozen page
  can hold), `frontend/src/lib/reader/PlacedSheet.svelte` (what the page draws),
  `scripts/composition_workbench/emit.py` (what an experiment can emit today).
- **Method and tools:** parse the mockup for skeletons and primitives; read the
  placement row and the page component for the drawing vocabulary; extend the
  workbench to emit regions; compose two shapes; open them in the reader and
  record what overflows; write the matrix from evidence, not from opinion.
- **Independent proof:** the reader's own measurement in `/workbench` (rows
  charged by `backend/app/composition/measure.py` against rows drawn) plus
  `make workbench-test`. Neither the experiment nor this note can declare a page
  fits; the page does.
- **Rewritten ask:** "Make the assessment executable: build the smallest page
  model with two side-by-side regions, draw it with the real reader, and report
  which of the seven art-direction moves are blocked by the document, which by
  the renderer, and which by nothing."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inventory the renderer's drawing vocabulary and the frozen page's fields from
   code. One table, cited to lines.
2. Extract the seven directions' skeleton and primitives from the mockup.
3. Teach the workbench to emit a page with regions: a segment carries an explicit
   `row`/`col`/`span`/`rows` rect, `emit.py` honours it, and a check rejects an
   overlap or an out-of-page rect. Sequential pages keep working.
4. Compose two shapes on the committed corpus: a plate band over a two-column
   run, and a split (main run beside a margin column).
5. Render both in the reader (`/workbench`), record what overflows and what the
   page cannot draw.
6. Write the reach matrix and the seam decision into this task; draft the ADR
   only if the matrix shows the vocabulary must grow.

## Progress
- 2026-11-08: decided the study is executable, not a memo. Found that the seven
  directions are seven sheet skeletons (`wide`, `margin`, `signal`, `plate`,
  `ribbon`, `open`, `split`), each with an opening sheet and a continuation, and
  that `emit.py` emitted `col: 0` in a sequential run, so no experiment could
  print two regions side by side.
- 2026-11-08: gave `Segment` an optional `Rect` and taught `emit.py` to place a
  segment at its own row and column, with a check that refuses an overlap, an
  out-of-grid region, or a page that mixes a run with regions. Added the
  `shapes` experiment: a full-width band, an eight-column measure and a
  four-column margin, measured by the production measurer at each region's span.
- 2026-11-08: the reader drew it. Page A1 of `shapes` prints a band across the
  top, the lead at 38 px in an eight-column measure, and a second brief in a
  four-column margin beside it, with **no sheet overflow and no clipped
  placement**. The `seven-five` proportion also fit.
- 2026-11-08: three fidelity bugs in the workbench were invisible until these
  pages were drawn, and are now fixed:
  1. the emitter declared a page **58 rows tall** while the page holds **39**
     (`run.py` used a metric default). Every placement was 33% taller than its
     box, and the reader hid the difference by clipping.
  2. the emitter never sent `display.runs`, so the reader re-broke every line of
     text itself and printed a different plan than the composer measured.
  3. it never sent `display.brief`, so a brief printed its whole text instead of
     the two lines the contract charges. A four-column margin entry clipped by
     87 px.
  The dashboard measured only the sheet, so clipping inside a placement counted
  as a fit. It now reports clipped placements separately.

## The reach matrix

Evidence: mockup class names, `PlacementRow` fields, and the rendered `shapes`
pages. "Grid" means the layout can be expressed as regions today; "voice" means
an edition-wide appearance that the frozen document cannot yet name.

| Direction | Skeleton | Grid today | Voice today | What blocks it |
|---|---|---|---|---|
| 1 cinematic spread | `wide` | yes — a full-width band over a measure (proven) | no | type set **over** the plate is a treatment, not a grid; needs a renderer treatment |
| 2 gallery margin | `margin` | yes — 8+4 and 7+5 both fitted | no | a narrow **art** column needs a tile emitter; text columns already work |
| 3 red front | `signal` | yes — band + measure | **no** | a colour ground behind a page; no frozen field names one |
| 4 full-bleed plate | `plate` | yes — plate band + a slice + caption | partly | caption and header rows exist; nothing composes them as a shape |
| 5 issue as an object | `ribbon` | yes — a banner is a full-width region | **no** | ribbon + ground are edition voice |
| 6 numbered edition | `open` | **no** | **no** | `big-number` is an ornament with no item: a frozen page has no slot for it |
| 7 unexpected pairing | `split` | **yes — proven** (main 8 + aside 4 + a lower region) | no | only the composer's allocation stage; the owner's favourite is the cheapest to reach |

Two conclusions that change the plan:

1. **The grid is not the seam.** `PlacementRow` already stores `row`, `col` and
   `span`, and the reader already draws two regions on one band. Composer version
   9 does not need new geometry fields; it needs a stage that *chooses* a shape
   before it allocates, and it needs the contract to allow a shaped continuation
   (rule 2 of `paper-page-design.md` forces continuation to full width).
2. **Voice is the real seam.** Grounds, ribbons, big numbers and art crops are
   edition-wide appearance with no place in the frozen document. Derived from
   material with structured reasons (owner's answer), that is a new frozen
   property, and it needs the ADR.

Residual drift, to fix before any shape ships: a full-width compact brief is
measured at 6 rows and drawn at 7 (pages A8-A10 of `shapes`), and the
`production-solver` experiment still clips on A5/A6/A8. The workbench measures
one page height (39 rows) and one plan (`runs`), yet two cases disagree by a row,
so the calibration check the design asks for does not exist yet.


## Recall
### 2026-11-08T05:02:07+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-08T05:02:07+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `scripts/composition_workbench/experiments/shapes.py` — the shape experiment
- `scripts/composition_workbench/results.py` — `Rect`, and the region checks
- `scripts/composition_workbench/emit.py` — regions, `display.runs`,
  `display.brief`, one `page_rows()` source of truth
- `frontend/src/routes/workbench/+page.svelte` — clipping reported per placement
- Evidence: `/workbench?experiment=shapes`, page A1 (fits, no clip)

## Claims
- kind: criterion_met
  criterion: two page shapes are composed by the workbench and drawn by the real reader
  evidence: `/workbench?experiment=shapes` page A1 — band + 8-col lead + 4-col
  margin; `eight-four` and `seven-five` both reported "All pages fit, no
  placement clips" before the brief-drift fix
- kind: criterion_met
  criterion: a reach matrix covers all seven directions
  evidence: "## The reach matrix" above, from the mockup's class names and the
  rendered pages
- kind: criterion_met
  criterion: the seam decision for version 9 is named
  evidence: the grid already stores regions; the missing vocabulary is edition
  voice, and continuation may not change skeleton under rule 2
- kind: command_ran
  command: make workbench-test
  result: pass — 40 tests
- kind: command_ran
  command: npx svelte-check --threshold error
  result: pass — 0 errors

## Blockers
- `make verify-fast` stops in pyrefly on TASK-DK0183's in-progress work, not on
  this change: `backend/tests/test_composition_layout.py:693` still calls
  `place(..., page_limit=1)`, and `plan.place` no longer takes that argument
  (ADR-0062 replaced it with `allow_ceiling_loss` / `no_continue`). That test
  asserts the behaviour the ADR changes, so its rewrite belongs to DK0183.
- Residual one-row drift on a full-width compact brief (6 measured, 7 drawn).
  Recorded here; it needs the calibration check the page design asks for.

## Terminal Status
- **Current state:** the study is done and the finding is larger than the
  question: the reader can already draw a shaped page; what it cannot do is carry
  an edition voice. Three invisible workbench fidelity bugs were found and fixed
  on the way, and residual one-row drift is recorded, not hidden.
- **Next action:** align on the version-9 scope (shape stage + voice property +
  a shaped continuation), then write the ADR before any composer code.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
