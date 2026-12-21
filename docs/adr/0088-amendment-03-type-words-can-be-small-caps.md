# ADR-0088 amendment 03: a type role states small caps and tracking

- **Status:** accepted (the owner approved it 18 November 2026; the code it covers is in the tree)
- **Deciders:** the owner
- **Related:** ADR-0088 (the curated engine), `docs/archive/curated-edition-implementation-plan-2026-11.md` §8.0,
  `docs/curated-covers.md`, `backend/app/curated/contracts/style.py`, `docs/mockups/curated-edition/covers.html`

## Context

The approved covers print the date line and the folio as tracked small caps:
`covers.html` sets them `letter-spacing: .08em; text-transform: uppercase`. The engine had no
way to say that. A renderer that guesses "a label is uppercase" from the role makes the look a
rule of the code; a style that cannot state it cannot be changed by a designer, and a second
style could not show a different treatment.

The page plan is the only thing the reader draws, and the composer measures every line before
it gets there. So a treatment that changes width has to be stated in the style, carried on the
plan, and counted by the measure — otherwise the reader would draw lines the composer never
measured.

## Decision

- `TypeSpec` gains two optional fields: `caps: bool = False` and `tracking_px: float | None`.
  They are the style's. No other text property joins them without the owner's decision.
- Small caps are **capitals at the stated size**. The product ships no small-cap cut, so the
  style says `caps` and the composer sets the words as capitals before it measures them.
- `tracking_px` is the gap the renderer adds after each character. The composer counts it in
  every measured width, so a tracked label fits its column and the reader breaks nothing.
- The contract refuses tracking that is negative, or wider than the type it tracks: the first
  closes the type up, and the second is a gap, not spacing. The refusal names the role.
- The magazine style states both fields on `cover-date` and `folio`: `caps: true`,
  `tracking_px: 1.0`, which is the mockup's `.08em` at 12 px and 11 px.

## Consequences

### Positive

- The cover date row and the folio read as the approved mockup, and the style says so in two
  words a designer can read and change.
- The plan carries the two fields, so the reader draws exactly what the composer measured, and
  a future style can state a different treatment without an engine change.

### Negative

- A tracked line is drawn about one tracking gap wider than its bare glyphs, and the graph of
  the last character carries that gap inside the box. The plan counts it, so a line never
  overflows its measure.
- Four modules read the fields (the contract, the flow's typesetter, the flow's writer, and the
  reader). Adding a text property later means touching the same four.

### Neutral

- The existing fields keep their meaning: a role that states neither field prints exactly as it
  did before this amendment.
- The style contract's version does not change: both fields default to the old behaviour.

## Alternatives considered

- **The reader decides by role:** rejected — it hides a design decision in code, and a second
  style could not differ.
- **A separate `text-style` object per role:** rejected as speculative: two numbers do not need
  a layer, and the owner asked for a minimal schema.
- **True small caps from a small-cap cut of the face:** rejected for now: the shipped cuts have
  no small-cap variant, and inventing one is a font task, not a layout task.

## References

- `docs/archive/curated-edition-implementation-plan-2026-11.md` §8.0 (the owner's decision, 17 November 2026)
- `docs/mockups/curated-edition/covers.html` (the approved cover, `.cap` and `.folio`)
- ADR-0088 (the curated engine and its style contract)
