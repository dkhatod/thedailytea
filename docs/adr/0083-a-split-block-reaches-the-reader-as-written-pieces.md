# ADR-0083: A split block's pieces reach the reader as written pieces

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.
- **Status:** **accepted by the owner** (2026-11-11). The code is `db5a31c9` · `468a3c2d`; a continued block's
  pieces carry `split_offset_utf16`, the adapter cuts there, and the joined pieces equal the whole text byte for byte.
- **Date:** 2026-11-11
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0321, ADR-0010 (block kinds), ADR-0013 §11 (block ranges), `docs/composition.md`, `pagination.paragraph.continued`

## Context

A paragraph that continues across a page break is one source block printed in
two pieces. The paginator states the split once, in
`pagination.paragraph.continued` (`block`, `lines_before`, `lines_after`,
`split_after_lines`), and the plan repeats those numbers where a renderer reads
them: each of the block's two page rows carries the whole text and a
`part {index, of, split_after_lines, lines}`.

The reader's adapter (`frontend/src/lib/layout/fromPlan.ts`) did not read `part`.
It mapped every row to a `BodyBlock` carrying the whole text, so the reader
printed the paragraph in full on both pages — the same sentence twice in a row,
confirmed in the browser, and the failure a reader notices first.

Two things made this possible and will make it happen again:

1. The block a drawing receives had no field for "this is a piece of one block",
   so a piece that lost its row context could not be told from a whole paragraph.
2. The drawing was free to cut text itself. The dev slice surface does exactly
   that: it re-measures the paragraph in the browser to find the cut line. A
   second author of one decision is how the two surfaces came to disagree.

## Decision

We will carry the plan's piece on the block the reader draws.

1. `BodyBlock` (paragraph variant) takes an optional
   `part {index, of, splitAfterLines, lines}`. Absent means the block prints
   whole; that is the same shape a stored edition keeps, so older editions draw
   unchanged.
2. The plan states the cut in characters as well as lines: a continued row carries
   `split_offset_utf16`, an index into its text in the unit a browser string
   indexes with. The plan → reader adapter cuts at exactly that index, so the
   drawn piece and the stated cut are one number. A plan that states lines only
   (an older plan) is cut at the same fraction of the text its lines state, at a
   word boundary; the two pieces join back into the source text either way. The
   adapter also spends the plan's `lines` on such a row rather than estimating
   them.
3. The surface prints the piece it is handed and states the plan's numbers on it
   (`data-part`, `data-parts`, `data-split-after`, `data-lines`). It never cuts
   text on its own.
4. The break reason (`break.paragraph-continued`) stays what it is: the record of
   *why* the page broke. It is not the drawing instruction and no drawing reads it.

## Consequences

### Positive

- A reader meets a continued paragraph once, in order, and no word is dropped:
  the halves join back into the source text.
- A piece states which block it belongs to and which half it is, so a ledger, a
  probe, or a later renderer can join the halves without guessing.
- One author for the split. A renderer that re-measures to find the cut has
  nothing to re-measure.

### Negative

- A page break is one cut, so a block split three ways would need three offsets;
  the engine splits a paragraph in two, and a three-way split would have to say so
  explicitly.
- A split row's `lines` are the plan's, while its neighbours' are estimated, so a
  page's row total mixes one stated number with estimates. The reader is told.

### Neutral

- The dev slice surface still re-measures the cut in the browser for the ledger's
  `split_offset_utf16`. That is a study instrument reading the drawn page, not the
  product's renderer, and it should follow this decision when it is next touched.

## Alternatives considered

- **Drop the second half.** Fixes the duplicate by losing the tail of every
  continued paragraph — silent omission, worse than the defect.
- **Clip in the surface from the break reason.** Leaves the plan's numbers in a
  reason, gives every surface its own copy of the cut, and lets the drawn piece
  disagree with the stated one.
- **Cut from the line count alone.** The first shape of this decision, and not
  enough: a line count says what was decided, never where, so every renderer with
  a different measure cut somewhere else. Taken, then replaced by the offset.
- **Render the plan's page box in the reader.** Makes the drawn line count equal
  the stated one. It is a change to what the reader is, not to how a split
  prints, and is out of scope here.

## References

- `frontend/src/lib/layout/fromPlan.ts`, `frontend/src/lib/layout/types.ts`,
  `frontend/src/lib/renderers/Blocks.svelte`
- `frontend/src/lib/layout/planContinuity.test.ts` (the reviewer's regression test),
  `frontend/src/lib/layout/planParts.test.ts` (the falsifiers)
- `scripts/slice/probe-parts.mjs` (the browser probe)
- `backend/app/composition/intent/pagination.py` (`paragraph.continued`),
  `backend/app/composition/intent/plan.py` (the row's `part`)
