# The drawing vocabulary — a specimen book (ADR-0122)

> **Partly proved (2 December 2026).** The vocabulary is built and the five real nights are
> byte-identical where it is unused. One specimen (the atelier plate) is shot; four are
> designed and not yet shot, and each is marked below. Read the last column before you trust a
> row. Owner rules: ADR-0122 (the decision), amendment 01 (what was built), ADR-0119
> amendment 01 (charts are shapes).

A designer who has never read the engine reads this page: pick the move, copy the row, change
the numbers. Every row names the field it uses, the style row that draws it, the tradition it
answers to, and what that tradition would refuse — refused here too.

## The vocabulary in one table

| Move | The plan states | The style row is | Specimen | Tradition · what it refuses |
|---|---|---|---|---|
| **A figure breaks its frame** (*tachikiri*) | a picture drawn twice: the art, then its own cut-out at `z: 2` with `clip.by: mask` | `{ "type": "picture", "source": "picture", "clip": { "by": "mask" }, "z": 2 }` | **atelier** (round 1, `harness-local/review/fd1-showcases/a4/page-01.png`) | manga · refuses a soft cut edge, a frame that is not a printed rule |
| **Type in depth** (a numeral behind the figure) | `z` on the numeral under the cut-out's `z` | `{ "type": "text", "style": "koma.numeral", "stroke_only": true, "stroke_px": 1.4, "z": 1 }` | atelier (the numeral did not print in round 1: see Gaps) | poster · refuses type that fights the face |
| **An outlined numeral** | `stroke_only`, `stroke_px`, `stroke_tone` | `{ "stroke_only": true, "stroke_px": 1.4 }` | atelier round 1 · **gap G1** | wall label · refuses a stroke used as a shadow |
| **Screentone** | `filter {kind: "screentone", ink, pitch_px, angle_deg}` | `{ "kind": "screentone", "ink": "ink", "pitch_px": 2.5, "angle_deg": 45 }` | atelier round 1 (middle panel) | manga · refuses a dot that is a texture, not a screen |
| **Duotone** | `filter {kind: "duotone", dark_hex, light_hex}` | `{ "kind": "duotone", "dark": "ink", "light": "paper" }` | **gap G2**: designed, not shot | jazz sleeve · refuses a third colour |
| **One colour** | `filter {kind: "one_colour", ink_hex}` | `{ "kind": "one_colour", "ink": "accent" }` | **gap G2** | Swiss poster · refuses a tint with no lineage |
| **A vinyl's grooves by track durations** | `shape` with `series {source: "entries", code: "duration", mark: "ring"}` | `{ "series": { "code": "duration", "mark": "ring", "start_px": 40, "step_px": 2 } }` | **gap G3**: the rig and the series exist, the definition is not written | record sleeve / dial · refuses a groove that is decoration |
| **Bars from a stated count** | `shape` with `series {source: "metrics", code: "pages", mark: "bar"}` | `{ "series": { "code": "pages", "mark": "bar", "step_px": 6 } }` | **gap G4** (reads NX3's landed `ColophonChart`) | Tufte / Du Bois · refuses a legend |
| **A slanted strip** | `transform {rotate_deg, bounds_px}` | `{ "transform": { "rotate_deg": -4, "origin": [0.5, 0.5] } }` | **gap G5** | Müller-Brockmann · refuses a slant that is a filter on a grid |
| **The vertical spine** | `writing_mode: "vertical"` on the text | `{ "type": "text", "writing_mode": "vertical", "style": "diptych.spine" }` | atelier round 1 · **gap G6** (the spine is not in the plate yet) | Japanese book · refuses a spine that is letter-spaced capitals |
| **A chart of one colour** | a `shape` mark's `fill` | `{ "kind": "polygon", "fill": "accent" }` | **gap G4** | Du Bois plate · refuses a grid line that carries nothing |
| **A picture that did not arrive** | the reader's own state (G23b) | — | any page whose file is missing | printer · refuses a lit empty box |

## How a row becomes a page

1. Name the move in a floor plan: the box, the picture, the words.
2. State it in a block (`styles/<style>/blocks.json`) or a plate definition
   (`harness-local/agent-workflow/evidence/foundation/showcases/<name>.json`).
3. Compose it through the composer's own functions:
   `uv run python scripts/showcase_png.py --showcase <name> --frames a4,phone`.
4. Shoot at 100 % beside the reference, write the critique, change the row. No engine file.

## Gaps, named (never hidden)

- **G1 · the outlined numeral did not print** in the atelier round 1: the numeral's leaf measured
  a box the layer does not hand it. It is a *block-language layer* gap (a text child of a layer
  keeps the block's measure), not a vocabulary gap: the plan field `stroke_only` is stated and
  the reader draws it (unit-tested). Next: give a layer's text child the picture's box.
- **G2 · the tone filters are stated and drawn, and no specimen prints them at 100 %.** The
  screentone printed (atelier middle panel, dots visible). Duotone and one-colour are covered by
  the contract and the reader's `<filter>` defs, not yet by a shot. The print-survival (PDF)
  check is not run.
- **G3 · the vinyl** has its procedure (`ShapeSeries`, `flow/draw.py`) and its real material
  (MU0's `recorded-2026-12-02.json`) but no definition; not shot.
- **G4 · the colophon chart** reads `ColophonChart` (landed, NX3) and needs a definition; not
  shot.
- **G5 · the slanted strip** has `transform` and its bounds; not shot. **G6 · the spine** is
  stated by the composer for a Japanese title; the atelier plate does not carry it yet.
- **G7 · the mask edge**: the atelier's cut-out prints at the u2netp mask's honest hold (256 px)
  and its 8 px cells are visible at 100 %. ML1's matte offer (`PictureFacts.cutout`) prints at
  its own hold; the cover-A specimen is the one that uses it (not shot).
- **G8 · performance and print**: the phone paint budget (`art` row `paint.filter_budget_ms`)
  and the PDF survival check are designed in the amendment, not measured.

## What a designer can do today

Add a `shape` with a path, a circle, an arc or a polygon; clip any picture by a shape, by its
subject mask (at the mask's stated hold) or by a matte's cut-out; stack any drawing by `z`,
alpha it, overprint it (`multiply`), tone it by two inks or a screen; outline type, set it
vertical; and name an effect recipe that combines the shipped steps. Every one of these is a
style row. The register above says which of them has been printed for a person to judge.
