---
id: TASK-DK0317
title: "A two-column page is filled to one column, not two"
owner: "Dhruv Khatod"
branch: ""
base: "1c77fe8325d97b1fb42b37b45287b5d4505044a8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A two-column page is filled to **two columns**. When suitable continuation material exists, the second column carries it,
and the page's own break says why it ended.

## Non-goals

- The banker's job (choosing *which* material to pull). This is capacity: how much a column can hold, measured in the same
  unit the planner places in.
- Making a genuinely short final page longer. A page whose material is exhausted may leave a column empty, and must say so.

## Definition

**Reading.** The reviewer, on the rendered surface, page 4:

> "the left column fills almost to the foot, but the right column contains only three lines, then the page continues on page 5
> … The browser has simply reached the end of the text assigned to page 4, even though most of its second column is empty."

And the correction that matters to our own test:

> "column-fill: auto controls where the assigned text flows. It does **not** decide how much text belongs on the page. …
> A test that checks only 'left column reaches the bottom' and 'right column starts at the top' will pass this exact
> broken-looking page."

So the fill test was too weak, and the defect is upstream: **how much a two-column page holds**.

The suspect, from the code: `furniture.capacity_for` returns
`height × columns × (column_w / text_w)` = `803.9 × 2 × 0.4818` = **774.6** on A4. That is a correct capacity **in the
estimator's unit**, where a block's height is its height at the *full* measure (`text_w`). But a **measured** height comes from
the DOM drawn in a 316px column, where the same paragraph is roughly twice as tall. Placing measured heights against a capacity
expressed in full-width units makes the planner believe the page holds half what it does — the second column then gets only the
overflow.

**Assumptions.** (1) One unit, two authors is the defect: heights are measured at a drawn column and capacity is stated at the
full measure. (2) The fix is a conversion at the boundary that knows both (or a measurement requested at the estimator's width),
not a second capacity function. (3) The plan and the drawing must be compared as **line fragments**, not as page height.

**Ambition.** Goal beyond the goal: a page's break is a decision about material, and a page that is 1123px tall can no longer
waste half its reading area without a record saying why.

**Rewritten ask.** Establish the mechanism with numbers, then fix it: for `long-read` A4 page 4, capture the two-column grid,
the text assigned, the break reason and page 5's first text; compare the plan's assigned heights against the drawn fragments;
convert measured heights into the planner's unit (or measure at the planner's width); and reflow from that break so the second
column carries suitable continuation material, in order, with nothing lost or overflowing.

**Falsifiers.**

1. **The reviewer's page 4**: with suitable continuation on page 5, the second column carries **substantially more than three
   lines** — report the line counts on both columns before and after.
2. **Line fragments, not page height**: the plan's assigned blocks and the drawn `data-block` rows agree per column, and no
   text is lost or reordered.
3. **A genuinely short final page** still ends with an empty column, and the plan says why (`short-for-material` or the
   existing code).
4. No page overflows its box after reflow, and `check_contract`/`reconciled` stay empty.
5. The page count per snapshot and shape, measured pass, before and after.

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

1. Capture page 4's grid, assigned text, break reason and page 5's first text; measure the drawn fragments.
2. Prove or refute the unit mismatch with numbers (estimated vs drawn height for the same block).
3. Fix at the boundary; reflow; assert the five falsifiers.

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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
