# ADR-0032: The composer's page is one cursor, and its modules are four

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

| | |
|---|---|
| **Status** | Proposed |
| **Date** | 2026-10-30 |
| **Deciders** | Dhruv Khatod |
| **Related** | TASK-DK0072 (review + fix + split); `docs/composer-design.md` §5.1, §8, §9, §15, §16; `docs/page-contract.md` §1, §7; ADR-0013 (the composer owns the page), ADR-0016 (`cut_unplaceable`), ADR-0018 (sections share a sheet), ADR-0019 (the paper's ceiling) |

## Context

ADR-0013 moved the page into the composer. The implementation that followed kept
the page in five mutable counters — a `_Sheet` dataclass, `state.own_pages`, a
per-block `block_rows`, a set of printed pages and a `paper_sheet` string — and
undid a placement by truncating those counters when an item did not fit
(`snapshot` / `del state.placements[...]` / `set(sorted(state.pages)[:n])`).

A review in TASK-DK0072 found four defects in that state machine, all in the
overflow, ceiling and first-page region:

1. **The paper's first page could disappear.** When the opening unit did not fit
   the first page's 33 rows (the nameplate's 6 are reserved), the walk opened the
   *next* page and left the first empty. Page numbers shifted (`A2..An`), no page
   carried the nameplate, and the page contract could not see it: it counts
   pages, it does not check that `A1` exists.
2. **The ceiling guard leaked a full page.** After a tail drained to the limit,
   the guard cut the next item but had already reset the block cursor to row 0,
   so the item after that printed on top of the last one. The gate then raised
   `PageContractError` — the edition was never written. This was a regression in
   TASK-DK0069, which is in review.
3. **A tail lost at the ceiling vanished in silence.** The drain stopped without
   a placement, without a cut row and without `display.truncated`: the story
   printed as one part of one and the rest of its text was gone.
4. **A section below another could put a page's first row at 4**, past the
   contract's 3-row furniture budget, because a section band and a block label
   were charged on the same band.

Overflow also had no name. `docs/composer-design.md` §9 and §15 already specify
`cut_moved_for_space`, and nothing emitted it: every geometry failure was written
as `cut_unplaceable`, which ADR-0016 reserves for one indivisible block taller
than a page.

Separately, the solve cost grew with the square of the section count: each
candidate arrangement re-placed the **whole paper** (6 × sections full walks),
re-measured every item, and ran the conformance check per candidate. Measured on
the largest shapes: 24 sections / 51 items cost 893 ms and 140 whole-paper walks;
a 345-candidate pool cost 956 ms with 48,920 line measurements. The measurement
let none of the design's next steps (a richer candidate set, cross-section jumps)
be affordable.

One module of 1,914 lines held the geometry, the measurement, the objective, the
grid mechanics and the contract gate. AGENTS.md asks for single-purpose modules
and for a split when a module has more than one responsibility.

## Decision

**We will hold the printed page in one immutable cursor, and split the composer
into four modules.**

1. **`sheet.py` owns the page.** `Cursor` is the sheet being filled; `Paper` is
   the paper so far. Every operation returns a new `Paper`, and three facts live
   only there:
   - a page number is minted when a placement lands on it, so the paper prints
     `A1..An` with no gap and an unused page spends no number;
   - the nameplate is charged to the first page that prints, so it cannot be
     charged to a page that was abandoned;
   - the ceiling is one check in `new_page`, so a story, a panel and a drained
     tail meet the same bound.
2. **`measure.py` owns what an item costs.** `rows_of`, `reading_unit`,
   `part_runs`, the plate rule and the bounded brief. `Measurer` caches one
   solve's answers, keyed by (item, span, role, picture), so a candidate is
   scored on numbers computed once.
3. **`arrange.py` owns what is decided before a page is walked:** blocks,
   sections, the layout file, the fixed candidate set, the objective, and the
   structured `Cut`.
4. **`layout.py` owns the walk.** `place_section` places one section on a
   `Paper` and returns the paper it leaves; `solve` carries the winner forward
   and evaluates each candidate on the state its choice really produces. The
   conformance gate runs once, on the final plan.
5. **Overflow is cut, and the cut says which.** An item with no room is
   `cut_moved_for_space` with `params.block`; an indivisible block taller than a
   page stays `cut_unplaceable` (ADR-0016); a story whose tail stops at the
   ceiling keeps its printed parts and is marked `display.truncated`, and its
   cut is recorded with `params.partial = true`. `compose` writes a Left out row
   only for a non-partial cut: a story that printed is explained by its foot
   line, not by the Left out page.
6. **The paper's first page is never abandoned.** If the opening unit does not
   fit under the nameplate, the walk measures it once more without its picture
   and prints that on page 1 — the front page is a shop window, and dropping a
   picture beats printing a paper with no nameplate. If it still does not fit,
   it is cut `cut_moved_for_space` (`reason: "front_page"`) and the next block
   takes the page.
7. **A page carries one department heading.** A section may start below another
   on a shared sheet only when that page's first band starts inside the furniture
   budget; otherwise it opens its own page. A brief group label is charged only
   where it does not push the page's first placement past
   `FURNITURE_ROWS_MAX`.
8. **The page ceiling stays 24** (`EDITION_PAGES_MAX`). A newspaper that grows
   without a bound is unreadable and the reader's page grid cannot hold it.

## Consequences

### Positive

- The four defects are unrepresentable, not merely fixed: no state to roll back,
  one place that mints a page, one place that checks the ceiling.
- The solve is linear in sections instead of quadratic. The same shapes now:
  24 sections / 51 items 893 ms → 28 ms; 12 sections 240 ms → 16 ms; a
  345-candidate pool 956 ms → 162 ms. Measurements fall from 48,920 line
  measurements to 3,328 row lookups (cached).
- A candidate is scored on the sheet it would really produce, so the objective's
  fill term is honest on a shared page.
- Every non-placement has a named reason, so the reader's Left out page and the
  "why" panel can distinguish "no room today" from "cannot be printed at all".
- Four modules of ~200–650 lines replace one of 1,914, with the dependency
  direction `page_contract → typography → sheet → measure → arrange → layout`.

### Negative

- A gated seam changed; the page-contract and layout tests that reached into
  private helpers (`_rows_per_block`, `_part_runs`) moved to `measure`'s public
  names.
- `place_section` returns a `Paper` the caller must thread; a future caller that
  forgets to carry it would silently lay sections on the same sheet.
- A section below another now sometimes spends a page it used to share, because a
  page may carry only one department heading (fix 7).
- Dropping the lead's picture on page 1 is a policy the user did not choose; it
  is recorded on the placement (`display.plate = false`) so the page knows.
- `COMPOSER_VERSION` moves to `7`: readers must treat stored placements from
  version 6 and earlier as the old numbering.

### Neutral

- No schema change: the placement columns are unchanged; `cuts` is plan-internal
  and becomes `edition_cuts` rows as before.
- `cut_moved_for_space` was already specified; it now has a producer and a test.

## Alternatives considered

- **Patch the four defects in place.** Rejected: the review's evidence is that
  the same state machine produced four independent failures in one region; the
  next slice would add a fifth.
- **Keep `place()` whole-paper and only add the measurement cache.** Rejected:
  halves the constant, leaves the quadratic term, and still validates a candidate
  by raising.
- **Make `layout.py` a thin re-export and put `solve` in `arrange.py`.**
  Rejected: `solve` needs the walk; injecting the walk into `arrange` would hide
  the dependency the other way and make the objective harder to test alone.
- **Raise `FURNITURE_ROWS_MAX` to 4 so band + label fits.** Rejected: the contract
  is the page's anatomy, and 3 rows is what the design draws; the composer should
  not print two headings on one band.
- **Let the first page be skipped and renumber from `A1`.** Rejected: the nameplate
  has to print, and a paper that silently loses its front page is the defect this
  ADR exists for.
- **Grow the paper past 24 pages when content demands it.** Rejected by the
  product decision recorded here: a newspaper is finite, and the reader's grid
  and rhythm assume a bounded paper.

## References

- `docs/composer-design.md` (§5.1, §8, §9, §15, §16), `docs/page-contract.md` §1, §7
- ADR-0013, ADR-0016, ADR-0018, ADR-0019
- TASK-DK0072 (the review, the reproductions and the split), TASK-DK0069
