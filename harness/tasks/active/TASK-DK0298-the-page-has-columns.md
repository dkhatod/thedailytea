---
id: TASK-DK0298
title: "The page has columns; the plan never fills them"
owner: "Dhruv Khatod"
branch: ""
base: "11d6db0b696f0887c6b9f5c0c9d3f9132799c319"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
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
- <date>: <what happened, what was decided>

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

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
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
