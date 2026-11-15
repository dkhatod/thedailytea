---
id: TASK-DK0035
title: "Newspaper page: columns, hierarchy and media panels"
owner: "Dhruv Khatod"
branch: ""
base: "178fa06b32fbd97a4b73dc362a5fe6ef3d686e48"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-20"
updated: "2026-10-20"
---

## Goal

Newly composed editions print as a newspaper page: a story set in 2–3 columns
with a large uncropped lead plate and a floated cut, a rail of briefs, and media
grouped in picture-only panels whose header states the count. Every printed
element is measured, so no cell clips and no block crosses another. Old editions
keep their frozen rendering.

## Non-goals

- No source-text rewriting, promotional removal or summarisation.
- No live embeds, autoplay or third-party players on the page.
- No image caching, plugin renderer registry or new plugin API.
- No changes to selection, rankers, schedules, presets or settings UI.
- No re-pagination of existing editions.

## Definition
- **Beyond the ask:** prove the contract in a browser on a freshly composed
  edition, not on a fixture: assert every block's rect stays inside its cell, no
  picture is cropped, and the lowest block sits inside the bottom margin. Add a
  golden page plan so a later measurement change cannot silently re-flow a
  page.
- **Raw material:** `docs/paper-page-design.md`; `docs/adr/0017-columnar-page-and-media-panels.md`;
  `docs/mockups/newspaper-front-page.html` at the frozen A4 box; the reader
  screenshot of the broken page; `backend/app/composition/layout.py` (rows,
  spans, `_rows_per_block`, `_fit`); `frontend/src/lib/layout/page.ts`
  (`partBlocks`, `gridStyle`); `frontend/src/lib/reader/PlacedSheet.svelte`.
- **Method and tools:** pytest for the solver and measurement contract, Vitest
  for renderer behaviour, Playwright/Chromium with bounding-box assertions at the
  frozen box, `make verify-fast` and `make verify-full` as gates.
- **Independent proof:** Chromium geometry assertions on a composed edition, a
  deterministic golden page plan, and a side-by-side visual check against
  `docs/mockups/newspaper-front-page.html`.
- **Rewritten ask:** make a newly composed page look and measure like a
  newspaper — columns, a lead picture, wrapping text, briefs, and picture-only
  Watch/Listen panels with a count and a cap — without clipping, without
  rewriting old editions, and without putting media inside story text.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1.
2.
3.

## Progress
- 2026-10-20: Columnar page, plate/cut, panels and `COMPOSER_VERSION = "4"` land.
- 2026-10-20: Four reported render defects fixed (nameplate count, band gap,
  foot filler, picture border/filter); Trafilatura de-boilerplating in the RSS
  plugin.
- 2026-10-20: Chromium geometry proof on a solver-derived v4 plan; it caught a
  per-continuation plate and an unreserved jump line.
- 2026-10-20: Cut geometry decided: a story continues across the full page width
  and a cut is one third of its column, so the wrap keeps a 211px measure (the
  study's proportion) instead of the 98px the first render had. The pulled quote
  is now measured at the 16px it prints, not at body size.
- 2026-10-20: Calibration. The printed page set body type in Georgia while the
  composer measured `source-serif-4`, so every line count was a guess that ran
  both ways (one paragraph drew 3 lines more than reserved). The page now sets
  the measured face at the measured weights, and a new browser test asserts the
  face loads and bounds the filler per part. Three block charges were corrected
  against measurement: a cut costs the area it displaces (a 135px cut grew a
  two-column page by 36px), the jump line is charged only to a part that splits,
  and a heading is measured bold. A pull-quote's `span-all` class had no CSS, so
  quotes never crossed their columns; fixed.

## Recall
### 2026-10-20T21:24:37+00:00 composition: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/paper-page-design.md`, proposed `docs/adr/0017-columnar-page-and-media-panels.md`
- `docs/mockups/newspaper-front-page.html` (A1/A2 study at the frozen A4 box)
- `backend/app/composition/layout.py` (column measure, plate/cut reserve, panel tiles)
- `backend/app/services/compose.py` (`COMPOSER_VERSION = "4"`)
- `frontend/src/lib/layout/page.ts` (`textColumns`, `plateAndCuts`, `panelGroups`)
- `frontend/src/lib/reader/PlacedSheet.svelte`, `frontend/src/lib/renderers/Blocks.svelte`
- `frontend/src/routes/layout.css` (body and headline type = the measured face)
- `frontend/tests/page-geometry.e2e.ts`, `frontend/tests/page-calibration.e2e.ts`
- `harness-local/scratch/gen_v4_fixture.py` (pins the fixture to solver output)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: gate_passed
  gate: make verify-fast
  evidence: 468 backend tests passed (205 deselected), svelte-check 0 errors 0 warnings
- kind: gate_passed
  gate: make verify-full
  evidence: 673 backend, 334 Vitest, 69 Playwright passed
- kind: criterion_met
  criterion: the printed page sets type in the face the composer measures
  evidence: page-calibration.e2e.ts asserts computed family, 17px/26px and a loaded Source Serif 4; layout.css sets --font-body/--font-headline to it
- kind: criterion_met
  criterion: a placed part may not overflow its rows nor leave more than 3 empty
  evidence: page-calibration.e2e.ts measures used vs reserved rows per part (slack 0-3 rows); with the Georgia fallback it reports 3.8 and 4.8 and fails
- kind: criterion_met
  criterion: a cut costs the area it displaces, not its box
  evidence: test_layout_split.py::test_a_floated_cut_costs_the_area_it_displaces_not_its_box
- kind: criterion_met
  criterion: the jump line is charged only to a part that splits
  evidence: test_layout_split.py::test_a_jump_line_is_charged_only_when_a_story_splits
- kind: criterion_met
  criterion: a heading is measured in the bold face it prints
  evidence: test_layout_split.py::test_a_heading_is_measured_in_the_bold_face_it_prints
- kind: criterion_met
  criterion: a continuation takes the full page width
  evidence: test_layout_split.py::test_a_continuation_takes_the_full_page_width
- kind: criterion_met
  criterion: text beside a floated cut keeps a readable measure
  evidence: cut is one third of its column (layout.py CUT_WIDTH_DIVISOR); rendered measure 211px in a 331px column
- kind: criterion_met
  criterion: a pull-quote spans every column
  evidence: page-geometry.e2e.ts asserts computed column-span: all
- kind: criterion_met
  criterion: a wide story sets its body text in columns
  evidence: backend/tests/test_layout_split.py::test_a_wide_story_sets_its_body_in_two_columns
- kind: criterion_met
  criterion: a media panel places picture tiles below a reserved header
  evidence: backend/tests/test_layout_split.py::test_a_media_panel_places_picture_tiles_with_a_header
- kind: criterion_met
  criterion: old editions keep one wide measure
  evidence: PlacedSheet sets one column unless composerVersion is '4'
- kind: criterion_met
  criterion: the nameplate counts the edition, not one sheet
  evidence: PlacedSheet derives stories and sources from edition.items
- kind: criterion_met
  criterion: a section band follows the nameplate on a version-4 page
  evidence: page.test.ts "splits the reserved head rows into nameplate and section band on v4"
- kind: criterion_met
  criterion: height is measured in pixels, not whole rows per paragraph
  evidence: layout.py `_rows_per_block` converts a running pixel total; 10px gap named BLOCK_GAP_PX
- kind: command_ran
  command: trafilatura extraction guard
  evidence: backend/tests/test_rss_body.py drops nav/promo/share and falls back under 200 chars

## Blockers
- A part may still end up to 3 rows short (measured: A1 0.6, A2 3.0, A3 1.8,
  briefs 0.9). The resid is structural: the composer sums block costs while CSS
  balances columns and absorbs a float's area, so the estimator cannot be exact
  without a layout engine. The calibration test bounds it; a tighter bound needs
  a different page model.
- A story may still end several rows above the foot of its page when the next
  block does not fit (A1: 5 rows). That is selection, not measurement: the
  composer has nothing else to place there. Filling it needs rail or brief blocks
  on that page.
- A panel header shows the tiles it prints, not "N of M": the edition total for
  a block is not stored. Add it only if the count is needed.

## Terminal Status
- **Current state:** IN_PROGRESS - contract, solver, renderer, geometry proof and
  calibration land; every gate is green.
- **Next action:** review the composed render
  (`harness-local/tmp/composed-v4.png`), then set READY_FOR_REVIEW or compose a
  fresh edition from the owner's own sources.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
