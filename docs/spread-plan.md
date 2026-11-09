# The Spread: intent, composition, ledger

**Status:** design note plus a working workbench generator
(`scripts/composition_workbench/plan.py`). It renders studio editions; it does not change the
reader, the page contract, or a setting. Moving it into the reader crosses the page-model seam
and needs an accepted ADR **before** the port, not after it.

**Decision this note follows.** The owner chose the Spread direction and deferred a cover
page. The Spread is the voice; the generator below is how that voice becomes a whole edition
at any page size.

## What changed from the first generator

The first version planned five pages and trimmed text until they fit. It looked like a paper
and was not one: the phone plan printed blocks 0–1 and then started again at block 4, and a
"clean fit" said nothing about the two blocks that vanished. A page budget is not a
composition.

Three claims in that version were too strong, and this note retracts them:

- *"One plan at every format."* Half true. The intent is shared; the composition is not.
- *"Changing one row never affects another."* False. Type size, measure, content ranges and
  pagination interact. A `Format` change re-runs the whole fit pass.
- *"This will not need a new engine."* True of the generator, unproven for the reader, where
  the page model is the open question.

## Three layers and a proof

```
material ──► intent ──► composition ──► sheets
               │            │
               │            └── format: sheet, margin, type scale, capacity
               └── order, gestures, reasons     └── ledger: every block, every picture
```

**1. The intent is format-free.** `intent_for()` chooses:

- the story order,
- which story opens (the longest read that carries a landscape picture),
- which story carries the strip (the story with the most pictures — measured, so
  `strip-on-most-pictured` cannot be false),
- which story carries the colour field (the longest read that has a quotation),

and records a structured reason `{kind, code, params}` for each. The intent contains no page
break, no block range and no pixel.

**2. The composition belongs to a format.** `resolve()` turns the intent plus a format into
pages: contents pages, an opening page for each story, continuation pages until that story's
last block prints. `caps` is a capacity, never a cut — lowering it moves blocks to a new page.

**3. The ledger is the content claim.** Every text block of every story must print exactly
once, in order. Pictures report where they printed and where they did not, with a code. A
composition that loses or repeats material **raises** in `resolve()`; the check is not a test
that might be skipped.

```json
{"item": "f27af20a-…", "blocks_total": 55, "blocks_printed": 55, "printed_order": true,
 "folios": ["2", "3", "4", "5", "6", "7", "8"],
 "pictures_total": 10, "pictures_printed": 1,
 "pictures_unprinted": [{"picture": 2, "code": "prints-where-it-earns-the-page"}]}
```

## The fit pass: measure, shrink one page, grow into the space

`fit()` renders the edition, measures every sheet in the browser (the rig that
`measure-study.mjs` runs), then:

1. **shrinks the page that overran**, at that page only. Three tight pages must not turn the
   whole edition into one paragraph per sheet — that is what a global cap did.
2. **steps a picture down** before it takes text off the page: the gesture survives, at a size
   the sheet can carry. A plate whose fitness test failed counts as no picture, so its page
   is trimmed as text.
3. **grows a page that fits**, one block at a time, and keeps the last composition that
   measured clean. This is what stops a page from ending half empty because the first guess
   was one too small.
4. **writes the exact edition it returns** and measures that file, so the report and the plan
   JSON describe the same pages.

The measurement covers more than the sheet edge:

| check | what it establishes |
|---|---|
| `belowBoundary`, `overflowPx` | nothing leaves the sheet |
| `overlapsFoot` | nothing sits on the foot rule, which is *inside* the sheet |
| `multicolOverflow` | a column box is not clipping its own text |
| `picturesCroppedByLayout` | the picture's visible box matches its natural ratio |
| `picturesUnloaded` | the picture actually loaded (a broken image has no natural size) |
| `picturesWithoutAlt` | every content picture carries alt text |

It does **not** establish that the alt text describes the picture, and it does not establish
completeness. Completeness is the ledger's job, and zero overflow says nothing about it.

## What the composition promises today

On the frozen ten-story corpus (338 text blocks, 10 stories), both editions resolve with a
complete ledger — every block once, in order:

| format | pages | pictures printed | sheets over |
|---|---|---|---|
| A4 (794 × 1123) | 48 | 11 | 0 |
| phone (390 × 844) | 94 | 11 | 0 |

The same story has the same blocks at both sizes, on more pages on the phone. The strip goes
to the story with 14 pictures, not the first story with two. Eleven of 73 pictures print: one
per story, two on the strip story. The ledger names the other 62 with a code rather than
implying they printed.

## What it does not promise yet

Ordered by what blocks a reader port:

1. **No mid-block split.** A paragraph is the smallest unit, so a story can end with a page
   holding one short block. Splitting at a sentence boundary is the fix; it changes the
   accounting from blocks to atoms and is not done.
2. **Pictures print where they earn the page.** One per story, two on the strip story. The
   ledger lists the rest with a code rather than pretending they printed.
3. **The reader contract is untouched.** A reader page today is a 12-column grid of measured
   blocks; the Spread prints a story in one measure with its own plate. Nobody has yet
   rendered one Spread page through the reader's model to find out which gestures it can
   carry.
4. **The archived appearance is not frozen in the JSON.** Rendering still depends on source
   material, image files, fonts and CSS that the plan references but does not contain.

## Next step, in order

1. **Compare one Spread page with the reader grid.** Take the A4 opening page and the current
   story page for the same item. Name each gesture the reader cannot express (full-measure
   plate above a three-column measure; the colour field; the contents row with a page number),
   and show the specific page, not an argument.
2. **Then the ADR for the page model**, before any reader code.
3. Then plan storage with the edition, format resolution per device, and the fit pass at
   composition time rather than read time.

Workbench experiments continue without any of that. The workbench is evidence, not a port.

## Tuning: where to change what

| you want to change | edit |
|---|---|
| a type size, leading, colour, margin | `Format` (ratios and colours) |
| the page size or a new format | one `Format` entry in `FORMATS` |
| how much a reading page holds first | `caps_for()` |
| what a page prints | `paginate()` / `render_page()` |
| what a gesture can do | one move's renderer in `MOVES` |
| when a gesture is allowed | one move's `fits` |
| the paper's sequence and gestures | `intent_for()` |
| how much fits | `fit()`'s shrink/grow policy |
