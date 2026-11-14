> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# The printed page: columns, hierarchy and media panels

> Source of truth for: the page shape (columns, hierarchy, media panels). The
> enforced, machine-checkable statement is `docs/page-contract.md`; this
> document is the design record behind it. For the owner-aligned visual
> direction for future editions, see [Editorial direction](archive/editorial-direction.md).
> That direction does not change this document's implemented contract.

**Status:** implemented by TASK-DK0038 and the tasks after it.
**Scope:** newly composed editions. Old editions keep their frozen contract.
**Supersedes:** `docs/archive/uncropped-paper-design.md` (small uncropped previews) and
the preview policy in ADR-0016. The block-index and measurement fixes in that
design and ADR still stand.
**Revised since:** the floated cut is gone (ADR-0021 — a picture spans the
measure or prints at its own size, and a part prints as runs); the foot margin
is 10 mm (ADR-0019 era), not 14 mm; the plate crops (`object-cover`) instead of
containing. Rules 4, 5 and 6 below are corrected inline to say so.

**Revised November 2026, by the owner:** rules 5, 6 and 11 now allow an edition
one loud page and require a close to close. The owner approved the change in
session, without a separate ADR, because the work it unblocks lives in the
workbench first. The *implemented* contract has not changed:
`docs/page-contract.md` still describes the frozen page, and it follows when the
page model is ported (a later task, with an ADR and a composer version). Until
then a benchmark page may use these freedoms; a published edition may not.

## Intent

The reader is a newspaper. Today a page is a vertical run of full-width article
text with a small picture: it reads as a list of posts, not as a paper. The
failure is visible on a fresh account's first edition — text crossing the next
headline, and photos too small to be worth printing.

A newspaper page has a **shape**: one thing leads, the rest support it, text is
set in columns narrow enough to read, and pictures are big enough to look at.
The page also has departments: some of what a paper carries is not an article at
all. Video and audio need a place where a reader can find them together, not
sprinkled through somebody else's story.

Design study: `docs/mockups/reader/newspaper-front-page.html` (A1 and A2 at the real
frozen A4 box, zero overflow in Chromium).

## Evidence

- Real reader screenshot (fresh account, edition No. 1): full-width body text,
  a headline printed through an earlier story's paragraph, a photo cut by its
  cell, and a large empty band under the masthead.
- `frontend/src/lib/reader/PlacedSheet.svelte` draws one placement per grid
  cell and the composer measures text lines only, so nothing in the current
  contract can reserve a multi-column story, a floated cut, or a photo large
  enough to carry a page.
- `docs/composer-design.md` §5 already asks for hierarchy ("the top block on the
  page should be the largest") but the solver's block shapes are 12/8+4/6/4
  spans of *full-width* text, and `docs/layout-and-rendering.md` §4 sketches
  Watch and Listen sections that no renderer implements.
- Plugin work planned next: YouTube and Spotify sources. Without a grouped
  destination, their items would become cards inside unrelated articles.

## The page model

A page is a **12-column grid of measured blocks**. A band holds blocks side by
side; a block that continues onto another page takes the full width there, and
never the band another block still needs on the page it leaves. A section that
ends a sheet short shares that sheet with the next section, which starts below it
under a two-row department label (ADR-0018).

Three block families:

1. **Story** — headline, deck, byline, and body text set in 2 columns. A story
   may carry a lead plate (a picture spanning its columns), pictures that break
   the text across the measure, and a pull-quote that interrupts all its
   columns.
2. **Rail** — a narrow block of short items beside a story: briefs, a weather
   line, a "what's inside" pointer. Each item is atomic and prints one headline
   plus a line or two of type. On the front page the rail stands in the
   four columns to the right of the lead.
3. **Panel** — a titled group of one media kind, drawn as a single unit:
   header (`WATCH · 3 of 5`), a row of picture tiles, a footer. A tile is a
   picture plus its duration; a panel carries no per-item text on the page.

The front page of a paper puts a **story** beside a **rail** and, when the
edition has media, a compact picture strip that points inside. An inside page
can give a **panel** the width it needs. The same panel block serves both: the
composer picks the density it can afford on that page.

A story's **continuation takes the full page width**, even when its first part
sits in a narrower arrangement. The page it lands on is the story's alone, so
the extra width costs nothing; it gives the measure a full-width picture needs
to break the text without narrowing what is left. A story continued at an
eight-column span has no room for that.

## The type a block prints

A block's role decides its type, and the composer measures exactly that
(docs/mockups/reader/newspaper-front-page.html is the reference):

| Role | Headline | Furniture | Where it comes from |
|---|---|---|---|
| `lead` | 38px on 1.04 | kicker, deck at 17px/1.34, byline | the item that opens the paper, or a block authored `style: lead` |
| `story` | 22px on 1.12 | deck, byline | any other wide story |
| `brief` | 17px on 1.2 | none | a rail entry, or a block authored `style: brief` |
| `rail` | 17px on 1.2 | none | a rail block |

An authored `style` on a layout block wins. Otherwise the opening item of the
paper is the lead, a block of four columns or fewer is a brief, and the rest are
stories. The composer (`role_of`) and the page (`roleOf`) apply the same rule, so
a headline's size — and therefore the rows it costs — cannot disagree.

## Rules

1. **Measure in columns.** A story block declares a text column count and a
   column width derived from its span. Every height calculation uses that width,
   so the composer and the browser agree about line count.
2. **Set type in the measured face.** The composer reads committed metric tables
   for `source-serif-4` at weights 400 and 700 (and `inter` at 400). The page
   prints body copy and headlines in that face at those weights, with the frozen
   size and leading. A fallback to a system serif draws a different number of
   lines than the composer reserved, which is how both clipping and foot-of-page
   filler start; the browser proof asserts the face loads and the computed family
   is the measured one.
3. **One measured contract.** The composer reserves, in the same units it
   stores, the height of the headline, byline, deck, every body block, every
   picture (a fixed box with a real aspect ratio), the caption, the pull-quote,
   the float clearance beside a cut, and the jump line. A block that would cross
   its cell is not placed; the story continues on the next page instead.
4. **Charge what prints, where it prints, and say what it could not print.**
   Measurement follows the renderer:
   - the jump line exists only when a story actually continues, so the solver
     charges it when a part splits and charges nothing for a story that fits;
   - a spanning picture ends the text run above it: the composer charges each
     text run as `ceil(lines / columns)` and the picture as its box, which is
     exact because no spanning element sits inside a multi-column flow
     (ADR-0021; the earlier floated cut is gone);
   - a heading is measured in the bold headline face, a pull-quote at the 16px
     it is set in, and a list at the measure left by its hanging indent.
   A page whose foot cannot be filled — because the next block needs more rows than
   are free — may end short and must record why
   (`{kind: page, code: short-for-material}`). A page that ends short while a
   remaining block *would* have fitted is a composer defect, not a quiet page.
   See [ADR-0064](adr/0064-a-page-may-end-short-and-a-voice-is-judged-by-its-reasons.md).
### The calibration contract

A row count is a prediction. The drawn page is the measurement. When the two
disagree, a measured page may constrain the model **for the conditions under
which it was measured** — the corpus, the item, the span, the type step, the
block range, and whether the region prints a picture. It never constrains
anything else.

Three rules keep that honest:

- A measurement is evidence, not law. A region measure that clips is refused,
  because it says nothing about what the region needs.
- Rows are adopted **upward**: a region that drew 4.4 rows reserves 5. Rounding
  down is how a measured table buys its neatness with a clip.
- An adoption is kept only if the re-drawn plan clips no more than the plan it
  replaced, and the edition records which round it kept
  (`{kind: edition, code: calibrated, params: {rounds, clips, adopted}}`).

A table that would reserve less than the page needs is not adopted at all. Air
that the model over-reserves is a charge defect to fix in the model, not a
number to launder through a measurement of the wrong conditions.

5. **A picture spends rows, and the page holds the budget.** A lead plate spans
   the story at the frozen 3:2 box, cropped. A body picture spans the measure and
   breaks the text. Its default budget is 14 rows. A picture that is the page's
   one gesture may spend up to half the sheet, and the page says so with
   `{kind: page, code: picture-lead, params: {rows}}`; an edition carries at most
   one such page. A divider (aspect ≥ 6:1) prints as a thin line of one row; a
   small picture (≤ 300 px wide) prints at its own size, never upscaled. The
   composer charges the rows the picture draws — the box is the charge and the
   picture is cropped into it — so nothing overflows and a tall hero is legal.
6. **A page has an edge.** The foot rule prints in the bottom margin — it costs no
   grid row — and the bottom margin is 10 mm against the head's 18 mm, so a page
   whose type ends a row or two short reads as a newspaper page, not a gap. A page
   may end short when its material cannot fill it (rule 4). The last page of an
   edition is a **close**, and a close must close: it spends what the edition has
   left (a wider measure, the last picture, a numbered end mark, a quiet
   single-column page) or records `{kind: page, code: close-short,
   params: {rows_free, why}}`. A close that neither spends nor explains is a
   composer defect, not a quiet page. The fill number stays reported rather than
   gated (ADR-0064).
7. **Divisions are drawn, not implied.** A rail stands behind a rule and its
   entries are separated by hairlines; a subhead carries a row of clearance; the
   lead's opening paragraph takes a drop cap. Each rule is drawn outside the
   measured box, so decoration never changes a line count.
8. **Panels group media.** A panel holds items of one kind (`video`, `audio`), up
   to a per-block `max`, and its header states how many items it prints (`3
   items`). Tiles show the picture and the duration only. The item is opened from
   the tile; its title, source and play affordance live in the article view, so a
   plugin's content cannot clutter the page.
9. **Panels do not split mid-tile.** A panel that does not fit moves whole to the
   next page of its section, or sheds its last tile. It repeats its header when
   it continues.
10. **A tile is one item.** No item appears twice in one edition; a panel and a
   story cannot both hold the same item.
11. **Hierarchy is measurable, and an edition may take one risk.** A page with a
   story must place its largest block first, and the rail or panel may not
   out-rank the lead on the same page. One page per edition may invert that
   order — a picture, a colour field, a single line across the sheet — and must
   say so with `{kind: page, code: turn, params: {gesture, why}}`. Its neighbours
   are quieter: no page adjacent to a turn may carry a second loud event. One
   turn, or none.
12. **Reading order is DOM order is page order**, including panels and rails.
    Without JavaScript the page prints as a vertical stack in that order.
13. **No clipping, ever.** If the renderer and the composer disagree, the page is
    wrong and the edition is not published that way; a fixed cell never hides
    content.

## Compatibility

`editions.composer_version` already distinguishes the text-only contract from
the structured-block contract. Add the next version for the columnar page. Old
editions render with their old contract, unchanged; corrections publish as new
editions. The edition detail API keeps exposing `composer_version`, and the
generated client stays pinned.

## Non-goals

- No source-text rewriting, promotional-block removal, or summarisation. That is
  an ingestion concern with its own design.
- No live embeds, autoplaying media, or third-party players on the page. A panel
  tile is a picture with a destination.
- No drag-and-drop, free-form positioning, or user-chosen column counts.
- No new plugin API. Video and audio arrive as item types through the existing
  open envelope.

## Proof

- Unit: a story measured at 2 columns and at 3 columns yields different line
  counts; a spanning picture costs its box and ends the run above it; a divider
  costs one row; a panel with `max: 3` of 5 items renders 3 tiles and a header
  that says `3 of 5`.
- Composition: no placement crosses its cell; every part covers its block range
  exactly once; a panel that does not fit appears whole on the next page.
- Front page: the lead prints a 38px headline with its deck and byline, and a
  rail entry stands beside it in the same band; both are asserted in Chromium on
  the composed fixture, not on hand-placed cells.
- Browser: at the frozen A4 box, assert for every page that no block's rect
  leaves its cell, every figure draws the rows the composer charged, and the
  page's lowest block sits inside the bottom margin. Run it on a freshly
  composed edition with a lead plate, a spanning picture, a rail and two
  panels — not on a hand-written fixture.
- Calibration: on that same composed edition, measure each placed part's used
  rows against the rows the composer reserved. A part may not overflow its cell
  and may not leave more than a few rows empty at its foot; the first catches a
  face or type-size drift, the second catches a block cost that no longer matches
  what CSS draws. The proof also asserts the page computes to the measured face,
  size and leading, so a silent fallback fails the run instead of quietly
  changing every line count.
- Visual: compare against `docs/mockups/reader/newspaper-front-page.html` at desktop and
  phone widths, and confirm the print stylesheet keeps the column structure.

## Builder discretion

Exact column counts per span, the tile grid inside a panel, the panel `max`
default, caption limits, and the bottom-strip filler are implementation choices
that must satisfy the proof above. The mockup is a reference for proportion, not
a pixel contract.
