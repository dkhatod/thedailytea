---
id: TASK-DK0298
title: "The page has columns; the plan never fills them"
owner: "Dhruv Khatod"
branch: ""
base: "11d6db0b696f0887c6b9f5c0c9d3f9132799c319"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A page fills its own column geometry. The stance says how many columns a body takes (`columns_body = [2, 3, 4]`), the box
says how wide each is, and the paginator places blocks into them — so the right half of an A4 page is not empty.

## Non-goals

- The banker (a page that ends short of *material*) — this is about *width*, not height.
- Column-aware pictures and plates (a picture spanning two columns). Name them in the plan as out of scope.
- The phone: one column by definition; the stance's `[1, 2]` for Field Notes still applies to A4.

## Definition

**Reading.** The owner, looking at the drawn A4 page: *"still a lot of space on the right half of page, and even at the
bottom there are parts with space where a paragraph could have fit."* The right half is not a rendering accident. Three
numbers disagree and nobody reconciles them:

| where | says |
|---|---|
| `geometry.PageBox.columns` | **1** — every page is a single column |
| `broadside.toml` `[measure] columns_body = [2, 3, 4]` | two to four columns, depending on the page |
| the surface | `--measure: min(text-w 658, --dt-measure-px 465)` → the text is **465px inside a 658px column** |

`columns_body` is read by **nothing** in `backend/app/composition/`. So the paper is a single 658px column drawn at a 465px
readable measure: **193px of every page is empty by construction**, and the measure cannot simply be widened because 658px
at 15px type is well past the 465px the stance allows.

The bottom space is the smaller half of the same picture: pages end where the next block does not fit (81–182px on the
measured plan), and the last page of each story is short by source exhaustion.

**Assumptions.** (1) The stance is the author of the column count, per page role if it says so, and the box derives the
column width and gutter from it. (2) The paginator places into a column with the remaining height, then moves to the next
column on the same page, then to the next page — capacity per column, not per page. (3) A block taller than a column
continues in the next, with the existing continuation rules; a block taller than a page keeps its current escape
(`break.block-too-tall`).

**Owner's decision, 2026-11-11: relax the character floor for a multi-column body.** The arithmetic that decided it, checked
by hand at A4's 657.6px content width and 15px body (7.5px per character):

| columns | column width | characters | stance allows 52–62 |
|---|---|---|---|
| 1 | 657.6 | 87.7 | too wide — this is the 465px measure clamp |
| 2 | 316.8 | 42.2 | **below the floor** |
| 3 | 203.2 | 27.1 | below the floor |
| 4 | 146.4 | 19.5 | below the floor |

and 52 characters in two columns needs **804px of a 793.7px page** — so with one range, multi-column A4 is geometrically
impossible. The 52–62 range is a **single-column reading rule**; real newspaper columns run 30–45. So:

- **`[measure] characters` stays the single-column rule** (52–62) and applies when a page's body is one column.
- **`[measure] characters_multi` is added** as the multi-column rule, proposed 30–45, and applies when the body is two or
  more columns. 2 columns at 316.8px = 42.2 → **legal**; 3 at 203.2 = 27.1 → **not legal** until the margins or the body size
  change, and the box must refuse it with the number.
- **`columns_body` becomes real**: the stance's list is tried in order, the first count whose column width clears
  `characters_multi` wins, and the plan states which and why (the same evidence shape as the stance choice).

**Ambition.** Goal beyond the goal: the page's geometry is *earned* — the stance chooses the columns, the box measures them,
and no page carries a column of white it never asked for.

**Owner's follow-up, 2026-11-11 — the grid varies by page role, it is not one setting.** *"I wonder if two columns
becomes so dense and boring it's harder to read? or maybe is there a better layout between the two, or the curation can
switch based on what it's aiming for?"*

The machinery to answer that **already exists**: `slice.css` lays the sheet out as a **12-unit grid**
(`grid-template-columns: repeat(12, minmax(0,1fr))`), every region carries a `span` (`--span`), and today every region spans
12. So *how wide a region is* is already a plan field — the missing pieces are the **span per page role** and the measure
inside it.

So the grid is chosen per page role, not per edition:

| page role | span | measure inside | why |
|---|---|---|---|
| **front** (the invitation) | 12 | **one column, 62 chars** | the lead reads wide; a two-column front is a wall |
| **reading** | 12 | **two columns, 42 chars each** | the body is where density belongs |
| **feature** | 12 | one wide column, with a **device spanning both** | a full-measure quote or picture breaks the run |
| **briefs / department** | 12 | two columns of the `row`/`brief` look, not prose | a list is not a column of text |
| **close** | 12 | one column | it is a note, not a page |

**Confirmed by the owner, 2026-11-11**: *"it should vary, feel curated… I like the feeling of it not being monotonous."*
So **monotony gets a falsifier**, not a mood. The paper's variation has a mechanism already — the stance's gesture budget
(`gestures_up_to_6_pages = 2`, `gestures_up_to_16 = 3`) — and a grid can be checked:

- **the front is never two columns** (a two-column front is a wall, and it is the page that decides whether a reader starts);
- **no three consecutive content pages carry the same region shape** — the inside has to change gear;
- **every edition with three or more content pages carries at least one spanning device** (a pull quote or a picture across
  both columns) unless the stance's gesture budget is exhausted, and if it is, the plan says so.

That is what "curated" means here in a form a test can hold: variation that is *earned and bounded*, not a different layout
every page.

This is what keeps two columns from being monotonous: **the front is not two columns, and a spanning device interrupts the
inside.** The variety is the paper's, not a setting's.

**Rewritten ask.** Two phases, in this order.

- **Phase A (stance + surface, `d4240bf9`)**: add `characters_multi`, make the box derive a column count from
  `columns_body` and the new range, carry `{columns, column_w, gutter}` in the plan, and give the surface `column-count` /
  `column-gap` driven by those plan fields — no hard-coded numbers in the CSS.
- **Phase B (paginator, `aafa63dd`)**: place blocks column by column, capacity per column, continuation and devices across
  a column break.

**Falsifiers.**

1. `long-read` A4: every printed page's text width equals its column set (N columns × width + gutters), and the surface
   renders the same width — measured, not asserted from the plan alone.
2. `columns_body` is consumed: a stance with one column renders one, a stance with three renders three, and the plan states
   which it used and why.
3. Placement order is reading order across columns: a block that continues in the next column is cued, and no block appears
   twice.
4. Nothing regresses: the six one-item goldens may move (this changes pagination — say by how much and why), the multi-item
   table is reported before/after, and `check_contract`/`reconciled` stay zero.
5. Page counts before/after per snapshot and shape, with the pass, and the fill of each page.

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

1. Confirm where the column count belongs (stance → box) and what a gutter is in `geometry.py`.
2. Place column by column; keep continuation, cues and devices working across a column break.
3. Report the fill table; then the surface width proof.

## Progress
- 2026-11-11: **Phase A done.** `characters_multi = [30, 45]` (both stances) is the multi-column rule and
  `characters` (52-62) stays the single-column one; the box derives `{columns, column_w, gutter}` from
  `columns_body` and states it in the plan; the surface draws `column-count`/`column-gap` from those fields.
  Measured: A4 broadside = 2 columns of 316.82px, 24px gutter, 42.2 characters; the text stands at x=391 and
  x=732 (stride 341 = 316.82 + 24). Three columns is refused with `27.1 < 30`. Phase B (placement) is next and
  has not been started.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

**Phase A: the plan now states the body grid**, and the surface draws exactly it.

```json
"body_grid": {
  "columns": 2, "column_w": 316.82, "gutter": 24.0, "characters": 42.2,
  "rule": [30, 45],
  "tried": [{"columns": 2, "column_w": 316.82, "characters": 42.2, "rule": [30, 45], "legal": true}]
}
```

| stance (A4, content 657.64px, body 15px) | columns | column_w | gutter | characters | rule | why |
|---|---|---|---|---|---|---|
| broadside `[2, 3, 4]` | **2** | 316.82 | 24.0 | 42.2 | 30-45 | the first count that clears the multi floor |
| field-notes `[1, 2]` | **1** | 465.0 | 0.0 | 62.0 | 52-62 | its list offers 1 first, and 1 is the measure |
| broadside, phone | 1 | 358.0 | 0.0 | 47.7 | 52-62 | a phone is one column by definition |
| wide page, no sequence | - | - | - | - | - | no pages cut, no columns chosen: the key is absent |

A count that cannot be read is refused, not reduced: `columns=(3,)` on A4 raises
`columns/below_floor {columns: 3, column_w: 203.21, characters: 27.1, floor: 30}`; `(4,)` gives 19.5.

**The CSS diff** (`surface/slice.css`) - no number of its own, all three from the plan:

```diff
 .body {
+  column-count: var(--body-columns, 1);
+  column-gap: var(--body-gutter, 0px);
-  max-width: var(--measure);
+  max-width: min(var(--text-w, 544px), var(--body-w, var(--measure)));
   font-size: var(--dt-body-px);
```

`slice.js` `applyBodyGrid(plan.body_grid)` sets `--body-columns`, `--body-gutter` and `--body-w`
(`columns * column_w + (columns - 1) * gutter` = 657.64px). The drift gate is
`test_the_column_grid_is_the_plans_and_not_the_stylesheets` (no literal count or gutter in the CSS, no
316.8 anywhere in the surface) plus the DOM measurement.

**The five Phase A falsifiers**, each a test: `backend/tests/test_composition_columns.py` (11 passed),
`scripts/slice/tests/test_stance_tokens.py` (16), `scripts/slice/tests/stance.test.mjs` (11),
`scripts/slice/tests/stance-dom.mjs` (3, Chromium). The third: a one-column body is the 465px measure
(62.0 characters), never the 657.64px box (87.7) - the same clamp the surface has always applied.

**Where the gutter lives, against the task's Plan.** `GUTTER_PX = 24.0` is in
`stance/measure.py`, not `geometry.py`: geometry sits on its ceiling (293/296) and the gutter is a
divisor of the grid rather than a box dimension, and the plan states it so the surface never types it.
Phase B may pass its own.

## Claims (Phase A)

| claim | probe | result | not proved |
|---|---|---|---|
| `columns_body` is consumed: two stances take different counts on one box | `uv run pytest backend/tests/test_composition_columns.py -q` | 11 passed; 2 vs 1 | which count *fills* better is Phase B's |
| A count that cannot be read is refused with its number | same | `27.1 < 30`, `19.5 < 30` | the refusal is a raise, so a bad stance cannot print at all |
| The surface draws the plan's grid, measured | `node --test scripts/slice/tests/stance-dom.mjs` | `column-count 2`, `gap 24px`, text at x=391/732 (stride 341) | measured on a plan-shaped fixture and one plan from the planner, not on `harness-local/slice/out/` |
| No page grows past its box | Chromium over a planned fixture edition, both stances | 0 pages over | the plan was measured for one column, so pages now end early |
| The measure rule has one home | `pytest backend/tests/test_composition_stance.py` + sizes gate | 62 passed; 0 size problems; typography 394 -> 339 | the move is a move; no assertion edited to fit it |

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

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
- **Phase B is not started and is not mine.** It needs: capacity *per column* (`content_h * columns`), a
  continuation cue across a column break, and a re-cut - the pages above draw about twice the text a
  one-column plan expected, so the bottom half is now the underfill (`page.unbalanced` survives Phase A).
- `backend/app/composition/` is a `gated` doc trigger; the new refusal reuses `below_floor` with
  `kind: "columns"`, so no reason code was registered and no ADR is owed for Phase A.

## Terminal Status
- **Current state:** Phase A implemented and green (`columns` rule, plan fields, surface drawing); Phase B outstanding.
- **Next action:** the Phase B agent places blocks into the stated columns; the interface is the plan's `body_grid`.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
