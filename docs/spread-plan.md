# The Spread plan: a generator you can tune without rebuilding

**Status:** design note plus a working workbench generator
(`scripts/composition_workbench/plan.py`). It renders studio pages; it does not change the
reader, the page contract, or a setting. Moving it into the reader is a port that needs an
ADR for the page model.

**Decision this note follows.** The owner chose the Spread direction and deferred a cover
page. The Spread is the voice; the generator below is how that voice becomes many pages.

## The problem with a hand-built page

The four visions are hand-set. That is right for judging a look and wrong for a paper: every
new edition, every story shape and every phone screen would need a new page. The generator
exists so that **one vocabulary** produces pages for whatever material arrives, and so that
changing a type size, a colour, a page size or a rule is an edit in one place.

## Three layers, one contract

```
material ──► planner ──► plan (JSON) ──► renderer ──► sheets
                │                          │
                │ roles, moves, reasons     └─ format: size, margin, type scale
                └─ never pixels
```

**The plan is the contract.** A plan is data: the edition, the voice, the format name, and a
list of pages. Each page names its kind (`opening`, `continuation`, `plates`, `remainder`,
`close`), the item it prints, the moves with *relative* parameters, and the structured
reasons it exists.

```json
{
  "voice": "spread",
  "format": "a4",
  "pages": [
    {
      "folio": "1",
      "page": "opening",
      "item_id": "f27af20a-…",
      "moves": [
        {"kind": "plate",    "params": {"cap": 1.0}},
        {"kind": "display",  "params": {"scale": 1.0}},
        {"kind": "columns",  "params": {"start": 0, "count": 4}}
      ],
      "reasons": [
        {"kind": "page", "code": "opening-longest-read", "params": {"blocks": 55}},
        {"kind": "move", "code": "plate-full-measure", "params": {"pictures": 10}}
      ]
    }
  ]
}
```

Nothing in a plan is a pixel. `scale: 1.0` means "the format's display size"; `count: 4`
means "four text blocks". The same plan resolves to A4, a pocket page, or a phone screen, and
the fit pass decides how much text each of those can hold.

**The format owns pixels.** `Format` is the only place absolute numbers live: width, height,
margin, body size, column rules, and the ratios that derive the display size, the field size
and the plate cap from the sheet. A new page shape is a new `Format` instance, not a new
renderer:

```python
FORMATS = {
    "a4":     Format("a4", 794, 1123, 40),
    "pocket": Format("pocket", 560, 794, 28, base_pt=13, max_columns=2),
    "phone":  Format("phone", 390, 844, 18, base_pt=16, max_columns=1),
}
```

**The voice is data too.** `Format.css_vars()` prints the whole type scale as CSS custom
properties; the page CSS reads them. Changing the Spread's display size is one ratio, and it
changes every page in every format at once.

## Moves: the vocabulary, with fitness

A move is a small object: a fitness condition, a renderer, and a relative cost.

| move | admitted when | what it prints |
|---|---|---|
| `plate` | the story has an eligible landscape picture | one picture at full measure, own caption and alt |
| `display` | always | the story's own title, broken on word boundaries |
| `columns` | at least one text block remains | a measured reading block, 1–3 columns |
| `turn` | the story has at least 180 words | one sentence from *this* story as a colour field |
| `strip` | at least two eligible pictures | a row at one height, natural widths |
| `remainder` | an edition has more than one story | the contents page |

Fitness is about **capability, not importance**: an aspect ratio says a picture *can* fill a
measure, not that it *should*. The planner still chooses, and records why.

## The planner: editorial decisions, recorded

The planner assigns roles before it draws anything: the opening is the longest read that
carries a landscape picture; the plates page is the most-pictured story; the close is the
quietest story; the remainder is what did not lead. Each choice produces a reason with
parameters, so a page can be explained later without asking the code.

The planner never borrows across items. One page, one item: its title, its body, its
pictures, its captions, its quotation.

## The fit pass: measure, trim, repeat

`fit()` renders the plan, measures every sheet in the browser (the same pass
`measure-study.mjs` runs), and trims the pages that overrun by removing text blocks from
their columns. It repeats until every sheet is clean or the rounds run out; a page it cannot
fit is reported, never clipped.

This is the only part that needs a browser, and it is deliberately separate: the plan and the
renderer have no opinion about how much fits.

## Tuning: where to change what

| you want to change | edit |
|---|---|
| a type size, leading, colour, margin | `Format` (ratios and colours) |
| the page size or a new format | one `Format` entry in `FORMATS` |
| what a page kind prints | the planner's `PagePlan` for that kind |
| what a gesture can do | one move's renderer in `MOVES` |
| when a gesture is allowed | one move's `fits` |
| how much fits | `fit()`'s trim policy |
| the paper's sequence | `plan_edition()`'s role rules |

None of these require touching the others, and none requires a new engine.

## Evidence that it is flexible

The same planner, on three material shapes and three formats, all measured clean:

- **frozen ten-story corpus** — opening with a plate, continuation with a turn, plates page,
  contents, close.
- **quiet fixture** (one story, no pictures) — no plate, no strip, no turn; the pages that
  remain are text and a contents page. `docs/procedural-curation.md` explains why air is the
  fallback rather than a designed empty page.
- **digest fixture** (list-heavy newsletters) — the planner prefers the contents page and
  short reading blocks, because that is what the material supports.

Each of those was rendered at **A4, pocket and phone**, from the same plan JSON.

## Porting to the reader

The plan is the seam. The reader needs:

1. **A plan type** in the backend or the reader's own model, matching the JSON above.
2. **One component per move** (`Plate`, `Display`, `Columns`, `Turn`, `Strip`, `Remainder`),
   each reading the format's CSS variables. The workbench's HTML is the reference, not the
   product.
3. **The same measurement rule**: a page's blocks are measured in rows, and the fit pass runs
   at composition time, not in the browser at read time.

What this does **not** settle, and needs the owner's approval before code:

- the page model, since a reader page today is a 12-column grid of measured blocks and this
  plan prints stories in one measure;
- whether the format is fixed per device or resolved from the viewport;
- where the plan is stored (with the edition, so an archived edition keeps its appearance).

Those are exactly the `spec`/`gated` seams in `docs/extension-seams.md`; the ADR comes before
the port, not after.
