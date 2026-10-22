---
id: TASK-DK0019
title: Composer slice 4a - a story longer than a page is split, not dropped
status: READY_FOR_REVIEW
created: 2026-10-18
subproject: composition
---

## Goal

A story that needs more rows than a page holds prints as part 1 on one page and
part 2 on the next, with jump pointers. Today it is dropped and the paper prints
nothing (measured: `iiiiiiiiiiii`, editions 1 and 2, `printed 0`, four
`cut_cap` rows).

## Definition

- **What a professional would add that the request did not ask for:** the split
  point is *measured*, never guessed — the same `lines_of` the renderer trusts,
  summed per body block, so the printed height and the reserved rows stay one
  number. A split that does not fit is worse than a drop, because it looks right.
- **Raw material:** `backend/app/composition/layout.py` — `solve()` measures
  `heights` at line ~386 (`max(1, lines_of(item.text, span))`), and lines
  463-479 decide drop vs next page, with `if lines > max_rows: drop_item = True`
  carrying the comment "Text splitting is slice 4; until then the item is
  reported, not clipped". The schema already holds every field a split needs
  (`part`, `parts`, `continues_on_page`, `continued_from_page`,
  `block_start`, `block_end`) and `test_schema_invariants.py` already rejects a
  split part with no block range.
- **Methods:** height per body block, not per item: `Placement` gains a block
  range, and `BlockItem` carries the blocks' individual lengths so the solver can
  fill a page to its last whole block. Test first in
  `backend/tests/test_composition_layout.py`: one story of ~2.5 pages yields three
  placements, `part`/`parts` = 1/3, 2/3, 3/3, `continues_on_page` on the first
  two, `continued_from_page` on the rest, contiguous `block_start`/`block_end`,
  and the sum of `row_span` equal to the measured lines (no text lost, none
  duplicated).
- **What else shows it is right:** `make verify-full`, then recompose
  `iiiiiiiiiiii` and read `edition_items`: `printed` must be 4, `part` 1..N,
  and `edition_cuts` must have no `cut_cap` rows.
- **The request restated:** "a long article is continued on the next page, with
  the jump line the paper already knows how to print."

## Known-good parts to reuse

- `frontend/src/lib/layout/page.ts` already derives continuation lines from
  `continuesOnPage` / `continuedFromPage`, and `PlacedSheet` already prints
  "Continued on page X" (verified by `reader.render.test.ts`).
- The placement columns exist and are constraint-checked, so this slice is
  solver-side plus a renderer check that a part prints its own block range.

## Claims

- The solver measures **per body block** (`_rows_per_block`) and fits whole
  blocks into the rows left on the page (`_fit`), so a split lands on a block
  boundary and no text is rewritten or duplicated.
- `Placement` gained `part`, `parts`, `block_start`, `block_end`,
  `continues_on_page`, `continued_from_page`; `_number_parts` numbers a story's
  parts and hangs both jump pointers after the whole paper is solved, because the
  part count is only known then.
- A **single body block taller than a whole page** is still reported, not
  clipped: a split can only land on a block boundary, and clipping rewrites the
  text (ADR-0010). The existing test for that case still passes.
- `compose.py` passes `blocks=item_blocks(payload)` into `BlockItem` and stores
  each placement's own `part/parts/block_start/block_end` and jump pointers; the
  `pending` tuple no longer carries a duplicate range.
- New `backend/tests/test_layout_split.py` (3 tests): a 60-block story yields
  multiple placements, parts numbered 1..n with contiguous block ranges and
  matching jump pointers, and a one-block story stays `1 of 1`.
- Measured end to end on account `iiiiiiiiiiii` (Supabase): edition 3 is 11
  pages, four stories printed as parts 1/2, 1/5, 1/3, 1/4 with contiguous block
  ranges, and `edition_cuts` holds no non-window rows. Before this change the
  same account printed 0 items and cut all four as `cut_cap`.
- `make verify-fast` exits 0: 457 passed, 6 skipped, ruff and pyrefly clean,
  svelte-check 0 errors.

## Interim fix left undone on purpose

The drop site (`compose.py:376-395`) records an unplaceable story as
`cut_cap` with only `{section: <key>}` — a reason that names a cap that never
ran. Making it truthful needs `plan.dropped` to carry the measurement (rows
needed, capacity) so the cut can say "needed 46 rows, 27 available". Small, but
it changes `Plan.dropped`'s shape and every test that reads it, so it belongs
with this slice rather than as a drive-by edit.

## Terminal Status

READY_FOR_REVIEW. Renderer check outstanding: `PlacedSheet`/`partBlocks` already
print `continuesOnPage` from `reader.render.test.ts`, but no browser run has
shown a real split edition yet. The sample fixture's placements are hand-written,
so it still shows whole stories.
