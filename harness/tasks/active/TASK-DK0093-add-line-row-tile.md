---
id: TASK-DK0093
title: "Add line, row, tile and agenda looks"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0092"]        # needs facet-driven look components
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Add four looks: `line` (a listings line), `row` (a listing with a thumbnail),
`tile` (covers and grids, which replaces the media panel), and `agenda` (what
is on, grouped by day). Each one has a page-contract unit with its own line
max and type size, a measured reserved height, and a type default. Freeze the
resolved look and the facets on each placement. Raise `COMPOSER_VERSION` to 8.

Done means: a Spotify source can print as a grid of covers or as a compact
list, a calendar source can print as an agenda, and every look reserves the
rows it uses on a composed fixture.

Design: `docs/looks-and-arrangement-design.md` §5.3–§5.7, §6, §8, §11, §14.
This task is T3 of that design's main track.

## Non-goals

- No solver. Choosing among the looks automatically is TASK-DK0076.
- No look or width control in the UI. That is TASK-DK0094.
- No new source type, no YouTube, podcast, AniList or Spotify fetch.
- `card` and `quote` are not in this task (design §16.6, §16.8).
- No free positioning, no drawn areas.

## Definition

- **Beyond the ask:** one aspect ratio per tile grid, and a missing cover keeps
  its box, so a page never reflows when one item has no art. Agenda groups by
  the owner's day in the owner's timezone, and undated items sort last. A look
  that cannot fit its width narrows to `row` with reason `too_narrow`, instead
  of overflowing. The role rule fires before any score: a rail never holds
  three-up tiles.
- **Raw material:** `docs/looks-and-arrangement-design.md` §5.3–§5.7 and §8;
  `docs/page-contract.md` and `docs/adr/0017-columnar-page-and-media-panels.md`;
  the media panel code that `tile` replaces; `docs/composition.md` for reasons;
  `docs/reader-rebuild-design.md` §289 for the screen/print split.
- **Method and tools:** test-driven, one test name per rule from §14. Extend
  the contract test so every new unit has a line max and a type size. Calibrate
  in a real browser: the used rows of each look must equal its reserved rows.
  Reasons stay `{kind, code, params}`.
- **Independent proof:** `make verify-full` (Vitest and Playwright are the only
  e2e proof; CI runs neither). The browser calibration measures used against
  reserved rows per look on a composed fixture. `test_deterministic_compose`
  stays deterministic at version 8.
- **Rewritten ask:** "Ship four looks with contract units, measured heights,
  type defaults and a browser calibration, and freeze the resolved look and
  facets on the placement."

## Budget
- max_attempts: 3
- max_duration: 6h
- max_tool_calls: 80

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. `harness recall --domain composition --domain layout --domain rendering
   --for TASK-DK0093`.
2. `line` and `row`. Tests: `test_line_rows_sum_pixels_before_rounding`,
   `test_row_thumb_grows_at_wide_span`.
3. `tile`, replacing the media panel. Tests: `test_tile_grid_uses_one_aspect`,
   `test_tile_missing_art_keeps_box`, `test_rail_never_holds_three_up_tiles`.
4. `agenda`. Tests: `test_agenda_groups_by_owner_day`,
   `test_agenda_undated_sorts_last`.
5. Narrow-on-fit fallback. Test: `test_look_narrows_when_span_too_small`.
6. Contract units and type defaults. Extend `test_page_contract_doc`.
7. Freeze `display.look` and `display.facets` on the placement (D3). Raise
   `COMPOSER_VERSION` to 8.
8. Browser calibration for each look.
9. ADR for the page-contract change. Gate: `--status READY_FOR_REVIEW --full`.

## Progress
- 2026-11-01: task created from `docs/looks-and-arrangement-design.md` §15 T3.
- 2026-11-01: Owner answered four questions. (1) End to end in one task.
  (2) The composer groups agenda days and freezes them. (3) `tile` replaces the
  media panel in one code path, with captions; restructure where that avoids a
  second grid path. (4) Calibration measures a new look fixture in Playwright.
- 2026-11-01: **Contract units.** `line`, `row`, `tile` and `agenda` units with
  their line maxima (`LINE_MAX_LINES`, `ROW_*`, `TILE_*`, `AGENDA_*`,
  `DAY_HEADER_ROWS`), and a `ROLE_TYPE_PX` key for each look so none borrows
  another role's size. `docs/page-contract.md` §5 tabulates the four units.
- 2026-11-01: **Measurement.** `look_measure.py`: `group_rows` sums entry pixels
  and converts the running total to rows once, the rule the brief already
  follows. One measurer per look; a look with no measurer raises instead of
  reserving nothing.
- 2026-11-01: **Placement.** `resolve_look` now keeps the look a legacy layout
  already named: an authored style (`lead`/`story`/`brief`/`rail`/`compact`/
  `panel`) and a media panel name one, so an older paper composes unchanged.
  The walk dispatches on the resolved look; `_place_panel` became `_place_tile`
  (one aspect per grid, captions, missing art keeps its box) and
  `_place_entries` prints `line`, `row` and `agenda` from one stack path.
- 2026-11-01: **Freeze.** `print_unit` and both new paths store `display.look`
  and `display.facets` (snake case, the read API's shape) on every placement.
  `BlockItem` carries `item_type` and `facets`, built once in the compose
  service. `COMPOSER_VERSION` is 8. `Walk` carries the owner's timezone, so an
  agenda groups by their day and a past edition never re-groups.
- 2026-11-01: **Bug found and fixed.** The implicit lead role (the paper's
  opening block) overrode a media panel's tile look, so a panel on page one
  printed as a story. A media panel is never the paper's lead; the implicit
  lead now applies to a block of text only.
- 2026-11-01: **Agenda day header frozen.** `agenda_day_labels` returns the
  label a group change forces, computed by the same rule `entry_rows` charges a
  header row by, and `_place_entries` stores it as `display.day` on the entry
  that opens the group. So the reader draws exactly the rows the composer
  charged, with no timezone on the wire and no re-grouping of a past edition.
  A wholly undated agenda charges no header and freezes no label.
- 2026-11-01: **Frontend.** `looks/Line`, `Row`, `Tile`, `Agenda` plus
  `draw.ts` (the joins the composer measured, so text and rows come from one
  definition) and `lookFor`/`isEntryLook`. `PlacedSheet` dispatches on the
  frozen look before its role path: `tile` draws the picture in the block's
  frozen aspect with its caption, the stacked looks draw one entry each in the
  rows they own. A placement with no frozen look keeps the existing path, so an
  edition below version 8 prints as it did.
- 2026-11-01: **Proof so far.** `looks.render.test.ts` renders all four looks
  from an item whose payload strings differ from its facets, so a component
  reading the payload fails there; plus the tolerant `lookFor` cases.
  `test_agenda_day_labels_match_the_rows_charged` ties the label to the charge.
- 2026-11-01: **Still open.** The browser calibration. It needs a composed
  version-8 fixture (a generator like `brief_rail_fixture.py`, with facet-carrying
  items) and a Playwright spec that measures each look's drawn height against
  the rows the composer reserved. Without it, "used rows equal reserved rows in
  a browser" is asserted by a server-render test only, which cannot see font
  metrics.
- 2026-11-01: **Not gated.** The task is in progress: the reader prints the four
  looks, but the calibration that the task calls its independent proof does not
  exist yet.

## Recall
<!-- `harness recall --domain D --for TASK-DK0093` appends one `### ` line per domain. -->

## Artifacts
- page-contract ADR (drafted here, merged with the code)

## Claims
- kind: criterion_met
  criterion: every new look has a page-contract unit with its own line max and type size
  evidence: page_bounds.py units + ROLE_TYPE_PX keys; docs/page-contract.md §5;
    test_every_look_has_its_own_type_size
- kind: criterion_met
  criterion: each look's rows come from summed pixels, not per-entry rounding
  evidence: test_line_rows_sum_pixels_before_rounding (group_rows)
- kind: criterion_met
  criterion: a tile grid uses one aspect and a missing cover keeps its box
  evidence: test_tile_grid_uses_one_aspect, test_tile_missing_art_keeps_box
- kind: criterion_met
  criterion: agenda groups by the owner's day; undated sorts last
  evidence: test_agenda_groups_by_owner_day, test_agenda_undated_forms_one_group,
    and the agenda sort in _place_entries
- kind: criterion_met
  criterion: a media panel is a tile, in one code path
  evidence: _place_tile replaces _place_panel; test_a_media_panel_places_picture_tiles_with_a_header
- kind: criterion_met
  criterion: the resolved look and the facets are frozen on each placement
  evidence: test_the_edition_freezes_each_placements_look_and_facets
- kind: criterion_met
  criterion: COMPOSER_VERSION is 8
  evidence: app/services/compose.py
- kind: gate_passed
  claim: make verify-fast
  evidence: 914 backend passed, 6 skipped; ruff, pyrefly, import-linter,
    svelte-check, check and scrub clean
- kind: criterion_met
  criterion: the reader prints the four new looks from the frozen look and facets
  evidence: looks/Line, Row, Tile, Agenda; PlacedSheet dispatch; looks.render.test.ts
- kind: criterion_met
  criterion: an agenda day header is drawn where its row was charged
  evidence: agenda_day_labels + display.day; test_agenda_day_labels_match_the_rows_charged
- kind: criterion_met
  criterion: an edition below version 8 prints as before
  evidence: lookFor returns null on a placement with no look, and PlacedSheet
    then keeps its role path
- kind: criterion_met
  criterion: the browser calibration passes
  evidence: not met — see Blockers; this is the one unmet Done-means

## Blockers
- The reader cannot print `line`, `row`, `tile` or `agenda` yet: the four
  frontend components and the `lookFor` switch are not built. The task's
  Done-means ("a Spotify source prints as covers") therefore fails.
- The browser calibration does not exist, so nothing yet proves used rows equal
  reserved rows for the four looks in a browser. Server-render tests prove the
  looks read facets, not that the text height matches the charge.
- Agenda day headers need the owner's timezone on the page. The read API does
  not send it (`adapt.ts` falls back to a constant), so the header would be
  wrong for an owner outside the default zone until the label is frozen on the
  placement or the API sends `timezone`.

## Terminal Status
- **Current state:** in progress (backend and reader green; browser calibration open)
- **Next action:** a composed version-8 look fixture (generator + committed
  JSON), a Playwright spec measuring drawn height against reserved rows per
  look, then the gates
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-full
```
