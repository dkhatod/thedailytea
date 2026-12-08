# ADR-0122 amendment 01: The drawing vocabulary as built

- **Status:** accepted (owner-delegated to the manager, D218, 2 Dec 2026). Amends ADR-0122.
- **Date:** 2026-12-02
- **Deciders:** owner (D201, D214, D217), manager (D218)
- **Related:** ADR-0107 (one token sheet), ADR-0113 (colour lineage), ADR-0117 (invariants),
  ADR-0119 amendment 01 (a chart is a series of shapes), ADR-0121 (the page negotiates),
  `contracts/page_draw.py`, `contracts/effect_recipe.py`, `flow/draw.py`,
  `frontend/src/lib/curated/primitives/`, `docs/drawing-vocabulary.md`.

## What was built

ADR-0122's eight decision items, as one vocabulary the plan states and the reader draws:

1. **`shape`** — a primitive whose marks are `path`, `circle`, `arc` or `polygon`, in the
   primitive's own box, filled and/or stroked by a palette tone (`ShapeGeometry`). One primitive
   holds many marks, so a vinyl's grooves or a chart's bars are one primitive and one `<svg>`.
2. **`transform`** — rotation and skew about a stated origin, with the axis-aligned
   `bounds_px` the composer measured after it; every invariant and critic reads `drawn_box()`
   (its bounds when stated, its box otherwise), never the upright box.
3. **`clip`** — by a shape, by a picture's subject mask (`mask`, `mask_columns`, `mask_model`,
   `holds_px`), or by a matting model's cut-out offer (`cutout_src`, `cutout_model`, `holds_px`).
   **A hold is a fact of the mask**: an offer that states `holds_px` wins; today's small
   saliency mask falls back to `MASK_COLUMNS x style.mask.print_px_per_cell` (the legacy row).
   A clip wider than its hold is not emitted; the part states `clip.mask_too_small
   {holds_px, need_px, clip}`.
4. **`z`, `opacity`, `blend`** — stated on **every** primitive, text included. The reader keeps
   HTML text and interleaves it with the art planes by `z-index`, so a masthead can stand over
   the art and under the subject (cover A). `blend` is two ink behaviours only: `normal`
   (knockout) and `multiply` (overprint); a screen or an overlay models light, not ink, and is
   refused. Absent `z` keeps the plan's document order.
5. **Tone filters** — `duotone` (a two-plate luminance ramp between two inks), `screentone`
   (a dot at a stated `pitch_px` and `angle_deg`, screened through the image's own luminance),
   `one_colour` (one ink on the paper). The plan states the resolved inks, so lineage traces
   them; a style row states palette tones; a style that states a hex is refused at load.
6. **`writing_mode`** — a property of text; the composer measures one glyph per line and the
   reader draws the spine.
7. **Effects are recipes** — `styles/<name>/effects.json` ships the recipes a block may name;
   each is an ordered list of the measured stamps the engine owns (`chord`, `scrim`,
   `numeral_fill`, `bleed`) and constant field writes. The four effects the paper had are one
   stamp each, so their plans are unchanged. A block naming an effect the style does not ship
   refuses at load with `effect.recipe_unknown {block, effect}`.
8. **One component per primitive type** — `primitives/Text`, `Picture`, `Shape`, `Rule`,
   `Marks`, `Rows`, `Art` and one `Filters` defs per page; `Primitive.svelte` dispatches.
   The house styles live in one sheet (`primitives/primitive.css`).

**The plan's schema version does not rise.** Every field is optional and defaults to the
behaviour a stored plan already draws; the page is byte-identical on the five real nights (278
pages), and the only plan difference is the new keys at their defaults. A stored plan therefore
validates and draws exactly as it did.

## Consequences

- A new art move is a style row: a shape's geometry, a clip, a treatment or an effect recipe.
  `docs/drawing-vocabulary.md` is the specimen book a designer reads.
- "Effects are data" is a check, not a claim: deleting a recipe refuses the style and names the
  block; a grep test keeps a shipped recipe id out of the engine's code.
- The reader resolved nothing new at draw time: it resolves palette slots and draws stated
  geometry, which is what keeps the critic able to measure the page.

## Named limits (registered, not hidden)

- A screentone's dot tile is an SVG `feImage`; if a browser cannot tile it, the CSS pattern
  fallback is the registered alternative and the specimen shows which one printed.
- Type **under** a cut-out is judged by the title's own box (`depth.title_covered`), not per
  glyph: the plan carries line boxes. It is the conservative read.
- A mask's edge at print size is ML1's model study; this amendment states the hold and refuses
  above it, and never prints a soft edge silently.
