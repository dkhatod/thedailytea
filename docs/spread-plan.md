> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# The Spread: intent, composition, ledger, provenance

**Status:** design note plus a working workbench generator
(`scripts/composition_workbench/plan_*.py`). It renders studio editions; it does not change
the reader, the page contract, or a setting. Moving it into the reader crosses the page-model
seam and needs an accepted ADR **before** the port, not after it.

**Decision this note follows.** The owner chose the Spread direction and deferred a cover
page. The Spread is the voice; the generator is how that voice becomes a whole edition at any
page size.

## What the first generator got wrong

It planned five pages and trimmed text until they fit. It looked like a paper and was not
one: a phone plan printed blocks 0–1 and then started again at block 4, and "clean fit" said
nothing about the two blocks that vanished. A page budget is not a composition.

Three claims from that version are retracted:

- *"One plan at every format."* Half true. The intent is shared; the composition is not.
- *"Changing one row never affects another."* False. Type size, measure, content ranges and
  pagination interact; a `Format` change re-runs the whole fit pass.
- *"This will not need a new engine."* True of the generator, unproven for the reader, where
  the page model is the open question.

A second review found four ways the *proof* was still wrong even after pagination worked.
They are fixed, and each has a regression test:

| defect | fix |
|---|---|
| the hash covered pages and ranges but not the moves or the format, so a display scale could change the page without the hash moving | the hash is computed over a **versioned payload** (`COMPOSITION_SCHEMA`) that includes the format's full geometry and every move with its parameters |
| the intent could name a colour field on a story with no block the field can print | the candidate is chosen from **fieldable material**, and `placed` records whether composition actually drew the gesture |
| the gallery's phone ranges drifted one page from the artifact | the table is **generated from the artifacts** (`plan_gallery.py`) and refuses a folio the edition does not have |
| a report with the right row count but the wrong folios was accepted, and `unmeasured` read as clean | the guard matches **exact folios, unique**, and status is one of `clean` / `lossy` / `unresolved` / `unmeasured`; the artifact also carries a digest of the rendered file |
| the colour field truncated a 911-character block, then the ledger certified the whole block as printed | the field prints a **whole block or nothing**; the paginator moves the page break to a block that fits the field in full |
| `printed_order` was calculated but not enforced, and the render pass sorted the evidence | `Ledger.complete` requires order; `printed` keeps **emission order** |
| two source pictures sharing a URL were counted as two printed occurrences | pictures are tracked by **occurrence index**, and a repeated identity (the same asset behind a resize prefix) is recognised via `image_identity()`; a repeated picture prints once and the ledger reports the rest |
| at the fit-round limit the report could describe a different file than the one returned | the final revision is **rendered and measured again** before it is returned, and the artifact carries `unresolved` |

## Four modules and a proof

| module | responsibility |
|---|---|
| `plan_format.py` | `Format` and `FORMATS`: the only absolute pixels |
| `plan_moves.py` | material (`blocks_of`, `profile`) and the gestures (`MOVES`) |
| `plan_render.py` | draw a page; record what it emitted, in emission order |
| `plan_compose.py` | intent, pagination, ledger; `resolve()` refuses a bad composition |
| `plan_fit.py` | measure sheets, adjust capacity per page |
| `plan.py` | CLI, re-exports, provenance |

The split is not cosmetic: composition/accounting, rendering, and measurement fail for
different reasons and change at different rates. `plan.py` was 1,191 lines before the split.

## The three layers

```
material ──► intent ──► composition ──► sheets
               │            │
               │            └── format: sheet, margin, type scale, capacity
               └── order, gestures, reasons     └── ledger: every block, every picture
```

**The intent is format-free.** `intent_for()` chooses the story order, the story that opens,
the story that carries the strip (the most-pictured one, measured), the story that carries the
colour field (the longest read), and records `{kind, code, params}` for each.

**The composition belongs to a format.** `paginate()` consumes every block in order and opens
continuation pages until a story is exhausted. `caps` is a capacity, never a cut.

**The ledger is the content claim.** Every text block prints exactly once, **in emission
order**; every picture is reported where it printed and where it did not. `resolve()` raises
otherwise. It is not a test that can be skipped.

## What "a whole block" means for the colour field

A field is a poster page: it sets one block large, on colour. It used to quote roughly 180
characters and drop the rest, while the block was excluded from the columns and recorded as
printed. That is the exact failure a ledger exists to catch, and the ledger missed it because
it recorded that a move emitted *something*.

Now the field admits a block only if it can print it whole (`FIELD_LIMIT`), and the paginator
moves a page break so that such a block starts a page. If a story has no block the field can
print in full, there is no field. The trade-off is real: a story of very long paragraphs gets
no colour field, and the intent records no gesture rather than a half-printed one.

## The fit pass: measure, shrink one page, grow into the space

1. **shrink the page that overran**, at that page only;
2. **step a picture down** before taking text off the page (a plate whose fitness test failed
   counts as no picture);
3. **grow a page that fits**, one block at a time, keeping the last composition that measured
   clean;
4. **measure the exact edition it returns**, including after the last round.

| check | what it establishes |
|---|---|
| `belowBoundary`, `overflowPx` | nothing leaves the sheet |
| `overlapsFoot` | nothing sits on the foot rule, which is *inside* the sheet |
| `multicolOverflow` | a column box is not clipping its own text |
| `picturesCroppedByLayout` | the picture's visible box matches its natural ratio |
| `picturesUnloaded` | the picture actually loaded |
| `picturesWithoutAlt` | every content picture carries alt text |

It does not establish that the alt text describes the picture, and it does not establish
completeness. Completeness is the ledger's job.

## Provenance: the production seam, and its limit

An archived edition needs to reproduce the page a reader saw. A plan alone cannot: it
references material, image files, fonts and CSS that it does not contain. The smallest honest
step is `provenance` in the artifact:

```json
"provenance": {
  "edition_hash": "5ba2868aac6f…",
  "stories": {"f27af20a-…": "4c1f…"}
}
```

The hash covers the intent, the **format's full geometry and type scale**, the composition
(page breaks, printed ranges, picture occurrences) and **every move with its parameters**, plus
a digest of the material each story was composed from. A display scale, a plate cap or a margin
change moves the hash, because each of them changes the page. Two resolves of the
same material hash equal; a changed block, a moved page break or a different format changes
the hash. That makes an edition *identifiable*, which is the precondition for reproducing it.

The artifact also carries `status` (`clean`, `lossy`, `unresolved`, `unmeasured`) and a
`measured_digest` — the sha256 of the rendered file that was measured. `unmeasured` is its own
state: an empty report is never read as a clean fit. `lossy` means the edition is
complete by its own rules but the material contained something it did not print — an
omitted picture, for instance — and the omission is named in the ledger with its reason.

It is still not a self-contained edition. Missing for production:

- **asset pinning** — the image bytes and dimensions, not just URLs;
- **font and CSS versioning** — the look is a stylesheet, and the stylesheet can change;
- **storage** — the artifact belongs with the edition, not in a review folder;
- **format resolution** — fixed per device or derived from the viewport;
- **the reader page model** — see below.

## What the composition promises today

Frozen ten-story corpus: 338 text blocks, 10 stories. Both editions resolve with a complete
ledger, measured clean:

| format | pages | pictures printed | sheets over | edition hash |
|---|---|---|---|---|
| A4 (794 × 1123) | 50 | 11 | 0 | `5ba2868aac6f…` |
| phone (390 × 844) | 95 | 11 | 0 | `5363f952a51e…` |

The same story has the same blocks at both sizes, on more pages on the phone. Eleven of 73
pictures print: one per story, two on the strip story. The ledger names the other 62 with a
code. That code is an inventory label, **not** evidence that each picture failed to earn its
place — whether a picture should print is an editorial decision the generator does not make.

## Sequence: three placements, generated

`--contents front | back | none`. On the frozen corpus:

| sequence | A4 | phone |
|---|---|---|
| contents first | 50 | 95 |
| lead first, index at the back | 50 | 95 |
| no contents | 49 | 94 |

The recommendation in the review — lead first — does not have to cost discoverability: with
`back`, page one is the lead and page N is the index, the same list at a place the reader can
reach. A front-page rail ("Inside") is the next option and belongs with the settings work, not
before it.

## Replacing the composition engine

The reader's composer today is contract-driven: a page is a 12-column grid, a `Section` carries
a page budget, `candidates()` proposes layouts, `check()` enforces six bounds, `score()` picks a
winner. The Spread workbench is a different page model — one measure, plates, a colour field —
but the same four questions. The replacement should keep the contract as the arbiter and
generalise around it:

```
material ──► intent ──► assembly ──► proof
              │           │           │
              │           │           └── ledger (blocks, pictures, order)
              │           │               measurement (sheet, foot, columns, pictures)
              │           │               provenance (hash of the resolved composition)
              │           └── style pack (measure, grid, plate, field) + contract
              └── sections, budgets, gestures, reasons
```

- **Intent** is what the reader gets: sections, their order, their budget in stories or pages,
  and the gestures allowed. This is what a settings page writes.
- **Style pack** is how a section is drawn: the Spread (one measure, plate, field), the grid
  (12 columns of spans), briefs (a list of pointers). A pack is data, so a new look is not a
  new engine.
- **Contract** stays the arbiter. Whatever a pack proposes, `check()` decides. That is what lets
  one engine serve both the newspaper grid and the poster page.
- **Proof** is shared and non-optional: a composition that loses a block, repeats one, prints a
  truncated one, or cannot be measured against the file it returned, fails.

That ordering matters for replacing the current engine: the ledger, the measurement and the
provenance are engine-independent and can land first; the style pack is a seam that needs an
ADR; the settings page is a surface over `intent`.

## Paper settings: a recipe over the intent

A reader adjusts a **recipe**, never a pixel. The recipe is the smallest set of choices that
changes what the paper is:

| knob | one sentence | what the composer does |
|---|---|---|
| preset | which paper this is | `spread`, `digest`, `briefs-forward`; a preset is just a starting recipe |
| lead stories | how many stories open with a display and a plate | the first N of the intent order |
| briefs | how many stories are teased on a briefs page | pointers with the page their full text starts on; `0` removes the section |
| pictures | which stories carry a picture | `one-per-story`, `lead-only`, `none`; the material still decides whether one can fill a measure |
| voice | how the page is drawn | the style-pack seam: one pack today |
| long articles | an article past this many words is held, not printed | default 6,000; held with the code `too-long-for-paper` |
| source share | pages one source may take | a source past its share keeps its place as a pointer, code `source-page-limit` |
| page budget | a ceiling on reading pages | past it, stories are held on one "rest of the paper" list, code `paper-budget` |

Held is not dropped. Every held item prints on the rest list with its title, its block count
and the code that says why, and the ledger counts its blocks as `blocks_summarised`. A story
is never summarised without being a reference or a held pointer; the ledger refuses that.

Both a preset and a hand-tuned paper write the same `Intent`, so they share one composer, one
ledger and one measurement. A budget the material cannot meet is a **structured reason**
(`briefs-underfilled` with `asked` and `got`), which is what a settings page shows instead of a
control that silently does nothing.

The four decisions this slice encodes, agreed with the owner: presets plus five knobs; fixed
section kinds with a budget; the composer trims to the material and explains; briefs use the
grid two-up while stories keep one measure.

A brief is a pointer, not a second printing: it carries the story's title, its own deck and its
page number, and prints no story block, so the ledger stays a claim about the stories. Pointers
are computed from the folios **after** the section is inserted, which is why they cannot drift.

Not built yet, and deliberately: a drag-and-drop placement editor, per-section appearance
beyond the voice, and teasers that pick a sentence instead of the story's own deck. Each is a
new seam; the first needs the owner's answer on how much of the grid a reader may rearrange.

## Open, and the owner's to decide

1. **Sequence** — contents first, lead first with the index at the back, lead first plus an
   "Inside" rail, or no contents. All but the rail are generated today.
2. **Paper settings, next three seams** — grid placement, per-section appearance, sentence
   teasers. The first slice (presets, lead, briefs, pictures, voice) is built and measured.
3. **62 unprinted pictures.** A policy question: one picture per story, a gallery page, or
   print-on-earned-space only.
4. **No mid-block split.** A paragraph is the smallest unit, so a story can end with a short
   page. Sentence-level atoms are the fix; it changes the accounting from blocks to atoms and
   is not done.
5. **The reader page model.** A reader page today is a 12-column grid of measured blocks; the
   Spread prints a story in one measure with its own plate. Nobody has rendered one Spread
   page through the reader's model to find out which gestures it can carry.

## Next step, in order

1. **Compare one Spread page with the reader grid.** Take the A4 opening page and the current
   story page for the same item. Name each gesture the reader cannot express, with the page,
   not an argument.
2. **Then the ADR for the page model**, before any reader code.
3. Then asset pinning and plan storage with the edition, and the fit pass at composition time
   rather than read time.

Workbench experiments continue without any of that. The workbench is evidence, not a port.

## Tuning: where to change what

| you want to change | edit |
|---|---|
| a type size, leading, colour, margin | `plan_format.Format` |
| the page size or a new format | one `FORMATS` entry |
| how much a reading page holds first | `plan_format.caps_for()` |
| what a page prints | `plan_compose.paginate()` / `plan_render.render_page()` |
| what a gesture can do | one renderer in `plan_moves.MOVES` |
| when a gesture is allowed | one `fits` in `plan_moves.MOVES` |
| what the field may print | `plan_moves.FIELD_LIMIT` and `fieldable()` |
| the paper's sequence and gestures | `plan_compose.intent_for()` |
| how much fits | `plan_fit.fit()` |
