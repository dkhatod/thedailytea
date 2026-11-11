---
id: TASK-DK0309
title: "The surface draws each page's own grid"
owner: "Dhruv Khatod"
branch: ""
base: "0e34e1ab17d10a4fb1df5a2354a68bed32184084"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "tooling"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The surface draws **each page's own grid**: a one-column front, a two-column reading page, a spanning device — from the plan,
not from one edition-level number.

## Non-goals

- The plan's grid rules. `furniture.page_grid` is the author; this task only reads it.
- A measured round. The renderer must be right first, then the round measures it.
- Any `backend/app/` change.

## Definition

**Reading.** `TASK-DK0298` Phase B landed at `0e34e1a` and the **plan** now says a grid per page role: `front` **1 column**
(465px, 62.0ch), `reading` the stance's count (**2** × 316.82px, 42.2ch), `close` 1, `turn`/`photo_essay` 1. The monotony rules
pass on A4 (longest same-grid runs 2, 2, 1, 2), and the plan carries `stance.gestures {spent, budget}` so a missing spanning
device can be explained.

But the **drawing** still uses one number: `slice.js` applies `body_grid` — the edition-level reading grid — to every page. So a
front page is drawn as two columns while the plan says one, and the plan's own `pages[].grid` (the field this needs) is not
emitted yet or not read.

**Assumptions.** (1) The plan is the authority: whatever `pages[].grid` (or the equivalent per-page field) states is what the
surface must draw — the surface may not derive a grid from a role. (2) The front's 62-character measure must come from the
plan, not from a CSS default. (3) The same staleness discipline as `stance.css` applies: a surface that cannot find a page's
grid refuses rather than guessing.

**Ambition.** Goal beyond the goal: the paper you look at is the plan you can check — the drawn page and the plan's grid agree
on every page, so a visual complaint has a field to point at.

**Rewritten ask.** Emit the per-page grid in the plan if it is missing (coordinate with the plan's author — `furniture.page_grid`
is the rule, so the field should come from it, not be invented in the renderer), then have `slice.js` apply it per page: column
count, column width, gutter, measure. A page with no grid must fail loudly.

**Falsifiers.**

1. A drawn front page has **one** column at the 62-character measure, computed — not a two-column grid inherited from the
   edition.
2. A drawn reading page has **two** columns at 316.82px with a 24px gutter, and the text's own width equals the plan's
   `column_w`.
3. A page whose grid is absent from the plan **fails loudly** with the page number.
4. The plan's `pages[].grid` and the drawing agree for **every** page of every snapshot — a table in the report.
5. No `backend/app/` change: if the field is missing, name the function that must emit it and stop.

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

1. Find whether `pages[].grid` is emitted; if not, name the emitter (do not invent it in the renderer).
2. Apply the per-page grid in `slice.js` and the CSS variables it sets.
3. Assert the four falsifiers; report the plan-vs-drawing grid table.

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
