---
id: TASK-DK0040
title: "A teaser points at the story inside"
owner: "Dhruv Khatod"
branch: ""
base: "178fa06b32fbd97a4b73dc362a5fe6ef3d686e48"
status: READY_FOR_REVIEW
subproject: "composition"
depends_on: ["TASK-DK0038", "TASK-DK0039"]
created: "2026-10-23"
updated: "2026-10-21"
---

## Goal

A rail brief on the front page is a sneak peek, not a substitute for the
story: the same item prints in full later in the paper, under its own section,
and the brief names that page ("Full story on page B1"). Two stories in one
block never interleave. A teaser and its story count as one item (ADR-0020).

## Non-goals

- No re-pagination of stored editions: they render from their frozen placements.
- No new section in the authored layout; the existing `latest` section prints
  the teasers in full.
- No change to the brief's bound (2 headline lines, 6 body lines, one part).
- No reader UI change beyond the pointer line.

## Definition

- **Beyond the ask:** make the teaser's identity explicit — same item version,
  two placements, numbered and counted separately — instead of copying the
  story into a new item; and prove that the pages are ordered per story, not
  interleaved.
- **Raw material:** edition No. 1 (`64af644c`) items: the lead plus two rail
  briefs; the real paper's rail block is authored `style: brief`, and the second
  section (`latest`) selected nothing because the front section claimed every
  item. `backend/app/services/compose.py` (claim loop, `pending`, `seen_ids`),
  `backend/app/composition/layout.py` (`_number_parts`, the drain),
  `docs/page-contract.md` §3, the `edition_items_part_once_idx` index.
- **Method and tools:** stop claiming a brief's item; key placements by
  `(item, block)`; make the part-once index include the block; drain a story's
  tail before the next item that cannot share its band; write the pointer after
  the solve; prove on a 15-page recomposition and in Chromium (0 overflow, the
  "Full story on page B1/B3" lines).
- **Independent proof:** `make verify-full`; the recomposed paper prints B1–B2
  and B3–B9 with no interleaving; `test_two_stories_in_one_block_finish_one_before_the_next_starts`
  and `test_a_brief_points_at_the_page_where_its_story_prints`; the browser
  audit of 17 cells on 15 sheets.
- **Rewritten ask:** let a rail teaser point at the page where its full story
  prints, so the paper contains all three stories and still reads in order.

## Plan

1. Compose: a `brief`/`rail` block does not claim, dedupe or mark seen its
   items; `pending` keyed by `(item_version_id, block_key)`; distinct item
   count in the editions list.
2. Layout: `_number_parts` keys units by `(item, block)`; a brief gets
   `continues_on_page` from the first full placement of its item.
3. Layout: a story's tail drains before the next item of the same block that
   cannot share the band (`_drain_parts`).
4. Schema: replace `edition_items_part_once_idx` with the block in the key
   (migration 0011, ADR-0020).
5. Renderer: "Full story on page X" for a brief; distinct story count on the
   nameplate.
6. Docs: page contract §3, §10, §6 pictures; ADR-0020; render mockups.

## Progress

- Done: migration 0011 and its test; compose claim change; `_number_parts`
  units and pointer; `_drain_parts` extraction and the per-block drain;
  renderer wording and story count; docs, ADR-0020, mockups A1/A2/B1.
- Proof: edition No. 1 recomposed (front + latest) is 15 pages / 17
  placements; A1 teasers point at B1 and B3; B1–B2 finish one story, B3–B9 the
  next; Chromium reports 0 overflow on all 17 cells.
- Not done: a live compose against the requester's database (not requested).

## Artifacts

- `backend/migrations/versions/20261023_0900_0011_teaser_pointer.py`
- `backend/app/services/compose.py`, `backend/app/composition/layout.py`
- `backend/app/repositories/editions.py` (distinct item count)
- `frontend/src/lib/layout/page.ts`, `frontend/src/lib/reader/PlacedSheet.svelte`
- `backend/tests/test_layout_split.py`, `backend/tests/test_schema_invariants.py`,
  `backend/tests/test_generate_now_db.py`
- `docs/adr/0020-a-front-page-teaser-points-inside.md`, `docs/page-contract.md`
- (the A1/A2/B1 render mockups were deleted on 2026-10-23; the paper is
  described in `docs/page-contract.md` §10)

## Claims

- A brief on the paper's first page names the page its full story prints on.
- Two stories in one block print one after the other, never interleaved.
- A teaser and its story are one item: one item count, one read state.
- `make verify-full` is green.

## Blockers

None.

## Terminal Status

READY_FOR_REVIEW. `make verify-full` green (70 Playwright tests, backend suite,
ruff, pyrefly, import-linter, OpenAPI drift). No PR: the requester did not ask
for one.

## Budget

- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy

- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list
