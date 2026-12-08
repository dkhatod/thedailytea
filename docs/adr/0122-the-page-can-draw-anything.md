# ADR-0122: The page can draw anything — a small, general drawing vocabulary instead of a closed list of effects

- **Status:** accepted by the owner (2 Dec 2026, DECISIONS-LOG D201). It touches the page plan contract and the reader,
  a reserved seam (`docs/extension-seams.md`); the owner reviewed it.
- **Date:** 2026-12-02
- **Deciders:** owner ("is it extensible to the point we can build all types of art and render whatever we'd want
  beautifully?"), art director
- **Related:** ADR-0107 (one token sheet), ADR-0113 (picture colour and treatment), ADR-0116 (a crop is a shot),
  ADR-0119 (a chart is a primitive drawn from data), ADR-0121 (the page negotiates with its material),
  `art-direction.md` §2, §3, §7, §9.

## Context

The page plan has six primitive types (`text`, `line`, `picture`, `rule`, `marks`, `rows`), and each is an
axis-aligned rectangle. The block language composes them well: a new page made of boxes is data only. But the
composition effects are a closed set of four (`field.from_palette`, `scrim`, `numeral.clip`, `bleed`;
`contracts/block_language.py`), and the reader draws each type in one branch of one component
(`frontend/src/lib/curated/Primitive.svelte`).

So the art the paper has already designed cannot be said:

| Move | Needs | Today |
|---|---|---|
| A figure breaks its frame; type stands behind the figure (`art-direction.md` §9) | clipping by the subject mask; layer order | no |
| Strip and slant | rotation and skew | no |
| The vinyl, grooves spaced by track durations, the loupe (Listening study, D193) | circles, arcs, paths | no |
| Duotone, screentone, a one-colour spread | tone filters from the palette | tint only |
| Charts (ADR-0119, accepted) | shapes from data | no; the colophon uses an interim SVG |
| Contour wrap | a mask as a column's shape | no |
| A numeral filled with art | text as a clip | yes, as one special case |

Each move, added the current way, is a new effect code, a new contract field and a new reader branch: the
engine grows by special cases, which `art-direction.md` §9 and the extensibility rule forbid.

## Decision

1. **A `shape` primitive.** A path, circle, arc or polygon in the primitive's own box, with a fill and a stroke
   named by palette tone. Grooves, a loupe, a slant band, a palette strip and every chart mark are shapes.
2. **Transforms on any primitive.** Rotation and skew about a stated origin. A transformed primitive still states
   its axis-aligned bounds, so the invariants (ADR-0117) keep measuring it.
3. **Clipping.** A primitive may be clipped by a shape or by a picture's subject mask. A break-out is the same
   picture drawn twice: the full art, then the subject cut-out above the type.
4. **Layer order, opacity and blend** are stated on the primitive; drawing order is never implied.
5. **Tone filters.** Duotone, screentone and a one-colour treatment take their tones from the picture's palette
   (ADR-0113 lineage), so every colour still traces.
6. **Writing mode is a property of text**, not an emulation by stacking characters.
7. **Effects become recipes.** An effect is a named combination of the primitives above, stated as data in the
   style. The closed `EffectCode` list becomes the set of shipped recipes; a new look adds a recipe, not code.
8. **The reader draws each primitive type in its own component**, with shapes, clips and filters in one SVG layer
   under the HTML text, so text stays selectable and measured by the same metrics.
9. **Masks hold print size.** The subject mask used for clipping must hold the printed size; a mask that does not
   (today's 4 KB mask) cannot bid for a clip, and the page states why. A better segmentation model is an offer
   (ADR-0121), chosen by the model study.

## The atelier test (owner, 2 Dec 2026)

The owner's reference for this decision is the atelier comp (`harness-local/review/atelier-2026-12-01/comp-a-tachikiri.png`):
one AniList cover becomes a manga page. The vocabulary must draw every move in it, from data, at print quality:

- **A cut-out that breaks its frame.** The art is clipped to its panel; the panel's frame is drawn; the subject, cut
  from the same picture by its mask, is drawn again above the frame and is not clipped by the panel, so the head
  leaves the frame (*tachikiri*). The cut-out may carry a stroke or a soft edge from the palette.
- **Layered through several pictures.** A cut-out may overlap a neighbouring panel, the gutter, a headline or another
  picture; the layer order is stated, never implied.
- **Type in depth.** An outlined numeral (stroke only, no fill) stands between the art and the cut-out.
- **Camera shots.** One picture gives several crops (ADR-0116), each in its own panel with a heavy frame.
- **Screentone.** A panel printed as halftone dots in one of the art's tones.
- **The vertical native title** as the page's spine.

A mask that clips at print size must have clean edges at that size: no halo, no stair steps. Today's masks
(`core/subject_mask.py`, a small salient-object model, a 4 KB PNG) cannot do this. An anime-trained segmentation model
and a general high-resolution matting model are offers in the model study (ML1); the picture states which model cut it
and at what size the mask holds, and a cut-out never prints above that size.

## Proof

The decision is accepted when four showcases render from data only, with no engine code written for them: the
manga break-out page (`review/atelier-2026-12-01`), the Listening gatefold with its duration-spaced vinyl, the
YouTube wall, and one colophon chart. Each lands with a knob test and a second-consumer test.

## Consequences

- New art moves cost a style recipe, not an engine change; the paper can follow its art direction.
- The plan format grows; plans stored before this decision keep rendering (every new field is optional).
- The critic and the invariants must read transformed bounds and clipped pictures (legibility under every glyph
  still holds: the ground under a clipped figure is the drawn ground).

## Alternatives considered

- **Keep adding effect codes.** Rejected: every move becomes a special case in the contract and the reader.
- **Render pages as raw SVG or a canvas.** Rejected: text would leave the measured type system, and the critic
  could no longer reason about the plan.
- **A general layout solver.** Not needed: the block language and the negotiations place things; this decision
  only widens what can be drawn.
