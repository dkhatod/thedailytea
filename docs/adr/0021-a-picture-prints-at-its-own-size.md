# ADR-0021: A picture prints at its own size, and a big one breaks the text

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed
- **Date:** 2026-10-23
- **Deciders:** Dhruv Khatod
- **Related:** ADR-0019, ADR-0020, `docs/page-contract.md` §6, TASK-DK0038

## Context

ADR-0019-era pages gave every body picture the same treatment: full column
width, cropped to a 3:2 box. Two failures followed, both visible on edition
No. 1:

1. **Small pictures were inflated.** A Substack post draws section breaks with
   a long, thin divider (`..._1503x65.png`, a 23:1 strip) and small logos and
   icons. Printed at the column measure, the divider became a smeared 331×221 px
   band: a decoration rendered as a photograph. Of 11 328 image blocks in the
   database, 3 762 are 6:1 or wider and 3 555 are 80 px tall or less.
2. **Real pictures were crammed into a column.** A newspaper breaks a story
   with a picture across the measure. Forcing every photograph into one column
   of a two-column flow made the pages read like a web article, not a paper.

The earlier attempt at spanning pictures was reverted because a
`column-span: all` figure inside one multi-column flow breaks the flow: the
browser balances the columns around it and leaves a tail the composer's
sequential line count cannot charge (5–20 rows of overflow).

## Decision

**A picture prints by size class, and the composer measures the class.**

1. **Class from the source's own dimensions** (`width`/`height` on the block,
   else parsed from the URL's `WxH`, else a name hint such as `linebreak`):
   - **rule** — aspect ≥ 6:1 (or a divider by name): a thin centred line, ¼ of
     the column wide, at most one row;
   - **small** — a source no wider than 300 px: its own size, never upscaled,
     at most 12 rows;
   - **picture** — everything else: across the whole measure, cropped to at most
     14 rows.
2. **A spanning picture ends the text run.** A part prints as *runs*: a text
   run, a full-measure figure, another text run. The composer charges each text
   run as `ceil(lines / columns)` — a self-contained multi-column flow, which
   is exact — and the figure as its box. No spanning element ever sits inside a
   multi-column container.
3. **The renderer follows the composer's runs.** The plan travels in
   `display.runs` (`text`, `figure`, `inline`), so the renderer never re-derives
   the class or the box. Inline pictures carry their charged rows and print at
   `rows × leading`.
4. **A cover that is not a photograph prints no plate.** If the item's own
   cover is a rule (a 1100×100 mock, a linebreak), the composer sets
   `display.plate = false`, skips the 3:2 plate charge, and the picture stays in
   the text at its own size.
5. **The rules are frozen in the edition** (`geometry.contract.figure`) and the
   composer version is `6`; a pre-contract edition keeps its legacy rendering.

## Consequences

### Positive

- A divider reads as a printed line, not a smear; an icon stays an icon.
- A photograph breaks the columns across the measure, which is what makes a
  page read as a newspaper rather than a column of web content.
- Charging is exact by construction: each text run is its own flow, so the
  columns the browser balances are the columns the composer counted.
- Edition No. 1 recomposes to 16 pages with the lead's divider one row and the
  long story's photographs at 14 rows each.

### Negative

- Pictures make the paper longer (15 → 16 pages on edition No. 1) and reduce
  the text on a page that carries one.
- Size detection is a heuristic when the payload has no dimensions: a
  photograph named `linebreak` would print as a line, and a screenshot without
  a size prints as a 3:2 picture.

### Neutral

- Two implementations of the class rule would drift; the composer owns it and
  the renderer reads the answer, so only one exists.
- A `small` picture is capped in rows, so a tall narrow source is scaled down
  rather than allowed to take half a column.

## Alternatives considered

- **Keep every picture at the column measure (ADR-0019 as written):** rejected.
  It is the failure the requester reported.
- **Full-bleed pictures into the page margins:** rejected for now. It is a
  different, larger decision (the margin is the paper's frame), and a
  measure-wide figure already breaks the text.
- **`column-span: all` inside one multi-column flow:** rejected on evidence:
  it balances the columns itself and produced 5–20 rows of overflow on the
  printed page.
- **Detect size by fetching image bytes at compose time:** rejected. The
  composer is deterministic and offline; the URL and the stored attributes are
  the evidence available.
- **Print dividers as the paper's own typographic rule:** attractive, but it
  discards the writer's asset. Printing the asset small and thin is honest.

## References

- `docs/page-contract.md` §6 (Measure and type, Pictures)
- ADR-0019 (a section finishes its stories), ADR-0020 (a teaser points inside)
- `backend/app/composition/page_contract.py` (`figure_kind`, `image_size`)
- `backend/app/composition/layout.py` (`_picture`, `_part_runs`)
