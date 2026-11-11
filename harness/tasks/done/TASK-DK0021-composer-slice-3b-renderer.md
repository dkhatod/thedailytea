---
id: TASK-DK0021
title: "Composer slice 3b: the renderer draws the stored page"
owner: "dkat"
branch: "feat/renderer-placement"
base: "1bf21b9"
status: DONE
subproject: "composition"
depends_on: ["TASK-DK0018"]
created: "2026-10-18"
updated: "2026-10-31"
---

## Goal

The reader sees the page the composer froze: the read API exposes each item's
stored placement, and SvelteKit draws that placement instead of computing a
layout in the browser. An edition with no placement (composed before schema 3)
still renders through the old flow path, unchanged.

Done means: for an edition composed at `COMPOSER_VERSION >= 2`, every block's
page, row, column and span on screen come from `edition_items`, and the browser
does no layout arithmetic of its own.

## Non-goals

- Writing placement changes nothing here. Jumps and continuations (4b),
  shrink-by-priority and holdovers (5), filler and pull-quotes (6), the quality
  gate (7) stay out.
- No block authoring in the UI. Schema-1/2 layouts keep migrating on read.
- No change to the composed rows beyond the masthead fix below.
- `plan.ts` / `estimate.ts` are kept, not deleted: they are the fallback for
  placement-less editions.
- No media sizing work beyond what `row_span` already implies.

## Definition

- **Beyond the ask:** return the placement as optional fields so pre-schema-3
  editions keep reading, and pin the new fields in a fast OpenAPI test so a
  silently dropped field fails before the browser notices.
- **Original beyond-the-ask:** the masthead is drawn inside the first page's grid but is
  not a placement, so the stored `row` would put a block on top of the nameplate.
  A professional fixes the coordinate system, not the render. `row` becomes the
  absolute row on the page (0-based from the paper's top edge, masthead band
  included), so the database says where a block prints and the renderer needs no
  masthead knowledge. Duplicating `MASTHEAD_ROWS` in TypeScript is the same
  drift class as `estimate.ts` guessing 42 chars per line.
- **Raw material:** `backend/app/composition/layout.py:384-500` (the placement
  loop), `backend/app/api/v1/editions.py:186-240` (the read query),
  `backend/app/schemas/editions.py:35-60`, `frontend/src/lib/layout/{plan,types,adapt}.ts`,
  `docs/composer-design.md` §11 (the three renderer obligations, calibrated
  against Chromium on 2026-10-18) and §5.1 (the grid as built), `docs/schema.md`
  §3.4 for the columns, and the stored rows of a real composed edition.
- **Method and tools:** TDD in both languages. Backend: extend
  `test_openapi_edition_fields.py` (field pins) and a slow route test that
  composes an edition and reads its placement back. Frontend: pure planner
  `layout/page.ts` unit tests plus a `svelte/server` render test
  (`EditionPage.render.test.ts` idiom) asserting the emitted grid style and the
  part's body-block range. Typography per design §11: `overflow-wrap: anywhere`,
  one element per body block, `text-wrap: wrap`, `hyphens: none`.
- **Independent proof:** the rendered HTML carries `grid-column`/`grid-row`
  values that trace to the row in `edition_items` (a test can compare them), the
  page is drawn at the frozen px width from `editions.geometry`, and a Playwright
  screenshot of a placed edition shows the composed page. `make verify-full`
  green, including the OpenAPI drift check.
- **Rewritten ask:** make the stored placement visible and authoritative for
  editions that have one, keep the old path for editions that do not, and make
  `row` a page coordinate so no renderer has to know where the masthead ends.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 120

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Backend, test first: assert the first placement's `row` equals
   `MASTHEAD_ROWS` and that a continuation-free paper's last row stays inside
   `rows_per_page`. Then offset rows in `layout.place`.
2. Backend, test first: pin the placement fields in
   `test_openapi_edition_fields.py`, then add them to the schemas and the read
   query (detail only; the list stays lean). Regenerate `openapi.json` and the
   generated client.
3. Frontend, test first: `layout/page.ts` — group placements by page, order by
   row then column, compute the px grid for a page from `geometry` and
   `type_spec`, slice an item's body to `block_start..block_end`, and fall back
   when the edition has no placement.
4. Frontend: `PlacementPage.svelte` draws one page on the 12-column, leading-high
   grid at the frozen width. `EditionPage.svelte` uses it when placement exists.
5. Screenshot review, docs (`layout-and-rendering.md` §2/§3 superseded,
   `composer-design.md` §5.1 note), task file, gates, captures.

## Progress
- 2026-10-18: the read API carries the frozen page. Committed as 9c903e2 on
  `feat/reader-shell`, because the reader slice draws these fields and cannot be
  reviewed without them. The slow route test composes a real edition and reads
  page A1 back at row MASTHEAD_ROWS with col_span 12 and its body block range.
- 2026-10-18: the frontend half of this task (`lib/layout/page.ts` and the
  `types.ts` placement fields) landed in TASK-DK0022's commit 0b53bc9, since the
  reader consumes it. Nothing is left uncommitted.

## Progress
- 2026-10-18: task opened. Branch `feat/renderer-placement` off
  `feat/composer-split` at 1bf21b9. Found the masthead coordinate defect before
  writing any renderer code: `place()` writes rows from the top of the usable
  area and only *shrinks* the masthead page's capacity, so a block on A1 would
  print under the nameplate. Decision: rows become absolute page rows.

## Recall

## Artifacts

## Claims

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** review with TASK-DK0022, which consumes these fields.
- **Original state:** IN_PROGRESS
- **Next action:** step 1, the masthead row test.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
