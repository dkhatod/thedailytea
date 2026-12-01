# 0048 — The paper prints an index line, and it yields to the news

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed
- **Date:** 2026-11-03
- **Task:** TASK-DK0123
- **Touches:** `backend/app/composition/` (`page_bounds.py`, `plan.py`),
  `frontend/src/lib/layout/page.ts`, `frontend/src/lib/reader/PlacedSheet.svelte`,
  `docs/page-contract.md` §7, `docs/composition.md`, `docs/layout-and-rendering.md`
- **Extends:** ADR-0047 (the page allowance and the quiet note)
- **Design:** `docs/paper-flow-design.md`

## Context

A reader navigates a paper by letter. *"On B1 I should see my art section."* The
settings pane could state a letter (`fill[*].starts_on`), but the paper itself
could not, so the contract lived only in the planner's memory.

A letter is arithmetic over what printed above it, so it drifts. A quiet day for
one section moves every section below it. The reader cannot see why.

Two ways to print a map: a band the user adds and places like any other block, or
a line the paper always prints.

A block loses on three counts. The user must remember to add it. It competes in
the priority order, so a full section can push it off the page — the map
disappears on the busy day it is needed. And a paper with one section pays a row
for an index of one entry.

## Decision

**The paper prints one index line on its first page.** Paper with two or more
sections prints it. A one-section paper does not.

```
Inside · Front Page A1 · Latest B3 · Art C1
```

- **The composer charges the row, before the page is solved.** The number of
  sections is known up front. A row taken after the solve would shift every page
  below it, so the map would be wrong on the day it printed.
- **The letters come from the solved placements, never from the section's
  order.** The renderer reads the first placement row of each section. The line
  therefore cannot name a page the section is not on.
- **A section that printed nothing is not named.** A map to nowhere is worse than
  a shorter map (ADR-0047).
- **Furniture yields to the news.** If the front page cannot start its lead in
  the rows the index leaves, the composer solves again without the index and
  keeps the wider paper. The reader loses the map that day; the alternative is
  losing the lead. `cut_moved_for_space` with `reason: "front_page"` is the
  signal.
- **The row is furniture, not a setting.** It comes out of the first page's
  budget: nameplate 6, index 1, band 2, within the 9 rows the page contract
  allows above the first block.

## Consequences

- A paper with two or more sections can print one fewer row of front-page news.
  The yield rule stops that from cutting the lead, so the cost is a shorter
  front-page story or a story that moves, not a lost one.
- The index can be absent on a given day. That is visible in the settings
  preview (`starts_on` is still reported), so the planner is not surprised.
- A quiet section is missing from the line. The reader sees a gap in the letters
  and the settings pane says why.
- No setting exists. A newspaper without an index is an omission, not a choice.

## Alternatives

- **A block the user adds.** Rejected: the map must survive a full paper, and a
  map you must remember to add is a map most papers will not have.
- **A line inside the nameplate block.** Rejected: the nameplate is a drawing
  that fills its 6 rows. A line added there would overflow into the band, and the
  overflow would be invisible until a page printed.
- **A line in the bottom margin.** Rejected: it costs nothing, but a reader scans
  the top of page 1. The foot already carries the folio.
- **Charge the row and accept the cut.** Rejected: one row must never cost the
  day's lead.
