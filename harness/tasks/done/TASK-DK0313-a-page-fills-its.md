---
id: TASK-DK0313
title: "A page fills its columns, and a turn is not a narrow page"
owner: "Dhruv Khatod"
branch: ""
base: "cb363780a315ad0a357c5cd67fafaf7639cef01c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "tooling"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** <what you assumed, and the interpretations you
  saw; say why you chose this one>
- **Questions asked:** <the questions you put to the owner and the answers you
  got; write "none needed — one reasonable approach" when the ask was specific>
- **Beyond the ask:** <what a top professional in this field would do here that
  the requester is not asking for>
- **Raw material:** <the rawest sources to work from — spec sections, invariants,
  a failing repro, real data — not a digest or summary of them>
- **Method and tools:** <the specific methods and tools to use>
- **Independent proof:** <what, other than the agent or the requester, would
  show the result is right>
- **Rewritten ask:** <the request restated to ask for exactly the above>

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
1.
2.
3.

## Progress
- 2026-11-11: the fill is CSS plus one measurement. `column-fill: auto` on `.body`, `--body-h` per
  page from the plan's content box, and the page's column count applied after the sheet is built.
  The drawn page box is unchanged on all four plans (1123/881) and three overflowing pages now fit.
  `--measured` is blocked by a plan/box drift (`geometry.columns` 2 vs 1) that Phase B introduced.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

**The height is measured from the plan's own numbers, not from the live sheet.**
`applyBodyHeight()` reads `--content-h` (881 on A4, from `intent/geometry.py`) and subtracts what
sits above the body — `body.top − sheet.top`, which is the head, deck and byline — and what sits
below its region (a stat or a held list on the same page). On a `long-read` continuation page with
no head that is **880.95px**; on a page with a deck and byline it is that much less. Reading the
plan's number rather than `sheet.bottom` is what keeps the definite height from feeding back into
the page box.

**The change, surface only:**

```diff
 /* slice.css */
 .body {
   column-count: var(--body-columns, 1);
+  column-fill: auto;                 /* fill column 1, then column 2: not balance */
+  block-size: var(--body-h, auto);   /* `auto` needs a definite height; slice.js measures it */
   column-gap: var(--body-gutter, 0px);
```

In `slice.js`: `applyBodyHeight()` sets `--body-h` per page, **only** for a page whose grid has two
or more columns, and `applyPageGrid` now runs *after* the sheet is populated so the page's count is
on the body the fill rule asks. One column keeps `balance`/`auto`, so a front draws exactly as it
did. No `backend/app/` file was touched.

**Falsifier 1, measured** (`stance-dom.mjs`, a reading page with more than one column of text):
`column-fill: auto`, column 1's last line within **30px** of the sheet's foot, column 2's first line
within **30px** of the body's top. In the four real plans, 5 of the 19 two-column pages carry a
second column today (2, 1, 3); the rest hold less than one column of text, because the paginator
still gives a page *one* column's worth — that remainder is Phase B's, not the fill rule's.

**Falsifier 2, the drawn page box:** unchanged and measured at 1500px across `long-read`,
`image-heavy`, `directory` and `sparse` — **every page 1123px, every sheet 881px**, and three
`long-read` pages that used to overflow (1185, 1128, 1153) now draw at 1123 because their columns
are filled rather than balanced.

**`--measured` does *not* bind, for a reason outside the surface.** `build.py --measured synthetic`
refuses: `geometry: the plan draws a4 in another box than today's`. The differing field is
`columns` — the plan's `geometry.columns` is the edition's count (**2**, set by `grid_of` in
`pagination.placement`) while `A4.as_dict()` still says **1**, and `build.py:232-239` compares every
field of today's box. That check has been unsatisfiable for every plan built since `DK0298` Phase B;
the fix is a backend/build decision (compare the drawn box's own fields, not the edition's column
count), and it is not mine.

**The turn-page observation.** `furniture.grid_columns` already implements it: a `reading` page
whose number is a multiple of `TURN_EVERY` gets **1** column, and the plans show the rhythm
(2, 1, 2, 2, 1 …). But that column is drawn at `box.measure_w` — **465px, 62 characters**, the same
measure as a front, not a *narrow* column. If "narrow" is the intent (a third-column measure or a
half-measure), no number states it: `page_grid`'s one-column branch has one width for every
one-column role. That is the plan half of this task and needs sequencing.


## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A two-column page fills column 1 to the foot before column 2. | `node --test scripts/slice/tests/stance-dom.mjs` -> "fills column 1 to the foot" | 5 DOM tests pass; gaps <= 30px both ways | the fixture's text is invented, not a real page |
| The drawn page box is unchanged. | Chromium over four fresh plans at 1500px -> page height, sheet height | every page 1123, every sheet 881; three pages that overflowed now fit | `--measured` cannot bind: plan `geometry.columns` 2 vs `A4.as_dict()` 1 |
| The front is unaffected. | the same run, one-column pages | `column-count 1`, body 465px, no `--body-h` | the front's underfill is the paginator's |
| No renderer grew a page by guessing. | `node --test scripts/slice/tests/` (12) and `pytest scripts/slice/tests` (16) | all pass | the turn column's width is a plan rule, not measured here |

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
- none

## Terminal Status
- **Current state:** surface fix delivered and measured; the plan half (the narrow turn column) is
  observed and left to the owner to sequence.
- **Next action:** sequence (a) the narrow turn-page column as a plan rule, (b) the `build.py`
  geometry check that Phase B made unsatisfiable.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
