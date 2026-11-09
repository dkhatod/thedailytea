# ADR-0066: A look may vary type and plate treatment inside the page contract

- **Status:** proposed (needs owner approval; drafted from the direction study of 2026-11-09)
- **Date:** 2026-11-09
- **Deciders:** Dhruv Khatod
- **Related:** ADR-0051 (ceiling loss), ADR-0064 (a voice is judged by its reasons),
  `docs/page-contract.md` §5–6, `docs/paper-page-design.md` §2–4,
  `scripts/composition_workbench/experimental/look.py`

## Context

Three artist directions were drawn in the studio: *paired* (a picture and the headline
share the opening), *ink* (one warm ink field gives the opening a bold voice), and
*passage* (a wide image becomes a change of pace). Each carries a palette, a display
scale and a device set as data (`experimental/look.py`).

The workbench can render their geometry, and the real reader cannot render their voice.
The reason is the contract, not the renderer: `docs/page-contract.md` fixes the type
ladder, the plate aspect and the column count as *page* facts, so a look has nothing to
change. Today every edition must look like the same paper with different rectangles —
which is exactly the complaint from the owner: "it renders the same as before".

The page contract exists for good reasons: rows are the coin of the paper, and a
composer that can change type at will can no longer promise that a page fits.

## Decision

Split the contract into a **frame** and a **voice**:

- **Frame (fixed for every paper).** Twelve columns, the A4 sheet, the foot and the
  running head, the row that every placement is charged in, exactly-once source
  coverage, and no placement past the foot. A look may not change these.
- **Voice (look data, inside limits).** Body size and leading, headline ladder,
  measure (1–3 columns), plate aspect inside 3:2…4:5, rules and ink (background,
  text, accent), and which devices the edition may use. Every limit is a range with a
  number, not a taste: body 11–15 px, leading 1.35–1.7, headline ladder 1.4–3.2× body,
  plate aspect 1.4–1.8.
- **Rows stay honest.** A placement is still charged with the look's own type spec
  (`measure.py` takes the look's spec, not a global default), so a page that fits
  under one look is measured under that look. The composer refuses a plan whose rows
  exceed the sheet, whatever the look.
- **A paper chooses its look.** The look is a paper setting with a good default and one
  sentence of explanation ("your paper's type and colour"), not a hidden profile.

Every page keeps the page's own reasons, so a look is auditable: the edition records
which look printed and why it was chosen (ADR-0064).

## Consequences

### Positive

- An edition can have a visual identity without forking the reader.
- The row contract survives: measurements move with the look, and overflow is still a
  refusal, not a styling accident.
- A paper can change its look without re-composing, and compare looks page by page.

### Negative

- Every renderer path that assumed fixed type must read the look's spec. The reader's
  CSS variables are already the seam; the composer's defaults are not.
- Stored editions carry a look. A missing look must mean "the house look", not "no
  type", or old editions reflow.

### Neutral

- Existing editions print as the house look and are unchanged.
- The studio's three looks become the first three candidates for the setting.

## Alternatives considered

- **Keep the ladder fixed and vary only palette and devices.** Rejected: the study shows
  most of the difference the owner asked for is type and measure, not colour.
- **Free type entirely.** Rejected: rows would stop meaning the same thing on two
  papers, and the ceiling/no-overflow rules could not be checked.
- **A second reader for expressive papers.** Rejected: two renderers drift, and the
  owner has one paper.

## References

- `scripts/composition_workbench/experimental/look.py` (looks as data)
- `scripts/composition_workbench/artist_studies.py` (the three directions drawn)
- `docs/paper-page-design.md` §2 "The page model", §4 "The type a block prints"
