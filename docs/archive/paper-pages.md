> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# The page vocabulary: blocks, presentations, and what the composer fills

> **Status:** design note, January 2027. Read
> [`paper-north-star.md`](paper-north-star.md) first for the feel, and
> [`archive/workbench-reuse.md`](archive/workbench-reuse.md) for what already exists. `docs/studies/index.html`
> holds the labelled reference set, owner-aligned set first. Records the agreed direction for the page
> layer of the new composer. It does not change `docs/page-contract.md`, which stays
> authoritative for a published page until the new model is ported with an ADR.
> Reviewed with the owner in session; the corrections below are the owner's, not mine.

## The problem this answers

The paper is complete and measured and still reads as mediocre, because the composer
has one page shape: a headline, two or three columns, a rule. A newspaper is not a
column of text with headings in it. It is a **set of page kinds**, chosen for the
material, with **gestures spent deliberately** and **quiet pages between them**.

Two things have to be true before the new composer can be built:

1. A page is a **decision**, not a packing result. Somebody — the reader, or the
   composer — must be able to say *what this page is for*.
2. The reader can already configure sections and page allowances. That control must
   survive, and it must become stronger, not weaker: a **block** is how a reader
   forces something into the paper.

## What a block is

A block is a **promise**. The reader states what it is for; the composer honours it
and composes around it. A block guarantees three things:

- **the section it belongs to**, and that section's lead;
- **what it prints** — the items, in order;
- **how it prints** — the presentation (see below).

A block does not guarantee that it uses the whole sheet. **Space the block does not
spend is the composer's**, and the composer fills it: with the section's next story,
a brief, a figure panel, a photograph, or air that is explained. `pinned-by-owner`
is recorded on the page so the edition can always say what was forced and what was
chosen.

The settings a section exposes, in the reader's words:

| setting | what it controls | example |
|---|---|---|
| section lead | which item opens the section, and at what size | "the longest read leads; if it has a plate, give it a page" |
| pages | how many pages the section may start | "four pages, then the next section" |
| sources | which sources feed it | "only the three newsletters" |
| block sources | which sources the blocks inside may draw on | "briefs may pull from any source; the lead may not" |
| briefs mode | briefs as a section, or a teaser for something later | "briefs after the reading pages, and one teaser on the front" |

## What already exists, and what this adds

The reader's configuration already reaches further than this note first assumed, and
the new layer has to widen it rather than replace it.

| already in the product | where | what this note adds |
|---|---|---|
| section `feed.aliases`, `feed.tags` — which sources and tags feed a section | `docs/composer-extensibility.md` §9 | nothing; the block inherits its section's scope |
| section `pages` (1–24, last may be *as needed*), `window`, `rank`, `empty`, `overflow` | same | a section also names its **lead** and how its **briefs** are used |
| block order, `max` (1–30 items), `look`, `width` (`narrow`/`half`/`wide`/`full`), `height` (`quarter`/`half`/`page`), `allow_archive` | same | blocks keep all of it, and gain **presentation** below |
| block `style` ∈ `lead`, `story`, `brief`, `rail`, `panel` | `backend/app/composition/measure.py` `BLOCK_STYLES` | five presentations become ten, and a kind maps to the ones it can fill |
| block `selection` — the block's own source/tag/media filter | same | unchanged |
| `BlockSpec`/`Block` with span, style, contents rows | `backend/app/composition/arrange.py` | a page object above the block: archetype, gesture budget, remainder |
| the page contract: 12 columns, measured rows, panels, rails, `turn`, `picture-lead`, `close-short` | `docs/page-contract.md`, `docs/paper-page-design.md` | the archetypes are named combinations of these, not new geometry |
| newspaper view, magazine view, the paged reader | `frontend/src/lib/reader/` | unchanged. The reader draws the pages it is given |

So the build is a **widening, not a rewrite**: the same block, with a declared
presentation, composed into a named page, with the leftover sheet filled by the
composer and every forced choice recorded as `pinned-by-owner`.

## Presentation is a property of the block, not of the source kind

The same album can print three ways, and the choice belongs to the page:

| presentation | what it prints | best for |
|---|---|---|
| `plate` | one picture that fills the measure, with a deck | an item that earns the page |
| `cover rack` | 1:1 art, title, one line, in a row of 2–4 | albums, where the art is the argument |
| `title list` | title, author, one line, no art | where the art is weak or the block is dense |
| `thumbnail row` | 16:9 frame, title, channel, duration | video |
| `quote row` | a sentence set in type, with attribution | podcasts, talks, interviews |
| `gallery` | a grid of pictures with captions | photo sets, art, a directory |
| `index` | numbered items, rule-separated, two or three columns | briefs, digests, directories |
| `measure` | text at the reading measure, with drop cap and subheads | essays, papers, long reads |
| `media panel` | one kind grouped: header, tiles, count | "WATCH · 3 of 5" |
| `figure` | one number the item states, set large | anything with a quantity in it |
| `title only` | title, author, one line, no picture | an album when its cover is weak, a paper, a link |

The first five of these ship today as `BLOCK_STYLES` (`lead`, `story`, `brief`, `rail`,
`panel`). The rest are new, and each one states what it needs from the material before
it may be chosen.

A source kind declares which presentations it can support and what each needs
(aspect, a deck, a sentence of 90–190 characters, a quantity). Adding Spotify,
YouTube or a gallery is a **registry entry**, never a composer change. A kind that
cannot fill its chosen presentation is refused with a reason, not printed badly.

## The page archetypes

A page names its archetype and the reason it was earned. Seven, and no more for now:

| archetype | earned by | furniture | refuses |
|---|---|---|---|
| `front` | page one | display lead, deck, byline, measure body, rail of the day's other stories, one figure | two leads; a plate and a field |
| `feature` | a read that deserves a page and a plate that fills the measure | 62px display, plate at 3:2, pull quote | a second story |
| `reading` | a continuation with enough text to hold the measure | 26px head, two columns, one field | a competing head above it |
| `catch-up` | two or more stories in flight, none deserving a page | continuations only, small heads | a story's first part; a field; a plate |
| `briefs` | five or more short items, or a digest | index, department strip, one column of reading | a story with a deck |
| `department` | a block with a media scope | panel header, tiles, count, one line of context | two kinds on one page |
| `close` | the last page | end mark, what was spent, held items with reasons and links | a close that neither spends nor explains |

**Scarcity is the rule that keeps a procedural paper from flattening:** one plate,
one field, one 86px lead per edition; no two gestures adjacent; a quiet page is the
default and needs no reason, a loud page must earn one.

## The look (superseded numbers — see the north star)

**Status:** this section was a study. Its numbers were too small to read comfortably and
are superseded by the reading floor in [`docs/paper-north-star.md`](paper-north-star.md):
**15px body at 1.5, a 10.5px floor for anything a reader reads, 104px display, 52–62
characters a line.** The direction below still holds; the sizes do not.

Quiet broadsheet, ink-led. Cream stock, one oxblood accent, hairlines, no shadows, no
cards, no rounded corners. Colour enters once, on the field page.

| step | size | use |
|---|---|---|
| display | ~~86px~~ → **104px** | the front page's lead |
| display-m | 62px / 1.0 | a feature opener |
| h26 | 26px / 1.1 | a reading page's head |
| h19 | 19px / 1.16 | a second story on a page |
| body | ~~13.5px~~ → **15px / 1.5** | superseded: the north star sets the reading floor |
| brief | 12px / 1.45 | index items |
| caption | ~~9px~~ → **10.5px** | the floor, not a target |

Measured, not asserted: a page whose content exceeds the sheet is **recomposed**, not
clipped. The bench that produced this note enforces that with a browser measurement,
and every sheet reports 0px over the foot.

## What the composer does with a page

1. **Take the blocks first.** A block fixes its items and presentation. The composer
   may not rework its inside.
2. **Fill the remainder.** The next unit of the section, then a brief, then a
   picture, then a figure; air only when the material is spent, and then with a
   reason (`short-for-material`).
3. **Choose the archetype** from what the page ended up carrying, and record why.
4. **Compose the sequence**: one gesture, quiet neighbours, no two pages of the same
   archetype adjacent, the close spends or explains.
5. **Prove it**: ledger complete, every block honored (`pinned-by-owner` in the
   ledger), measured 0px over the foot, no picture repeated, no invented caption,
   deck or figure.

## Non-goals

No free-form drag-and-drop grid, no per-story templates, no invented captions,
standfirsts or figures, no LLM deciding a page, and no change to the reader's modes:
newspaper view, magazine view and the paged reader stay. The reader gains page
designs to draw; it loses nothing.

## Decided by the owner, January 2027

- **Block conflicts.** Two blocks demanding the same sheet: **refuse the later block
  and name both.** The page records `{kind: block, code: block-conflict, params: {kept,
  refused, why}}`. A reader is told which block printed and which did not, rather than
  losing one silently.
- **A gallery's density.** **Three to six pictures on a page, and one of them at twice
  the size of the others.** A page of equal thumbnails is a contact sheet, not a layout:
  the large picture is the page's argument and the small ones are its evidence.
- **The teaser.** A front-page teaser is **not** an edition-level promise the composer
  must keep. Whether the teaser is followed by the item, and whether a cut is recorded,
  belongs to curation — rankers, selection and the section's allowances decide what the
  paper can carry — and the reading of a teaser stays adjustable. The composer's duty is
  narrower and checkable: a teaser names an item that exists in the edition **or**
  records `{kind: page, code: teaser-cut, params: {item, why}}`. It never invents a
  promise the paper cannot print.

## The gesture budget, decided

The owner left the call to the composer, so this is it:

A gesture is a page that spends attention rather than carrying it: a **plate** (a picture
that fills the measure), a **field** (one sentence at 56px), an **86px display** (the front
page only), and a **department strip**.

The budget is **proportional but bounded** and depends on the edition, not on the calendar:

| edition | gestures allowed |
|---|---|
| up to 6 pages | 2 |
| 7–16 pages | 3 |
| 17 pages or more | 4 |

Two gestures never sit adjacent, and a gesture is spent only where the material earns it: a
plate needs a picture at the frozen box, a field needs a sentence the item prints, a display
belongs to the front page and nowhere else. The **spend is frozen with the edition**, so an
archived paper keeps its loud pages even when today's voice would spend them differently.

## The archive, decided

- **Air-fill only.** The archive never displaces today's material. It fills what would
  otherwise print as air.
- **Marked on the page.** A pulled item carries `from the archive` so the reader knows it
  is not today's writing.
- **No hard age limit by default.** Rank by date and by items the reader has never opened;
  a window is a setting the reader may narrow, not a rule the composer imposes.
- **Still a promise when a block asks for it.** `allow_archive` on a block is an explicit
  request, and it is recorded like any other forced choice.
- **It changes what "hollow" means.** A page that ends short is a fault only when the
  archive could have filled it and the reader said no; otherwise the page records
  `short-for-material` with the rows it left free, and that is the honest answer.

## Paper settings are constraints, not suggestions

The reader's settings are the composer's first-class inputs. Each one becomes a
constraint the sequence and the banker must satisfy, and each forced choice is recorded
as `pinned-by-owner`.

| setting (already in the product) | what the composer must do | ledger record |
|---|---|---|
| section `feed.aliases`, `feed.tags` | only pull items from that scope for that section | a section whose scope is empty prints its `empty` sentence, not another source |
| section `pages` (1–24, last may be *as needed*) | the section starts at most that many pages; continuations may exceed it | `{kind: section, code: page-limit, params: {section, pages}}` |
| section order / `blocks` order | the order is fixed; the composer may not reorder a section or a block | — |
| block with items pinned | those items print, in that order, on that page | `{kind: block, code: pinned-by-owner, params: {block, items}}` |
| block with a presentation (`style`) | that presentation is used; if the material cannot fill it, refuse | `{kind: block, code: unmet, params: {style, why}}` |
| block `max`, `width`, `height` | the block's box is bounded by them; the leftover is the composer's | `{kind: page, code: leftover-filled, params: {rows}}` |
| two blocks demanding one sheet | the later block is refused and both are named | `{kind: block, code: block-conflict, params: {kept, refused}}` |
| `allow_archive` | the archive may fill air only, marked, unread first | `{kind: page, code: archive-fill, params: {items, rows}}` |
| stance | the edition's grammar; a block may not import a device the stance refuses | `{kind: block, code: stance-refused, params: {device, stance}}` |

A section header is itself a block: it prints as the page's department label, and it
is the one place a section's name appears in the paper. It is not free text — a header
carries the section's key, its page allowance, and whether briefs run as a section or
as a teaser for something later.

## Devices that break a page (the break-up catalogue)

Each of these absorbs 1–9 rows and gives the eye something that is not a paragraph.
The banker draws from this list; the composer may not invent one outside it.

| device | rows | what it does |
|---|---|---|
| pull quote | 5–9 | the only device that both adds and removes text |
| statistic | 3–4 | a number the item states, at 58px, with its clause |
| margin note | 4–6 | the second voice, or a counted detail |
| subhead with clearance | 2 | divides a long run without a new story |
| reversed band | 3 | one sentence reversed out of the ink |
| drop cap | 0 | enters the text; no rows, only presence |
| section number | 2 | `02` at 34px above a section of a long read |
| dot-leader list | 3–8 | a directory, a tracklist, a roll of names |
| rule with air | 1–2 | ends a run; cheap and always legal |
| placard index | 6+ | the rest of the paper, in two columns |
| figure band | 4 | a small bar or ring chart drawn from counts the paper already has |
| end slug | 1 | `■ the end · source, 11 min` |

Rules: one *artistic* device per page (pull quote, statistic, reversed band, figure
band); structural devices (subhead, rule, end slug) are free. No device may appear
twice in a row on adjacent pages.

## The close carries no unheadlined text

A defect from the first Broadside edition: the close printed three paragraphs of
article body under the end band with no headline and no attribution. A reader cannot
tell whose words they are, and the paper cannot defend them.

The rule: **a close prints no body text that does not belong to a named item.** If it
has rows left, it spends them on the shelf, the counts, the held list, the letter, or
it shortens the page and records `close-short`. Filler paragraphs are the filler trap
in its purest form.
