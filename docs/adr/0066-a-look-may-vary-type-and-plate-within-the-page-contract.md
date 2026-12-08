# ADR-0066: A look may vary type and plate treatment — and a geometry-changing look recomposes

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed, amended 2026-11-09 (needs owner approval)
- **Date:** 2026-11-09
- **Deciders:** Dhruv Khatod
- **Related:** ADR-0051 (ceiling loss), ADR-0064 (a voice is judged by its reasons),
  ADR-0067 (devices), `docs/page-contract.md` §5–6, `docs/paper-page-design.md` §2–4,
  `scripts/composition_workbench/experimental/look.py`, `scripts/composition_workbench/looks/`

## Context

The studio draws palettes and devices that the real reader cannot draw, and the reason is
the contract: `docs/page-contract.md` fixes the type ladder, the plate aspect and the
column count as *page* facts. So every edition must look like the same paper with
different rectangles.

Two facts about the existing look library matter for this decision, and neither is what
an earlier draft of this ADR claimed:

- A look file today carries **palette, planner weights, and enabled events/devices**
  (`looks/*.toml`). It carries **no typography**: no size, no leading, no measure. Two
  looks that differ only in palette cannot print different type scales, because no look
  can set type at all.
- Nothing in the library changes the grid, the plate, or the drawing plan. Those are
  contract values, identical for every look.

## Decision

Split the contract into a **frame** and a **voice**, and be explicit that a voice which
moves geometry **recomposes the edition**:

- **Frame (fixed for every paper).** Twelve columns, the A4 sheet, the foot rule in the
  margin, the row every placement is charged in, exactly-once source coverage, reading
  order, and no placement past the foot. A look may not change these.
- **Voice (look data, inside limits).** Body size and leading, headline ladder, measure
  (1–3 columns), the plate box, and the ink/rule/palette set. The limits are numbers:
  body 11–15 px, leading 1.35–1.7, headline ladder 1.4–3.2× body, and **one** plate
  aspect range — the plate box is a cropped landscape box of **1.4–1.8** (width/height).
  A portrait lead is not a plate in this contract; it prints as a body picture at its own
  aspect. The earlier draft's "3:2…4:5" was wrong and contradicted this range: 4:5 would
  be portrait and cannot share a box with 3:2.
- **A geometry-changing look recomposes.** Rows are a prediction of drawn height, so any
  change to size, leading, measure or plate box changes the rows every placement costs.
  Such a look may not be applied to an already-composed edition: the edition is composed
  again with the look's own type spec, and the new plan is what prints. **Only a
  palette-and-rules change is free** — it moves no row, so it may be applied to a frozen
  edition without recomposition. This ADR replaces the earlier draft's claim that looks
  "can change without re-composing" for anything geometric.
- **The composer measures with the look's spec.** `measure.py` takes the look's type spec
  and plate box, not a global default, so a plan made under a look is charged under that
  look. The composer still refuses a plan that exceeds the sheet.
- **A look never alters a picture's colour.** It may not recolour, desaturate, filter,
  blur or blend what the picture shows. Grayscale and duotone are excluded: they change
  the evidence an article presents, and a reader cannot tell a treated photograph from
  an untreated one.
- **Cropping is not "no crop", and it is one declared exception.** Printing a picture
  inside a smaller box hides part of it, so a crop is a content change and is treated as
  one:
  1. **Default: no crop.** A picture prints at its own aspect inside its column. Nothing
     is cut and no box overrides the ratio.
  2. **One declared crop per edition, when a direction needs a gesture:** a bleed or a
     hero may crop, and only when the page records `{kind: page, code: crop, params:
     {item, block, box, why}}`. The edition keeps the **original** picture reference and
     the crop box, so the full picture is still available and the decision is auditable.
  3. **A crop never hides the story's only picture.** If the source picture is the item's
     sole illustration, it prints uncropped; the crop budget is spent on an image the
     item has more than one of.
  4. **A recorded crop is reported, not excused.** A page measurement says "1 declared
     crop", never "no crop".
- **A paper chooses its look.** The look is a paper setting with a good default and one
  sentence (“your paper's type and colour”). Choosing a look is choosing a composition
  input, not a rendering mode.

## Archived editions: the effective look, frozen

An edition stores the look it printed with, as **effective values**, not as a name to be
resolved later:

- `look.id` — for diagnosis and for the reasons;
- `look.tokens` — the resolved palette, body size, leading, headline ladder, measure and
  plate box, written into the edition at compose time;
- `look.type` — the measured face's family, weights, size and leading, plus the
  **content hash of the measured metric table** the composer used;
- `composer_version` — unchanged from today.

Rules that keep an archive stable:

1. A look file may be edited, renamed or deleted; an archived edition never re-reads it.
   It prints from `look.tokens`.
2. A missing face does not fall back. The reader loads the pinned face; if it cannot, the
   page fails its proof rather than printing a substitute with different line counts.
   Fonts are self-hosted and versioned in the repository, and the metric table's hash is
   what the proof compares.
3. A palette-only change to a look file therefore affects only new editions. Reprinting an
   old edition with the new palette would be a new composition, and is not implied by
   editing a file.

## Consequences

### Positive

- A paper can have a visual identity without forking the reader.
- The row contract survives: rows are measured under the look that printed, and overflow
  is a refusal.
- An archived edition keeps its appearance without depending on a mutable file.

### Negative

- Changing a look's type re-composes every affected edition, which costs time; this is the
  honest price of measuring instead of reflowing in the browser.
- Every renderer path that assumed fixed type must read the edition's tokens. The reader's
  CSS variables are already the seam; the composer's defaults are not.
- More state in the edition document, and a proof that compares metric-table hashes.

### Neutral

- Existing editions print as the house look and are unchanged: their tokens are the
  current defaults.
- Palette-only edits stay cheap, which covers most curator iteration.

## Alternatives considered

- **Change type in the reader and let rows be approximate.** Rejected: rows would stop
  meaning the same thing on two pages, and the no-overflow rule could not be checked.
- **Re-compose on every look edit, palette included.** Rejected as needless: a palette
  change moves no row, and recomposing would rewrite archived editions for a colour.
- **Store only `look.id` and resolve it at read time.** Rejected: a curator's edit would
  silently change a paper the reader already has.

## References

- `scripts/composition_workbench/experimental/look.py` (look schema: palette, weights, events)
- `scripts/composition_workbench/looks/*.toml` (eight curated looks, none with typography today)
- `docs/paper-page-design.md` §2 "The page model", §4 "The type a block prints"
