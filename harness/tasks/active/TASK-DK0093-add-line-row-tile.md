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

## Recall
<!-- `harness recall --domain D --for TASK-DK0093` appends one `### ` line per domain. -->

## Artifacts
- page-contract ADR (drafted here, merged with the code)

## Claims
<!-- Fill at READY_FOR_REVIEW. Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- none yet

## Blockers
- none

## Terminal Status
- **Current state:** not started
- **Next action:** step 1 of the Plan
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-full
```
