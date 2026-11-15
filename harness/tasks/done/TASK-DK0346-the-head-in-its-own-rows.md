---
id: TASK-DK0346
title: "The head in its own rows, the deck inside it, and a picture's rows from its declared box"
owner: "Dhruv Khatod"
branch: ""
base: "6657fbcd"
status: ABANDONED
subproject: "layout"
depends_on: []        # ["TASK-DK0345"] the composer's head box
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A placement draws its head in the rows the composer charged for it, its deck inside the same box,
and its pictures in the rows their declared boxes cost — so no ink leaves its area and no row is
claimed by a guess.

## Definition

**Reading.** The rebuilt `mixed-day` plan states `regions[0].head = {step: display, px: 104.0,
lines: 2, h_px: 223.0, measure_px: 657.6}` and `pages[0].head_px = 104.0`. The sheet draws the head
inside the placement's row grid, where a 104px headline cannot sit in a 22.5px row: the audit reads
p1 `reader.overflow`, `reader.region-overflow` and `reader.text-overlap`, with 33.5px over.

**A measured dead end, so it is not tried again.** Adding `headRows = ceil(head.h_px / line_px)`
and growing the placement's grid span by them *worsens* p1: the sheet's row grid is fixed at
`content_h / row_px`, so extra rows overflow the page (measured: p1 overflow 33.5 + region-overflow
+ text-overlap, before and after, no improvement). The head's rows must come **out of the page's
existing rows** — the composer already charged them, and the placement's `row` starts after the
head - so this is a drawing change, not a span change.

**Three changes, in this order.**

1. **The head in its own rows, body below, inside the same span.** No span growth. Falsifier: p1's
   `region-overflow` and `text-overlap` gone, `reader.overflow` unchanged, and the audit's four head
   numbers (planned measure · drawn measure · lines · height) agree.
2. **The deck, one line in `fromPlan`:** `summary: region.blocks.deck ?? undefined`. Its height is
   already inside `head.h_px`, so no row arithmetic moves. Falsifier: a deck from the source draws
   once under its headline and inside the head box; a source with no deck acquires none.
3. **`linesOf` reads the declared `picture_boxes` height** for that block, falling back to
   `column_w x 0.66 / line_px` only when the plan declares none. Falsifier: portrait, landscape and
   a promoted plate - `picture rows x row_px >= declared height`, and the drawn box equals the
   declared box within 2px.

**Acceptance is the audit's four, not "no `first_row`":** the head's ink fits its reserved head box;
body and picture ink fit their own; distinct elements neither collide nor clip; the placement fits
the sheet — each cited with its number.

**Budget.** `PlacedSheet.svelte` is at 888/888. The head's rows are the extraction: a
`HeadRows.svelte` beside `IndexList` and `Door`, which is also where the 1.2-leading fallback for a
stored edition belongs.

## Blockers

- **`PlacedSheet.svelte` is dirty from `a03db7d6`'s plate work** (`StoryPlate.svelte` untracked as I
  write this), so the file is not mine yet. Parked here rather than half-applied — this session
  already had three half-applied passes tonight and they cost more than they saved.

## Progress
- 2026-11-11: parked with the numbers above; the span-growth experiment measured and reverted.

## Terminal Status
- **Current state:** not started; `PlacedSheet` waits on `a03db7d6`'s commit.
- **Next action:** one undivided turn: head rows, deck, picture rows, in that order.
- **PR:** none. **Merge commit:** none.

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
