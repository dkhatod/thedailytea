---
id: TASK-DK0018
title: "Composer slice 3: the layout solve places the page"
owner: "Dhruv Khatod"
branch: "feat/composer-layout"
base: "34aabe7"        # stacked on TASK-DK0017
status: DONE
subproject: "composition"
depends_on: ["TASK-DK0015", "TASK-DK0016", "TASK-DK0017"]
created: "2026-10-18"
updated: "2026-10-31"
---

## Goal

A composed edition carries a placement for every item it prints: page, row,
column, span, block, role and measured line count are written by the server, and
the edition records the geometry, the type spec and the page count it was
composed with. The solve is a pure function: same inputs, same rows, on any
host.

## Non-goals

- Splitting a story and its jump (`part`, `parts`, `continues_on_page`).
  Slice 4. A block that does not fit is reported, not cut mid-story.
- Overflow shrink-by-priority, holdovers, promotion. Slice 5.
- Filler, pull-quotes, archive filler, the bottom strip. Slice 6.
- The quality gate. Slice 7.
- The renderer switch. The frontend still computes its own page from the
  schema-2 layout, because schema-1/2 layouts have no blocks and no pages.
  Changing what the reader sees is its own task, with its own screenshots.
- Block authoring in the settings UI. Slice 3 reads blocks when a layout
  declares them; it does not teach anyone to write them.

## Definition
- **Beyond the ask:** make the solve reject a bad page instead of drawing one.
  Hard constraints are checked after placement (no cell outside the grid, no
  item placed twice, reading order equals page order), so a bug in the
  arrangement search fails a test instead of shipping a page that cannot be
  drawn. Also pin the number that makes the whole design work: one grid row is
  one line of type, so `row_span` and `lines` are the same measurement and the
  database, the solver and the renderer cannot disagree about height.
- **Raw material:** `docs/composer-design.md` §4, §5, §13, §17, §19; the real
  schema-1 layouts in `backend/app/core/papers.py` and
  `backend/tests/compose_fixtures.py`; the DDL of `edition_items` in
  `docs/schema.md` (written last slice); the measured line counts from
  `app.composition.typography`; `docs/adr/0013-composer-engine.md`.
- **Method and tools:** TDD. Write `backend/tests/test_composition_layout.py`
  first against the interface, watch it fail, then implement
  `backend/app/composition/layout.py`. Integer arithmetic only. Enumerate a
  fixed candidate set and score it; ties break by candidate index.
- **Independent proof:** the fast suite proves the grid rules directly (spans
  never exceed 12 columns, no cell leaves the page, two blocks share a band at
  8+4, a third wraps, items stack inside a block, the same input solves to the
  same rows); a slow test composes a real edition in Postgres and reads the
  stored placement back, so the rows survive the database and its `CHECK`s.
- **Rewritten ask:** turn "which items are in this edition" into "which cell on
  which page does each item occupy", store it, and make the arithmetic
  deterministic enough that two machines compose the same paper.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 70

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Tests first: `backend/tests/test_composition_layout.py` (grid, bands, pages,
   determinism, scoring, overflow report).
2. `backend/app/composition/layout.py`: `PageGeometry`, `Margins`, `Block`,
   `Section`, `Placement`, `LayoutPlan`, `item_text`, `solve`.
3. Layout reading: schema 1/2 sections are one block each (migrate on read,
   §13); schema 3 sections read their authored blocks.
4. Wire `ComposeService`: measure, solve, write placement columns,
   `geometry`/`type_spec`/`page_count`, and a `placed_by_block` reason.
5. A slow compose test that reads the placement rows back.
6. `make verify-fast`, then `make verify-full`.

## Progress
- 2026-10-18: task opened; branch `feat/composer-layout` off `34aabe7`.
- 2026-10-18: tests first. `backend/tests/test_composition_layout.py` (24
  cases) failed with `ModuleNotFoundError`, then the module was written against
  it.
- 2026-10-18: two defects the tests caught, both before the database saw them.
  A block was placed as one atomic rectangle, so a section holding a day's items
  (one block, as every saved layout migrates) was dropped whole once it passed a
  page; items now flow and the block continues on the next page. The masthead
  reserved rows only while nothing had been placed, so page A1 grew back to full
  height after its first item; capacity now keys on the page, not on progress.
- 2026-10-18: the database caught a third. A quiet day solved to zero pages, and
  `editions_page_count_positive` rejected the write. A paper prints at least one
  page, so compose writes `max(1, page_count)`.
- 2026-10-18: decisions the design left to the builder are now written in
  `docs/composer-design.md` §5.1 (one grid row is one line, page sizes, 6-row
  masthead, 4-row bottom strip, the five candidates and their order, the
  weights) and the migrated-page rule is in §13.
- 2026-10-18: the owner raised PyO3 as a way to make the hot path faster. Not
  taken, and the reason is recorded here so nobody reopens it blind: the solve
  runs once per paper per day over a few hundred short strings, and its whole
  test suite runs in 0.05s, so a native extension would buy time this code does
  not spend. It would cost a Rust toolchain (or per-platform wheels) and a build
  step on every self-hosted install, and put compiled code in the way of a
  result that must stay byte-identical to the Python reference. Revisit only if
  measurement moves into a request path, or if ingest grows a heavy Python text
  extractor. Then profile first: a per-string PyO3 call is usually slower than
  the loop it replaces, and only a batched boundary wins.

## Recall
- composition: 2026-10-18 — TASK-DK0016@2026-10-18 (the measurer this slice
  feeds), TASK-DK0015@2026-10-18T05:10:23+00:00 (used: the gap is that placement
  happens in the browser, which is exactly what this slice moves).
- schema: 2026-10-18 — TASK-DK0017@2026-10-18T05:22:03+00:00 (used: the missing
  `col` is the column that makes a shared band expressible).

## Artifacts
- `backend/app/composition/layout.py` (new: geometry, blocks, candidates,
  `place`, `solve`, `item_text`, layout reading)
- `backend/tests/test_composition_layout.py` (new: 24 fast tests)
- `backend/tests/test_compose_service.py` (2 new slow tests reading the stored
  placement back)
- `backend/app/services/compose.py` (block assignment, solve, placement rows)
- `backend/app/repositories/editions.py` (`payload` on the candidate,
  `set_layout`)
- `backend/app/composition/typography.py` (`TypeSpec.to_json`)
- `docs/composer-design.md` §5.1, §13
- `docs/data-model.md` §5 (one row is one line)

## Claims
- kind: command_ran
  command: uv run pytest backend/tests/test_composition_layout.py -q
  result: pass (24 passed)
- kind: command_ran
  command: uv run pytest backend/tests/test_compose_service.py -q -m slow
  result: pass (15 passed, 2 of them new placement tests)
- kind: command_ran
  command: uv run pytest -q -m slow
  result: pass (171 passed)
- kind: command_ran
  command: make verify-fast
  result: pass (439 passed, 6 skipped; svelte-check 0 errors)
- kind: command_ran
  command: make verify-full
  result: pass (pytest, Vitest, Playwright 38 passed, OpenAPI drift clean)
- kind: criterion_met
  criterion: A composed edition carries a placement for every item it prints.
  evidence: `test_compose_stores_where_each_item_sits` reads page/row/col/spans/
    block/role/part/lines back from Postgres; the `edition_items_page_format`
    and `edition_items_grid_bounds` CHECKs accept the rows.
- kind: criterion_met
  criterion: The solve is a pure function.
  evidence: `test_the_same_input_solves_to_the_same_page`; no clock, no I/O.
- kind: criterion_met
  criterion: The edition records the geometry, type spec and page count.
  evidence: `editions.geometry` = a4/12/12 with margins, `type_spec.leading_px`
    > 0, `page_count` = 2 for a two-section paper, and `layout_schema` derived
    from the frozen JSON (1, matching the fixture layout).

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW — awaiting gate.
- **Next action:** slice 3b, the renderer that draws stored placements instead
  of computing a page in the browser (its own task: it changes what the reader
  sees, so it needs screenshots and a visual review). Then slice 4, pagination
  and jumps.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
uv run pytest backend/tests/test_composition_layout.py -q
uv run pytest backend/tests/test_compose_service.py -q -m slow
make verify-fast
make verify-full
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
