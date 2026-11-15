---
id: TASK-DK0041
title: "A picture prints at its own size"
owner: "Dhruv Khatod"
branch: ""
base: "178fa06b32fbd97a4b73dc362a5fe6ef3d686e48"
status: ABANDONED
subproject: "composition"
depends_on: ["TASK-DK0040"]
created: "2026-10-23"
updated: "2026-10-23"
---

## Goal

A body picture prints by its own size class (ADR-0021): a divider as a thin
line, a small picture at its own size, a photograph across the story's measure
where it breaks the text. The composer measures the class and the renderer
follows its runs.

## Non-goals

- No full-bleed pictures into the page margins.
- No image fetching at compose time; the URL and the stored dimensions are the
  evidence.
- No re-pagination of stored editions: they render from their frozen
  placements, and a pre-contract edition keeps the old treatment.

## Definition

- **Beyond the ask:** fix the *charge* as well as the look, by making a part
  print as runs (text run, figure, text run) so a spanning figure is never
  inside one multi-column flow. That is the defect that forced the earlier
  revert.
- **Raw material:** edition No. 1's payloads. The lead carries a 1503×65
  divider at blocks 17, 25 and 40; the long story carries four
  `floating_linebreak_600px` and two `1100x100` mocks; of 11 328 image blocks,
  3 762 are 6:1 or wider and 3 555 are ≤80 px tall.
- **Method and tools:** classify by source dimensions (block attributes, then
  the URL's `WxH`, then a name hint); freeze the thresholds in
  `geometry.contract.figure`; charge text runs with `ceil(lines/columns)` and
  figures by their box; store the plan in `display.runs`; render runs.
- **Independent proof:** `figure_kind` on the real URLs; `_rows_per_block` on a
  1200×800 picture, a 1503×65 divider and a 120×90 icon; the recomposed paper's
  `display.runs`; `make verify-full` (not run in this pass; the requester asked
  for implementation).
- **Rewritten ask:** stop inflating small pictures, and let a big picture break
  the columns like a newspaper does, with the page still exactly measured.

## Plan

1. `page_contract`: `RULE_MIN_ASPECT`, `RULE_WIDTH_FRACTION`, `SMALL_MAX_PX`,
   `SMALL_MAX_ROWS`, `FIGURE_MAX_ROWS`, `image_size`, `figure_kind`.
2. `layout`: `_picture` (the box), run flushing in `_rows_per_block`,
   `_part_runs`, `_cover_plate` (a banner cover prints no plate).
3. Freeze the rules in `EditableGeometry.to_json()['contract']['figure']` and
   bump `COMPOSER_VERSION` to "6".
4. Frontend: `PageRun`, `display.runs`, `runBlocks`, `Blocks` inline rows,
   `Media` `fill`/`natural`, `PlacedSheet` renders runs; `display.plate`.
5. Docs: `docs/page-contract.md` §6 Pictures and §8 constants; ADR-0021.

## Progress

- Done: all five steps above; `ruff`, `pyrefly` and `svelte-check` clean;
  touched backend tests pass (33 in the layout/page-contract files).
- Docs updated: `docs/page-contract.md` (§6 Pictures, §8 constants, §10 proof
  numbers at 16 pages), `docs/composer-design.md` (an amendment banner plus the
  objective, §8, §9 and media-height rules), `docs/layout-and-rendering.md`
  (the renderer follows the composer's runs), `docs/paper-page-design.md` (the
  floated cut is gone; the foot is 10 mm), `docs/plugins.md` (optional `width`
  and `height`), `WORK.md` (the four entries from the page contract to this
  task), and ADR-0021.
- Bug found and fixed after the first render: a figure's height was
  `calc(var(--reader-leading) * rows)`, but that variable is a unitless
  line-height multiplier, so the declaration was invalid and the image drew its
  intrinsic ratio. The lead's part on A5 drew a 588 px figure where 364 px was
  charged: the page ran 97 px (four rows) past its foot. Figures now use
  `rows * rowPx` (page pixels), and `Blocks` takes `rowPx` for the inline ones.
  Re-measured: 0 overflow on all 18 cells, every measured figure a whole number
  of 26 px rows, plates drawn from their aspect ratio. Two Playwright tests now
  cover the contract fixture: a measured picture draws whole rows, and no block
  leaves its cell.
- Not done: `make verify-full`, regenerating the mockups (deleted instead), and a
  live recompose in the requester's app (not needed: the composer's rows were
  right; the renderer was wrong).

## Artifacts

- `backend/app/composition/page_contract.py`, `backend/app/composition/layout.py`
- `backend/app/services/compose.py` (composer 6)
- `frontend/src/lib/layout/{types,adapt,page}.ts`,
  `frontend/src/lib/renderers/{Blocks,Media}.svelte`,
  `frontend/src/lib/reader/PlacedSheet.svelte`
- `backend/tests/test_layout_split.py`
- `docs/adr/0021-a-picture-prints-at-its-own-size.md`, `docs/page-contract.md`

## Claims

- A divider prints as one row; an icon is never upscaled; a photograph spans the
  measure and breaks the text.
- The renderer draws the box the composer charged (`display.runs`).
- A cover that is a banner prints no plate.

## Blockers

None.

## Terminal Status

IN_PROGRESS: implementation complete, verification deliberately deferred at the
requester's instruction.

## Budget

- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy

- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
