# ADR-0137: A shape may fill with a gradient

- **Status:** accepted (owner, 6 December; code lands in its own task)
- **Date:** 2026-12-06
- **Deciders:** owner (to accept); drafted by the DK0554 lane
- **Related:** TASK-DK0554 (the room), GAP-66, ADR-0121 (the page negotiates with its material), ADR-0122 (the page can draw anything), `docs/drawing-vocabulary.md`, `docs/extension-seams.md` (the page-draw contract is a reserved seam: this needs human review before code)

## Context

The room's photograph ground needs a veil that is thin where no text stands and as thick as each text box needs
(`flow/room_photo.py`). The drawing vocabulary can fill a shape with one colour at one opacity. So the veil is cut into up
to 64 horizontal strips, each a `shape` primitive with its own opacity, edges on exact integers and equal neighbours merged.

That works and a reader sees no seam at 100 %. It costs three things:

- **Plan size.** Up to 64 primitives for one idea, in every room page, in every frame.
- **Banding risk.** A device pixel ratio that is not an integer, or a zoomed reader, can show a hairline where two strips meet. We saw
  it once already, from a 1 px overlap that painted a row twice.
- **A second consumer cannot reuse it.** A wall, a poster or a pull quote that wants a scrim for its own text would cut its own
  strips. A defect seen twice is a missing foundation (root law 5): the foundation is a gradient.

## Decision

We will add one fill to the drawing vocabulary: a **linear gradient** on a shape mark.

- `ShapeGeometry.gradient: Gradient | None`, exclusive with `fill`, `fill_hex` (one ink rule, as now).
- `Gradient = {angle_deg, stops}`. `angle_deg` is the direction the ramp runs (0 = left to right, 90 = top to bottom).
  `stops` are two to sixteen `{at: Share, hex: HexColour, opacity: Share}`, ordered by `at`.
- The reader draws it as an SVG `<linearGradient>` in the shape's own box. No new element, no raster.
- The room's veil becomes **one** shape whose stops come from the same per-box need the strips use. The proof of contrast is
  unchanged: it is arithmetic on the opacity at each text box's centre. Stops are placed at every text box's top and bottom, so the ramp
  between two boxes is the only interpolated part, and it is at most as thick as the thicker box asks for.
- The colophon reason (`room.ground`) is unchanged. Its `scrim_max` and `contrast` keep their meaning.

A gradient colour is a hex stated by the plan. It does not invent a colour: the room states stops in the Look's own stock.

## Consequences

### Positive
- One primitive for a veil, in every frame: the plan shrinks by tens of primitives per photo page.
- No seams by construction.
- A second consumer (a wall's caption scrim, a poster's foot) uses the same fill with data only.

### Negative
- A contract change on a reserved seam, with a reader change (`Shape.svelte`) and a drawing-vocabulary entry.
- The contrast proof reads opacity at box centres, not along the whole box. A ramp that rises inside a tall box can be thinner at its top
  edge than at its centre. The stops at each box's top and bottom make the ramp flat across a box, and a test asserts it.

### Neutral
- `PhotoSpec.strips` and `falloff` become `PhotoSpec.ramp_px` (how far a veil takes to thin away from a text box).

## Alternatives considered

- **Keep the strips.** Works today. Rejected as the long-term answer for the three costs above; kept as the fallback if this ADR is not accepted.
- **A CSS `mask-image` on the picture.** Moves the veil out of the plan, so the colophon and the critic cannot see it, and the plan would stop
  describing what is drawn (ADR-0122's premise).
- **A raster veil baked at compose time.** Adds an image the plan must carry and cache, and is not editable by the row's data.
- **Radial or conic gradients now.** No consumer asks for them. Add when one does.

## References

- `backend/app/curated/flow/room_photo.py` (the strips), `backend/tests/test_curated_room.py` (the veil tests that become the gradient's oracle)
- `docs/composition-engine-gaps.md` GAP-66
