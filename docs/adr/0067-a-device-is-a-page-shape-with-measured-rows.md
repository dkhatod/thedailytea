# ADR-0067: A device is a page shape with its own measured rows

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed (needs owner approval; drafted from the direction study of 2026-11-09).
  **Deliberately unrefined:** it stays at this level until a chosen direction demonstrates
  which measured primitive is actually needed, and how content, background, crop and
  overlap are accounted for. Do not implement from this draft.
- **Date:** 2026-11-09
- **Deciders:** Dhruv Khatod
- **Related:** ADR-0066 (a look may vary type), ADR-0051 (ceiling loss),
  `docs/page-contract.md` §6, `scripts/composition_workbench/experimental/devices.py`

## Context

The studio's three directions use devices the page contract has no shape for: a
full-bleed hero image that runs to the sheet edge, and an ink field that fills a band of
the page behind the opening. `experimental/devices.py` already names four devices
(`plate-band`, `gallery-margin`, `split-field`, `ribbon`) and the chooser scores them,
but the page contract only knows a placement's grid rectangle. So a device cannot be
measured, cannot be charged rows, and the reader therefore cannot draw one.

The consequence is a design ceiling: every direction that matters (a bleed, an ink
field, a full-width pass) is "conceptual", and the only buildable papers are
rearrangements of the same rectangles. That is the report from the owner: "we are
overhauling composition and how the newspaper looks though".

## Decision (shape of the answer, not yet the answer)

A **device** would become a page shape with a measured region, not a decoration. What a
chosen direction must demonstrate before this is decided:

- **Which primitive.** A bleed needs an image crop box that may leave the text grid; an
  ink field needs a background region with a text-safe area. They are not the same
  primitive, and a direction may need only one.
- **Content accounting.** What happens to the rows a device covers: are they charged to
  the device, to the placement above it, or to nothing? No device may make a page's rows
  unaccountable.
- **Overlap.** Which placements may sit over a background, and what proves the text stays
  legible and inside its own box.
- **Crop.** A bleed crops a source picture; the edition must record the crop box so the
  picture is not silently re-framed later.

The rest of this ADR describes the shape those answers would take.

- A device declares **rows it needs** at a given look, measured by the composer with the
  look's type spec, exactly as a placement is measured today.
- It is offered to the paginator as a region of the sheet. The paginator may place it
  only when the region fits, and the rows it charges are the rows it measured.
- The emitted edition records the device with its region, the rows charged, and the
  reason it was chosen or skipped. The reader draws the device from that record alone.
- Two devices start life here: **full-bleed hero** (a picture at the sheet's edge, with
  a declared crop box) and **ink field** (a coloured band behind an opening, with a
  declared text-safe area). Others follow the same shape.

The frame rules of ADR-0066 still hold: twelve columns, the foot, exactly-once coverage,
and no placement past the foot. A device may reach the sheet edge; it may not leave the
sheet, and it may not hide the folio.

## Consequences

### Positive

- A direction can be built, measured and checked instead of sketched.
- The reader gains a small, enumerable set of drawing primitives rather than a new
  layout engine per direction.
- A device that does not fit is skipped with a reason, so a bold design cannot quietly
  break the page.

### Negative

- The paginator grows a second kind of occupant of the sheet. Overlap rules between a
  device and a placement must be explicit, or two shapes can claim one row.
- A bleed is not a rectangle in the text grid; the reader needs a clip box and a crop
  policy that the page contract must state.

### Neutral

- Existing pages carry no device and are unchanged.
- Devices are opt-in per look (ADR-0066), so the house look keeps printing as it does.

## Alternatives considered

- **Draw devices in the reader only, outside the plan.** Rejected: unmeasured drawing is
  how a page overflows the foot with nothing to blame — the failure already paid for
  with the 46-row placement.
- **Make every device a special-case Svelte component.** Rejected: it moves the rule into
  the renderer, where the composer cannot see it, and the reasons would stop being
  structured.
- **One device only (a bleed) and nothing else.** Rejected for now: the ink field is the
  difference between "a photo-led paper" and "a designed opening", and it costs the same
  shape.

## References

- `scripts/composition_workbench/experimental/devices.py` (the device catalogue)
- `scripts/composition_workbench/artist_studies.py` (ink field, hero, passage)
- `docs/page-contract.md` §6 "The drawing plan"
