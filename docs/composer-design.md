> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# Composer engine: from the pool to the printed page

> **Superseded: [ADR-0073](adr/0073-the-printed-page-is-the-witness.md) — the printed page is
> the witness; and [ADR-0072](adr/0072-composition-architecture-draft.md) for the path (build
> alongside, not replace).** Kept as the record of the legacy authoring model.
>
> Design document. Source of truth for: the authoring model, the layout solve,
> jumps and continuation pages, typography and measurement, schema-3 layouts, and
> the composer's new reason codes. Holdovers and filler (§6, §10) are **not
> planned**: they are kept as the record of a rejected design (ADR-0060).
> For the owner-aligned visual direction for future editions, see
> [Editorial direction](archive/editorial-direction.md). It does not change this contract.
>
> Supersedes `docs/layout-and-rendering.md` §1–§4 and §9, and
> `docs/composition.md` §2 steps 5 and 8 plus §5. ADR-0013 records those core
> changes. **This document owns the authoring vocabulary** (ADR-0038): the
> layout shape, the block fields and the meaning of every key. The schema in §3
> and §13 is the shape the code reads; `docs/layout-and-rendering.md` keeps the
> renderer, print, chrome and sharing facts and refers here for structure.
>
> **Amended by the page contract.** `docs/page-contract.md` is the enforced
> statement of a page, and it overrides this document where they differ:
> - §5.1 (the grid): no section band on page 1; margins 18/16/10/16 mm.
> - §5 constraint 1 and §9: a section's declared `pages` is a budget for
>   starting reading units (ADR-0033). Story continuations may exceed it;
>   the paper's internal ceiling is `EDITION_PAGES_MAX = 24` (ADR-0051).
> - §5 constraint 5 and §11: a picture may crop to its declared box
>   (`object-cover`); it is never distorted. Pictures print by size class
>   (ADR-0021).
> - §8: a story continues onto as many pages as it needs, not one.
> - §10: a short page is the advisory `page_fill`, not a hard rejection.

## 1. Intent

The worker fetches, extracts and stores items. The composer turns a candidate
pool into a frozen newspaper: pages, blocks, sizes, jumps, and what was left
out. Today the composer does the first half — it chooses which items go in
which section — and stops. Placement is computed in the browser at render
time, so the same edition can lay out two ways on two screens.

This document closes that gap. After it, an edition is fully composed on the
server: every page, every block, every size and every continuation is a stored
row. The browser renders what it is given.

## 2. Goals and non-goals

**Goals.**

- A composed edition is a deterministic function of (frozen layout, type spec,
  candidate pool, seen set, holdover pool, clock). Same inputs, same pages.
- The reader always knows what is new. Nothing old is presented as new.
- The masthead carries one plain contents line, derived from placements.
- The paper stays finite, and everything excluded is explainable.
- A user who never opens the settings gets a good paper every day.
- The engine survives content it cannot control: one item or two hundred,
  text only or all video.

**Non-goals.**

- Rewriting, summarising or trimming source text. The engine places and
  splits; the words stay the source's.
- Drag-and-drop, free-form positioning, plugin renderers.
- Model-based curation. The `DecisionProvider` stage stays reserved.
- Saved items inside the paper. They are a separate list.

**Anti-goals.** These make the design a failure even if the code runs:

- A page whose content changes between two renders.
- An old item that reads as today's news.
- A story that vanishes mid-sentence with no way to find the rest.
- A settings screen that lets a user make a bad page. If the user cannot
  express a bad arrangement, the engine cannot produce one.

## 3. What the user authors

The user builds a **paper**, once, not an edition. An edition is what the
engine makes from it each morning.

### 3.1 Sources

A source has an alias, tags, and a priority (reserved, not used by the MVP
composer). Tags are the vocabulary the sections select with.

The reader sets a source's tags in one field on its settings card
(`PUT /v1/sources/{id}/tags`; TASK-DK0102). A section then offers the paper's
own tag names as a list, so the reader never types raw tag syntax there. Tags
are the routing primitive that survives thousands of sources: a new source
costs one classification instead of a per-section decision. `PUT
/v1/sources/tags` assigns one tag across many sources in one request; no
surface uses it yet (TASK-DK0102 keeps the list free of bulk controls).

The sources page searches by name, host and tag, so a tag is also how a reader
finds a source again.

A source also carries its **display preference** for media: `thumbnail` or
`text`. This is a property of the channel, not of the story, so two blocks
drawing from one source can never disagree. It is frozen into the edition's
source snapshot, so an old edition keeps the look it was composed with. The
block's `media` field says which kinds a block *accepts*; the source says how
they *draw*.

### 3.2 Sections

A section is a department: a title, a place in the paper, a page budget, and a
selection rule.

| Field | Meaning |
|---|---|
| `key` | stable identifier |
| `title` | display name |
| `selection` | `tags`, `window`, `rank`, `repeat` |
| `pages` | a fixed count, or `"dynamic"` for the last section only |
| `blocks` | ordered list; order is priority (§3.3) |

A section routes in two layers: by **tag** (its `feed.tags`), and by a **pinned
alias** (`feed.aliases`) as the exception. A pin wins over a tag, and a section
that names neither takes every source. The editor leads with tags and folds the
source list behind "Individual sources", because a flat list is the control
that stops working at scale.

The editor also shows **coverage**: how many sources each section reaches, and
which sources no section selects. At scale the failure mode is silence — a
source nothing selects never prints — so the count is a promise, not decoration.
Auto-placement by the content itself (a ranker that decides routing) is a later
task; it must carry structured reasons like every other ranker (§7).

**The stored form is flat.** A section carries `feed: {aliases, tags}`,
`window`, `rank`, `cap`, `repeat` and `empty` as top-level keys; a block
carries them under `selection`. A block with no `selection` inherits the
section's. A block can explicitly select a linked source outside the section's
feed; only that block can take items solely eligible through its selection.
The reader also accepts the older top-level `aliases` and `tags`
(`services/compose._feed_of`). A stored `types` key is ignored (ADR-0046).
Writers emit the flat form with `feed`.

Sections appear in the paper in the user's order. Letters (A, B, C…) are
assigned at compose time from that order and frozen into the edition.

### 3.3 Blocks

A block says **what content it holds**, and optionally how the reader wants it
shown. It never says where it sits.

| Field | Meaning |
|---|---|
| `key` | stable identifier |
| `selection` | which items it takes: tags, window, and `media` (`any`, `text`, `video`, `audio`) — the item's media, never how it draws |
| `max` | the most items it will show |
| `allow_archive` | whether old, never-printed items may fill it |
| `style` | the block's **role**, from the closed set `lead`, `story`, `brief`, `rail`, `panel`. A role is a role, not a look: the composer chooses the look, and a role can rule a look out (a lead is always a story) |
| `look` | optional. `"auto"` or a look name from `docs/looks-and-arrangement-design.md` §5. Absent means the type's default, which is what every layout written before this key did |
| `width` | optional. `"auto"`, `"narrow"`, `"half"`, `"wide"` or `"full"`. A constraint, never a position; a role rule beats it |

That is the whole model. No position, no coordinates. The engine picks the
measure, the band and the page.

**Order is priority.** For a section with a content cap, selection first
reserves one eligible item per block in order, then fills blocks in order up to
their limits and the cap. Contents pointers do not reserve an item. For an
uncapped section, blocks take eligible items in order. Placement can still fail
for lack of room; a reservation is not a page-space guarantee.

**A role is not a look.** `style` says what the block is for, and it can
forbid a look (a lead is never a tile grid; a rail never holds three-up
tiles). `look` says how it prints. Both are optional: a layout with neither
behaves exactly as it did before, which is why `look` and `width` need no
schema bump.

### 3.4 Type and page size

The user picks a typeface from a closed set of bundled faces, a size, and a
page size (A4 or US Letter). These are frozen into each edition (§11), so an
edition composed in March still looks like March next year. A change applies
to the next edition.

## 4. What the engine decides

Per edition, and only per edition:

1. Which items qualify, using the existing pipeline (`docs/composition.md` §2
   steps 1–6).
2. Which block each item lands in.
3. Each block's size: column span, row count, and the look derived from its
   content.
4. The arrangement of blocks into rows and pages.
5. What splits, and where its tail continues.
6. What fills the gaps.
7. What is left out, and why.

## 5. The objective

The engine is not filling boxes top-down. It picks the best of a small set of
arrangements, scored against a fixed objective. The objective is the contract,
so it is written down, ordered, and testable.

**Hard constraints.** A candidate arrangement is rejected if any fails:

1. Every page reaches the bottom edge, unless it is the last page of the paper.
2. No block renders taller or wider than the space it declared.
3. No item is a full placement twice in one edition.
4. Every split has a destination (§8).
5. No picture is distorted: it prints at its own size, or is cropped to a
   declared box (`object-cover`). No text is clipped.
6. Reading order equals DOM order equals page order.

**Soft goals, in order.** Score = weighted sum, weights fixed in code:

1. **Fill.** Distance from a full page, measured in lines. Lower is better.
2. **Hierarchy.** The top block on the page should be the largest. Penalty for
   every block larger than the one above it in the same section.
3. **Rhythm.** Penalty for adjacent blocks of equal size, and for three or more
   blocks of the same size on a page.
4. **Density.** Light preference for more items over fewer, so a page is not
   filled by one enormous story.

Ties break by arrangement index, so the result is deterministic.

### 5.1 The grid, as built (slice 3)

These are the numbers `app/composition/layout.py` uses. They are here because a
page that cannot be computed twice is not a page.

- **One grid row is one line of type.** A page is 12 columns wide and as tall
  as the content box divided by the leading. `row_span` and `lines` are then the
  same measurement, so the database, the solver and the renderer cannot
  disagree about height.
- **Page sizes.** A4 (210 × 297 mm) and US Letter (216 × 279 mm), converted at
  96 dpi. Default margins 18 / 16 / 10 / 16 mm (head / right / foot / left). The page, the margins, the
  gutter and the column count are frozen into `editions.geometry`.
- **The masthead takes 6 rows from the first page of the paper.** That page is
  a real page and holds fewer rows; every later page is full height.
- **The bottom strip is 4 rows.** A page that ends 3–6 rows short is finished,
  not ragged, so an unterfilled strip costs nothing in the objective.
- **The candidate set**, in this fixed order, reduced to what a section's block
  count allows:

  | # | Name | Column spans, in block order |
  |---|---|---|
  | 0 | `stack` | 12, 12, 12, … |
  | 1 | `lead_side` | 8, 4, then 12s |
  | 2 | `lead_side_then_two_up` | 8, 4, then 6s |
| 3 | `lead_side_then_three_up` | 8, 4, then 4s |
| 4 | `two_up` | 12, then 6s |
| 5 | `three_up` | 12, then 4s |

  An opening lead plus an authored brief/rail block requires the 8+4 pair
  before scoring (`docs/page-contract.md` §1, ADR-0024). The three-up tail
  keeps a valid arrangement available when more authored rails follow.

- **Weights.** `fill × 1 000 000 + hierarchy × 10 000 + rhythm × 100`. Each
  weight is larger than the largest possible value of every lower goal, so the
  soft goals behave as a lexicographic order in integer arithmetic.
- **Items flow; blocks do not jump.** A block continues on the next page of its
  section when its items run past the bottom. Only an item taller than a whole
  page is reported instead of placed (splitting text is slice 4), and only when
  a section's declared budget is spent does an item leave the paper — as a cut,
  never as silence.
- **Fill a band before continuing.** Every block of a section gets its turn on
  the page being filled; the parts that need another page are placed afterwards,
  one page each, and at the section's own column offset for their first part and
  the full width after. A story that continues must never take the band a rail
  beside it still needs: that is what puts a lead and its rail on the same page.
- **Sections open on fresh sheets.** Each non-empty section owns its selection
  and page budget and starts on a fresh sheet (ADR-0051). A quiet section spends
  no sheet. Sparse section sharing is a later design; the masthead remains on
  the first printed page.
- **The sheet is carried, not rebuilt (ADR-0032).** Arrangement is solved section
  by section, on the sheet the previous section's winner left. A candidate is laid
  out exactly as it would print, scored on *that* sheet, and thrown away if it
  loses; the walk never re-places the whole paper to score one section, and an
  item is measured once per solve rather than once per candidate.
- **The page is a value.** A page number is minted when a placement lands on it, so
  the paper prints `A1..An` with no gap, and the nameplate is charged to the first
  page that prints. The paper's first page is never abandoned: an opening unit that
  does not fit under the nameplate is measured once more without its picture, and is
  cut for space if it still cannot start there.
- **A page carries one department heading.** A section may start below another only
  where that page's first band is inside the furniture budget; a brief group label
  is charged where it does not push the page's first placement past it.

## 6. The three pools

Every item in play belongs to exactly one pool at the moment of composition.

| Pool | What it is | May it carry a full placement? |
|---|---|---|
| **Fresh** | in the section's window, unseen | yes |
| **Holdover** | qualified but not printed in an earlier edition | yes, on a quiet page |
| ~~**Filler**~~ | ~~short items and pull-quotes available for gaps~~ | dropped (ADR-0060) |

**Holdover.** Cut as `cut_cap`, `cut_quality` or `cut_no_jump_home`, and never
printed since. The age limit depends on what the item is, because a market
note and a documentary go stale at different speeds:

| Kind | Lives for |
|---|---|
| news (`article`, `release`, `status_event`) | 7 days, or 3 editions of that paper after the one that cut it |
| evergreen (`longform`, `video`, `audio`) | 30 days, or 8 editions |

Whatever the limit, the item stays on its own edition's Left out page for as
long as the record lives: `cut_retention_days` keeps cut records for six months
by default, and a record whose item the reader saved is kept while the save
exists. Ageing out of the holdover pool only removes it from competition; it
never removes the record. Quality still decides order inside the pool, through the
section's ranker.

**Filler — dropped (ADR-0060).** Nothing below is built. The archive half of it
did land, but as a block's own fill rather than a page-closing pass, and its
reach follows the sentence the surface prints — an item outside the section's
window that never printed — not the 30-day bound this section used to state
(ADR-0059).

A block may never be filled by an item whose own section already printed it.

## 7. Pipeline

The composer keeps its shape and gains stages. Stages still run in this order,
in one transaction, with one injected clock.

| # | Stage | New? |
|---|---|---|
| 1–7 | per-section selection (`docs/composition.md` §2) | no |
| 8 | **Quality gate** — rank, then drop the tail of the pool (per section, inside step 6) | new |
| 9 | **Layout solve** — blocks, sizes, rows, pages | new |
| 10 | **Pagination and jumps** | documented, not built |
| 11 | **Filler** | new |

Pointer resolution leaves the stage list. Blocks replaced modules, so a
"see A3" entry has no object to point at, and the jump line now carries the
same information from the real placement. What survives of the intent is one
**contents line in the masthead**, derived from the stored placements at read
time: it cannot point at a page that does not exist. `docs/composition.md` §2
step 5 (a pointer entry is not a claim) goes with it.

Stage 8 runs per section, where ranking runs today: it is not a second pass.
Stages 9–11 are paper-wide. That is the change of shape the ADR records:
selection stays per-section, arrangement is global.

### 7.1 Quality gate

The ranker scores. The pipeline cuts.

- A ranker returns `(score, reasons)` as it does today and still sorts.
- The ranker also declares a **`keep_fraction`** — the share of the ranked pool
  it considers worth printing. The section's ranker supplies the fraction, and
  the same ranker ranks that section's holdovers and archive filler, so one
  ordering governs the whole section.
- The pipeline keeps the top `ceil(len(candidates) * keep_fraction)` and cuts
  the rest as `cut_quality` with `{ranker, keep_fraction}`.

A fraction, not a score threshold, because scores are not comparable between
rankers. Swapping the ranker swaps its fraction with it, so nothing dangles.
No user knob. Later, a stricter or looser setting maps to ranker-declared
presets, never to a raw number.

## 8. Jumps and continuation pages

A story that does not fit its block splits. Its first part stays; the rest
continues. Splits fall on block boundaries (a paragraph, a list item), never
mid-sentence.

**Rules.**

- A story continues within its claiming section before the next section opens.
  It may use more pages than the section's target (ADR-0051).
- If the internal `EDITION_PAGES_MAX = 24` ceiling prevents it from finishing,
  composition fails with `edition_page_limit`; no partial edition is returned
  or stored.
- Declared pages are never removed or reordered.
- The jump line is generated from the placement: `continues_on_page` and
  `continued_from_page` are written at pagination, so the printed line cannot
  drift from where the tail actually is.
- A section with `pages: "dynamic"` (last section only) grows itself, so it
  never needs a continuation page.

## 9. Overflow: cut by name

### 9.1 Quiet sections

A section with no items prints no band and no page: paper and ink are for news.
Quiet is therefore reported on screen instead, in the section's own `empty`
copy (`EditionDetailResponse.quiet_sections`; TASK-DK0102), so quiet never looks
like broken.

The internal page ceiling is `EDITION_PAGES_MAX = 24`. If it prevents a
selected item or story tail from printing, the whole composition fails with
`edition_page_limit` (ADR-0051). The preview explains the limit; a failed job
stores the code and leaves prior editions unchanged. Budget cuts remain distinct
and keep their existing `cut_moved_for_space` reason. An indivisible body block
or entry taller than a whole page is `cut_unplaceable` (ADR-0016). Historical
editions may still contain their original partial placements.

### The section's budget

`pages` is a budget the section honours, not a label (ADR-0033). A section may
**start new reading units on that many pages**; the rest of it is cut for space.
A page a story continues onto does not count against that budget (ADR-0019):
the story finishes inside the section, and a long lead keeps its continuation
pages while the briefs beside it still print.

What gives way is the weakest item, and the layout already says which that is:
**order is the only priority lever**. The last block sheds before the first, and
the last item in a block before the first, until the section fits its budget or
nothing is left to give. The item that opens the section is never shed: a
section always prints the story it leads with.

The solver settles it by walking, not by guessing: it lays the section out, counts
the reading units that started past the budget, gives up that many items and walks
again. One walk usually settles it, and the count strictly falls, so it
terminates.

A section whose budget is `null` — the last section, by the schema rule — grows
with its content, and only the paper's ceiling bounds it.

## 10. Filler and the soft bottom (dropped, ADR-0060)

> **Dropped.** This section is the record of a design that was not built and is
> not planned. A short page stays short; `page_fill` is advisory. Read it when
> asking what filler would have cost, not as a specification.

The bottom of a page is soft. The inside is hard.

- Every page reserves a **bottom strip** of 3 to 6 lines for filler.
- If the measurement ran short, the strip grows and takes more filler.
- If the measurement ran long, the last block's tail jumps (§8).
- If nothing true is available, the strip goes white and carries a rule line.
  The page is honest and slightly short; it never invents.

Shortfall between side-by-side blocks in one row is filled the same way: a
filler sits under the shorter block, which is how newspapers have always closed
a row.

**Pull-quotes** are the one place the engine sets type size, because a
pull-quote is a device, not body text. Source rules:

1. A `quote` block in the item body.
2. Otherwise the first sentence between 40 and 140 characters.
3. Otherwise none.

## 11. Typography and measurement

Text height must be known before a browser draws it, so measurement is a
composer input, not a render-time fact.

**The frozen type spec**, stored on the edition:

```jsonc
{ "family": "newsreader", "size_px": 17, "leading_px": 26,
  "column_px": 320, "pull_quote_scale": 2.2, "page": "a4",
  "margin_mm": { "top": 18, "right": 16, "bottom": 18, "left": 16 } }
```

**Line breaking** is computed in Python from a bundled metric table (advance
widths per glyph, no kerning) for a closed set of faces we ship. Same input,
same line count, on every host.

**Tolerance.** The browser may still disagree by a line. The soft bottom (§10)
absorbs it. The renderer must never clip and never scroll inside a page.

**Three renderer obligations.** Calibrated against Chromium on 2026-10-18:
with these three rules the browser's line count matched the Python model on
every sample; without them it diverges.

1. `overflow-wrap: anywhere;` — the model breaks a word that is wider than the
   column, so the renderer must allow the same break. Without it a long URL
   overflows the page instead of taking three lines.
2. One block per paragraph — never a bare newline inside a text node, because
   the browser collapses it and the model counts it as a line.
3. `text-wrap: wrap` and `hyphens: none` — no balance, no automatic hyphenation,
   both of which move words between lines the model has already counted.

**Page size changes** never re-flow a published edition: the spec is frozen.
They change the next one.

**Media height.** A body picture prints by its own size class, and the composer
measures the class, never the browser (`docs/page-contract.md` §6, ADR-0021):

- a **rule** (aspect ≥ 6:1, or a divider by name) is a thin line of one row;
- a **small** picture (source ≤ 300 px wide) prints at its own size, never
  upscaled, at most 12 rows;
- a **picture** spans the story's measure and is cropped to at most 14 rows.

Dimensions come from the block's `width`/`height`, else from the `WxH` in the
source URL, else the picture is treated as a span and takes the plate's 3:2 box.
The plan travels on the placement (`display.runs`) so the renderer draws the box
that was charged. A cover that is really a banner prints no plate
(`display.plate` is false).

## 12. Text is never rewritten

- No summarising, no trimming to fit, no paraphrase.
- A body that does not fit splits (§8).
- A body that fits in fewer lines gets less room.
- A pull-quote is source text (§10).
- A blurb, where one is shown, is the source's own summary, else its first
  sentence (the reserved `Summarizer` seam).
- Test: every rendered string is a substring of a source string, modulo
  whitespace normalisation.

## 13. Schema-3 layout

```jsonc
{
  "schema": 3,
  "name": "The Daily",
  "type": { "family": "newsreader", "size_px": 17, "leading_px": 26, "page": "a4" },
  "sections": [
    {
      "key": "front", "title": "The Front", "pages": 1,
      "selection": { "tags": ["news"], "window": "24h", "rank": "source_priority" },
      "blocks": [
        { "key": "lead",  "selection": { "tags": ["news"], "window": "24h" }, "max": 3 },
        { "key": "watch", "selection": { "types": ["video"], "media": "video", "window": "24h" },
          "max": 6, "allow_archive": true }
      ]
    },
    { "key": "wire", "title": "The Wire", "pages": "dynamic",
      "selection": { "window": "24h", "rank": "newest_first" },
      "blocks": [ { "key": "all", "selection": { "window": "24h" }, "max": 200 } ] }
  ]
}
```

**Rules.**

- `blocks` are ordered; order is priority.
- `pages` is a positive integer, or `"dynamic"` for the last section only. A
  dynamic budget is content-driven; a continuation page is jump-driven. They
  do not mix.
- A section's `feed` selects items by `aliases` (source aliases) and `tags`
  (source tags, compared case-folded). A block's `selection` may override it.
  When `feed` names neither, the section takes every linked source. Item kinds
  are not a filter (ADR-0046): a stored `types` key is ignored, and an older
  top-level `types` is read as nothing.
- A block with no `selection` inherits the section's.
- A block's optional `style` is a role (§3.3). Its optional `look` and `width`
  are the reader's choice, absent by default.
- **Layouts saved before schema 3 have no page concept at all**, so every one of
  their sections migrates to a dynamic budget. The last-section-only rule is an
  authoring rule; it cannot be applied to a layout that never had pages, and
  applying it would throw away content a reader already receives today.
- Unknown keys: rejected on save, dropped and reported on import (unchanged
  from schema 2, `docs/layout-and-rendering.md` §3).
- Schema 2 migrates on read: each schema-2 section becomes **one** block,
  keyed by the section's `key` (or `main`), with the section's selection and
  its `cap` as `max`. A section `style` of `lead` carries over as the block's
  role, because it is the one style that changes the type; every other style,
  and every `span` and position, is dropped, because the engine now chooses
  the look and the width. A section's page array becomes its `pages` count.

## 14. Data model changes

**`editions`** gains: `page_count`, `geometry` (page size and margins),
`type_spec`, and `layout_schema`. `layout_schema` is a **generated** column
derived from `frozen_layout ->> 'schema'`, the same way `profiles.layout_schema`
is derived from `layout`, so a query can ask "which editions predate this
format" without parsing JSONB and the value cannot disagree with the JSON it
describes. `frozen_sources` gains each source's media `display` preference, so
an old edition draws its thumbnails the way it was composed.

**`edition_items`** gains the placement, so the row is the page:

| Column | Meaning |
|---|---|
| `page` | `A1`, `B2` — letter plus number, frozen |
| `row`, `col` | top-left cell in the page grid, both 0-based |
| `col_span`, `row_span` | how many grid columns and rows it covers |
| `block_key` | which block placed it |
| `role` | `main`, `filler`, `pull_quote` |
| `part`, `parts` | `2 of 3`, for continuations |
| `continues_on_page`, `continued_from_page` | the jump, both directions |
| `lines` | measured height, for tests and the reader's "why" |

Every placement column is nullable, because editions composed before schema 3
have no placement and must keep rendering as they always did. A `CHECK` makes
them all-or-nothing: either the cell, the block and the role are all present, or
none of them is. `page` values match `^[A-Z]{1,2}[0-9]{1,3}$`, `part <= parts`,
spans are at least 1, and the grid coordinates are at least 0.

**`edition_cuts`** keeps its shape. New codes only.

**No `holdovers` table.** A holdover is a query: cut with a holding code in a
recent edition, and not in `profile_item_seen` since. One index on
`(edition_id, code)` plus the existing seen lookup. Adding a table would create
a second source of truth for "what was printed".

## 15. Reason codes added

| Code | Kind | Meaning |
|---|---|---|
| `placed_by_block` | included | `params.block` names the block |
| `rank_quality` | included | `params.ranker`, `params.percentile` |
| `holdover_promoted` | included | never written (ADR-0060); would name the edition that cut it |
| `filler_from_archive` | included | never written (ADR-0060); would carry `params.first_seen_at` |
| `cut_quality` | cut | `params.ranker`, `params.keep_fraction` |
| `cut_moved_for_space` | cut | `params.block`, `params.reason`; `params.partial` when the item printed and its tail did not |
| `cut_no_jump_home` | cut | the tail had nowhere to continue |

`docs/composition.md` §5 gains these rows. Reason codes stay structured; the UI
still renders the sentence from a template.

## 16. Determinism

- One clock, injected once per compose (unchanged).
- Arrangement candidates are enumerated in a fixed order; scoring is integer
  arithmetic so no float drift; ties break by index.
- Measurement is a pure function of (text, type spec, bundled metrics).
- The compose service writes one transaction (unchanged).
- Two runs with the same inputs must produce byte-identical placement rows.

## 17. Acceptance tests

| Test | Asserts |
|---|---|
| `test_page_fill_exact` | every non-final page's rows sum to the page height |
| `test_one_full_placement` | an item is a full placement at most once |
| `test_jump_has_home` | every split names a destination page |
| `test_no_jump_home_cuts` | a homeless tail cuts the item, visible on Left out |
| `test_continuation_page_cap` | a section appends at most one page |
| `test_shrink_lowest_priority_first` | the last block sheds before the first |
| `test_a_section_honours_the_pages_it_was_given` | a section's `pages` is a cap: what it cannot start is cut `reason: "budget"` |
| `test_a_section_never_sheds_the_story_that_opens_it` | a lead's continuation pages are the story's, not the budget's |
| `test_holdover_can_lead` | *withdrawn with holdovers (ADR-0060)* |
| `test_archive_filler_labeled` | *withdrawn with filler (ADR-0060); the archive fill is proved by `test_archive_fill.py` and `test_archive_compose.py`* |
| `test_no_text_rewritten` | every rendered string is a source substring |
| `test_deterministic_compose` | golden-file page plan for a fixture pool |
| `test_schema2_migrates` | a schema-2 layout renders unchanged in meaning |
| `test_dynamic_last_section` | only the last section may be dynamic |
| `test_picture_boxes` | a picture prints its declared box (a divider one row); the row count rounds up |
| `test_contents_line` | the masthead contents line names only pages that hold a placement |
| `test_ranker_reason_contract` | every ranker returns a reason (existing) |

## 18. Left to the builder

- The exact arrangement candidate set per section shape, and its ordering.
- The integer weights of the four soft goals, within the stated priority.
- The bundled typeface list and the metric-table format.
**Withdrawn with filler and holdovers (ADR-0060):** the 3–6 line bottom-strip
rule per page size, the threshold that promotes a holdover to lead on a quiet
day, and where pull-quote extraction would live.

## 19. Implementation slices

Each slice is its own task and branch, in this order.

1. **Measurement** — bundled metrics, Python line breaker, `lines` per item.
   No behaviour change yet.
2. **Schema 3 and migration** — layout JSON, validation, schema-2 upgrade.
3. **Layout solve** — blocks, sizes, rows, arrangement scoring. Placement rows
   written; the frontend renders them instead of computing.
4. **Pagination and jumps** — parts, continuation pages, jump lines.
5. **Overflow** — shrink by priority (built: ADR-0047). The holdover half of this
   slice is not planned (ADR-0060).
6. ~~**Filler** — bottom strip, row gaps, pull-quotes, archive filler.~~ Dropped
   (ADR-0060); a block's archive fill covers the archive half (ADR-0059).
7. **Quality gate** — ranker `keep_fraction`, `cut_quality`, Left out page.
