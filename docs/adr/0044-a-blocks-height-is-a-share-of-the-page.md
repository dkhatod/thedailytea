# ADR-0044: A block's height is a share of the page

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

| | |
|---|---|
| **Status** | Proposed |
| **Date** | 2026-11-02 |
| **Deciders** | Dhruv Khatod |
| **Related** | TASK-DK0113, TASK-DK0112; ADR-0019, ADR-0033, ADR-0041, ADR-0042; `docs/page-contract.md` §2, §3, §5; `docs/looks-and-arrangement-design.md` §5; `docs/composer-design.md` §13 |

## Context

A block says how wide it is and how many items it may take (`docs/page-contract.md`,
`BLOCK_KEYS`). It does not say how tall it is: the height comes from measuring
what landed in it. That is right for an article, because a story finishes
however many pages it needs (ADR-0019). It is wrong for a list. A rail of
briefs, a headline index, a tile grid: each one is a module on the page, and a
reader who wants "four rows of covers beside the lead" has no way to ask for it.

ADR-0042 concluded that "the look sets density, the width sets size", and
deferred drawn page areas. That left the vertical measure unowned: width is a
horizontal promise, and nothing states how far down a module may run. Two
blocks of the same look and width can therefore print 6 rows or 26, depending on
the week's copy, and a page cannot hold a fixed shape.

The owner's question (TASK-DK0112) was blunter: a story takes far more room than
a block promises, so should a block choose how many stories go in it? A count is
the wrong unit, because two stories of the same count differ in length by an
order of magnitude. Extent is the right unit.

## Decision

1. **A block may author its height as a share of the page.** The key is
   `height`, and its values are a closed set: `auto` (absent), `quarter`, `half`,
   `page`. `auto` is the default and means "the measure decides", exactly as
   today. The composer converts the share to whole grid rows from the page
   geometry (`rows_per_page(leading)`), rounded to the nearest row, at least 1.
2. **Height applies to the looks whose entries are atomic:** `line`, `row`,
   `agenda`, `tile` and — since ADR-0053 gave it a reservation — `contents`. The
   composer ignores it on `story`, `lead` and `brief`, and the settings surface
   only offers it once such a look is chosen, so the reader never sets a control
   that does nothing. A story finishes (ADR-0019); a brief is bounded by its own
   line maxima. A height on either is the one setting that could stop a story on
   a healthy paper. On a `contents` block the authored height caps the entries
   and the reserve pad is clamped by it (`walk_entries.py`), so the block cannot
   reserve rows it will not print.
3. **The budget is spent on whole entries, from the block's start.** The
   composer prints entries while the next whole entry still fits the budget. An
   entry is never split. The first entry always prints, even when it alone
   exceeds the budget, so a height can never empty a block.
4. **The remainder is cut, and says so.** Items the budget kept out are cut with
   `cut_moved_for_space` and `params.reason: "height"`, alongside the block and
   section keys. They appear on the paper's "Left out" page with that reason.
   The budget never adds a page and never moves an item to a later block.
5. **Spare rows stay spare.** The block does not pad to its budget, and no
   filler or holdover is placed (ADR-0041 is design only). A block that prints
   less than its share leaves the page shorter, and the next block moves up.
6. **The surface shows the measurement, not a promise.** The settings surface
   offers the four values as a size, and prints the rows the block really took.

## Consequences

### Positive
- A page can hold a fixed shape: a rail of four rows stays a rail of four rows.
- Height and width are separate promises: width says how far across, height says
  how far down. ADR-0042's "one lever per outcome" still holds, because a look
  sets density and a height sets extent.
- The unit is rows, which the composer already measures, so no new measurement
  code and no second model of the page.

### Negative
- A sized block can leave visible white space where a denser paper would have
  filled it, until ADR-0041 lands.
- A reader who sizes a list too small sees fewer briefs than the section
  selected, which looks like a bug unless the "Left out" page is read.
- Two settings now affect a block's box; a reader can set a width that makes the
  height impossible. Width wins, and the block prints narrower and shorter than
  asked, which the rows readout shows.

### Neutral
- `height` is a block key, so schema 3 layouts accept it with no migration.
- The share is resolved against the page the block lands on, not against a
  hypothetical page, so a later page with section furniture gives fewer rows.

## Alternatives considered

- **A count of stories ("3 stories"):** rejected. Length varies by an order of
  magnitude, so the count promises a box the composer cannot keep. `max_items`
  already exists as a ceiling and stays a ceiling.
- **Explicit rows in the key:** rejected. Rows depend on type size and margins,
  which the reader can also change; a stored row count would silently mean
  something else after a type change.
- **A drawn page area (grid rows and columns together):** deferred with ADR-0032
  and ADR-0042. A share of the page solves the reported problem without
  reopening the area model.
- **Padding with filler or holdovers:** rejected for this slice. It depends on
  ADR-0041, which is not built, and it would make a sizing mistake invisible.

## References

- `docs/page-contract.md` §2 (grid confinement), §3 (continuation), §5 (reading
  units)
- `docs/looks-and-arrangement-design.md` §5 (the look catalogue)
- `docs/composition.md` §`cut_moved_for_space`
- ADR-0019, ADR-0033, ADR-0041, ADR-0042
