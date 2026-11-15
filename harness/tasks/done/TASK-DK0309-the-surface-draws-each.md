---
id: TASK-DK0309
title: "The surface draws each page's own grid"
owner: "Dhruv Khatod"
branch: ""
base: "0e34e1ab17d10a4fb1df5a2354a68bed32184084"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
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
- 2026-11-11: `pages[].grid` was already emitted by `furniture.page_grid`; only the drawing was
  wrong. The surface now applies each page's grid on the page element, refuses a plan with a
  pageless grid by number, and 45 of 45 pages with a body agree across four snapshots.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

**The field existed.** `intent/furniture.page_grid` already authors it and `plan.py` emits it per
page — `pages[].grid = {span, columns, column_w, gutter, measure_w, characters, rule, why}` — so
this task touched no `backend/app/` file. The defect was the drawing: `slice.js` applied the
edition-level `body_grid` to `:root`, so every page inherited `columns: 2`.

**What changed in `slice.js`:**

- `applyPageGrid(section, page.grid, page.number)` writes `--body-columns`, `--body-gutter` and
  `--body-w` **on the page element**, from that page's own grid. The CSS is unchanged: `.body`
  reads the three properties, and custom properties inherit from the page down.
- `plan.body_grid` is no longer read as a drawing instruction (`plan.body_grid` appears nowhere in
  the script); it stays in the plan as the edition's context.
- `pagesWithoutGrid(pages)` runs once in `render`, before a page is drawn: a plan with a page whose
  grid is missing refuses with **the page numbers**, writes them to `dataset.gridError`, and says
  `the plan states no grid for page 2 … rebuild it` — the same discipline as a stale `stance.css`.
  `load()`'s catch no longer buries a refusal that already named itself.

**The plan-vs-drawing table** (fresh plans from `harness-local/freeze/*/material.json`, drawn in
Chromium at 1440px; `cols seen` is the text's own left edges, not the CSS value):

| snapshot | pages | plan grid == drawn | close pages (no body) |
|---|---|---|---|
| long-read | 15 | 14/14 | 1 |
| image-heavy | 16 | 15/15 | 1 |
| directory | 16 | 15/15 | 1 |
| sparse | 1 | 1/1 | 0 |
| **total** | **48** | **45/45 with a body** | 3 |

The two roles the task names, from `long-read`:

| page | role | plan | drawn `column-count` | measure drawn | text columns seen |
|---|---|---|---|---|---|
| 1 | front | 1 × 465px, 62.0ch | `1` | **465px** | 1 |
| 2 | reading | 2 × 316.82px, 24px gutter, 42.2ch | `2` | **657.64px** | 2 (stride 341 = 316.82 + 24) |
| 3 | reading | 1 × 465px | `1` | 465px | 1 |

The front's single column is *read off the page*, not inherited: remove `pages[1].grid` from a
fixture plan and the surface refuses with `page 2` rather than drawing a column the plan did not
state (`stance-dom.mjs`, "a page whose grid is missing is refused by its number").

**Tests:** `stance-dom.mjs` 4 passed (front one column at 465px; reading two columns at 316.82 with
a 24px gutter and a 341px stride; missing grid refused by number; the stance pair), `stance.test.mjs`
10 passed (`applyPageGrid`, `pagesWithoutGrid`), `scripts/slice/tests` 16 passed including the drift
gate that the surface must call `applyPageGrid(section, page.grid, page.number)` and must not read
`plan.body_grid`.


## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The plan already states each page's grid, so no backend change was needed. | `grep -n '"grid"' backend/app/composition/intent/plan.py` -> `grid_for(chosen_box, page.role, page.number)` | emitted per page with `columns`/`column_w`/`gutter`/`measure_w`/`characters`/`why` | a page role added later gets a grid only if `furniture.page_grid` knows it |
| The plan's grid and the drawing agree on every page with a body. | fresh plans from `harness-local/freeze` drawn in Chromium, computed `column-count` vs `pages[].grid.columns` | 45/45 agree; 3 close pages draw no body and are classified, not mismatched | `harness-local/slice/out/` is stale and was not rebuilt |
| A drawn front is one column at 62 characters, computed. | `stance-dom.mjs`, page 1 | `column-count 1`, body 465px, 1 column of text seen | the front's underfill is the paginator's, not the drawer's |
| A drawn reading page is two columns at 316.82px with a 24px gutter. | `stance-dom.mjs`, page 2 | `column-count 2`, gap `24px`, stride 341 | measured on a fixture plan, not on a stored one |
| A page whose grid is missing is refused by its number. | `stance-dom.mjs`, "no grid" case | `gridError = "2"`, message names page 2 | the rebuild command is a message, not an automatic fix |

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
- **Current state:** implemented; the drawing and the plan agree on every page with a body.
- **Next action:** the measured round (`TASK-DK0306`) can now measure a paper that is the paper the
  plan describes.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
