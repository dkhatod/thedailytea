> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# Layout and rendering

> Source of truth for: rendering, chrome, print, sharing, and the schema-2
> migration. **Not** the authoring vocabulary: `docs/composer-design.md` §3 and
> §13 own the layout shape, the block fields and the meaning of every key
> (ADR-0038). This document refers there for structure.
>
> The layout schema in the code is 3. Schema 2 is a migration input only.

## 1. Structure

A paper is sections → blocks → placements. A section owns a selection rule and
a page budget; a block owns what content it holds and, optionally, a role, a
look and a width; a placement is one item on a page. The unit names, the fields
and the rules are in `docs/composer-design.md` §3, §5.1 and §13.

Three facts stay here, because they are rendering facts:

- **Layout order, DOM order and reading order are identical at every level.**
- **A page is a fixed portrait geometry.** Pages do not reflow; they scale. The
  grid is 12 columns scoped to a page, and a block's share of it is the
  composer's choice (or the reader's width).
- **There is no free-form positioning.** No block carries coordinates, and
  nothing drags. Drawn page areas are a deferred, separate design.

### Schema 2, in full

The two blocks below are kept only as the migration input on record. New
layouts are schema 3 (`docs/composer-design.md` §13). Schema 2 had modules with
a fixed position, a declared `span` and a closed `style`; the composer now
decides the look and the width, so a module's `span` and `style` are dropped on
migration.

```jsonc
{
  "schema": 2,
  "name": "The Daily",
  "sections": [
    {
      "key": "front", "letter": "A", "title": "The Front",
      "selection": { "window": "24h", "rank": "source_priority", "cap": 5 },
      "pages": [
        { "modules": [
          { "style": "lead",      "span": 8, "cap": 1 },
          { "style": "pointer",   "span": 4, "cap": 8, "detail": "excerpt" }
        ] }
      ]
    }
  ]
}
```

## 2. Fields

Every field name and meaning is in `docs/composer-design.md` §3 (sections,
blocks) and §13 (the schema-3 document). This section keeps only what a
renderer reads and what a migration must know.

**Renderer inputs, frozen with the edition**
- `geometry` — the page grid: column width, gutter and page box.
- `type_spec` — face, size, leading and page size (§7).
- `display` on each placement — the resolved look and the item's facets.

**Schema-2 fields, migration input only**
- Section: `key`, `letter`, `title`, `selection` (`feed`, `window`, `rank`,
  `cap`, `repeat`, `empty`) or `special: "back_page"`, and `pages`.
- Page: `modules`, an ordered array.
- Module: `style` (the closed enum below), `span` 1–12, `cap`, `detail`, and
  `display` options.

**`style` in schema 2 was a closed enum:**

`lead`, `secondary`, `feature`, `list`, `brief-list`, `briefs`, `grid`,
`rows`, `compact`, `pointer`, `weather`, `left-out`, `end-marker`.

That enum is gone. A block's `style` is now a **role** from the smaller set
`lead`, `story`, `brief`, `rail`, `panel`, and how a block prints is its
**look** (`docs/looks-and-arrangement-design.md` §5). See `docs/extension-seams.md`
for why both sets stay closed.

## 3. Rules

The authoritative rules are in `docs/composer-design.md` §5, §5.1, §8, §9 and
in the enforced contract `docs/page-contract.md`. These remain here because a
renderer depends on them:

**Reading order is layout order.** Nothing reorders a placement between the
composer and the DOM.

**A page never overflows.** The composer reserves the rows a placement needs
and the component draws in that box. A short page runs to the bottom margin and
is the advisory `page_fill`; it is not an error, and a page is not padded with
white space by the renderer.

**Page counts.** A section's `pages` is what the reader asked for. The paper
may grow to `EDITION_PAGES_MAX` (ADR-0019); only the last section may be
dynamic. A non-last section that declares a dynamic budget is rejected.

**Layout migration.** Layouts migrate forward on read, in memory. Schema 1 had
no pages, so its sections migrate to a dynamic budget and one block each.
Schema 2 migrates as `docs/composer-design.md` §13 says.

**Unknown keys.** On save: rejected, and the user is editing in this instance,
so errors are loud. On import: accepted, dropped and reported, with the omitted
keys named in the response — a bundle from a newer instance must not fail.

**Validation.** `profiles.layout_schema` is a generated column holding the
validated schema version; migrations run on read.

## 4. Presets

A preset is a schema-3 layout in `backend/app/core/papers.py`
(`LAYOUT_PRESETS`). Choosing one copies it into the paper, and from then on it
is the reader's own layout.

| Preset id | For | Sections |
|---|---|---|
| `front_page` | the default; any source mix | Front Page · Latest |
| `digest` (planned, TASK-DK0099) | skimming many short items | Digest · Latest |
| `listening` (planned, §16.4 of the looks design) | music and podcasts | Listening · Latest |
| `whats_on` (planned, §16.3) | events and airing schedules | What's On · Latest |

Presets select by tag and type, never by alias, so they work for a brand-new
reader with an empty source list. A preset must look right with any source mix,
because most readers create one paper and never change it.

The earlier preset list (`the_daily`, `the_skim`, `the_weekender`, `the_wire`,
`the_watchlist`) was schema 2 and was never shipped as files. Its intent
carries into the four above: one generalist paper, one dense paper, one
depth paper, one media paper.

## 5. Rendering

- **Renderer registry** keyed by item type and schema version. Each renderer
  declares an option schema, and the settings UI is generated from it. MVP
  renderers: `article`, `release`, `status_event`, plus the generic fallback
  (title, link, source, date, summary if present).
- **Three presentations over the same edition.** The reader owns this; see
  `docs/reader-rebuild-design.md`. *Newspaper* shows composed spreads with a
  compact shelf, *Magazine* turns one leaf at a time, and *Single page* is a
  continuous vertical stack that is also the narrow-viewport default. There is
  **no column mode**: a single continuous column is the no-JS, print and
  screen-reader fallback, not a mode a reader can pick. Column mode used to be
  promised here as the narrow default and as an explicit toggle; that promise
  is withdrawn.
- **Editions render from their frozen layout** and `edition_items`, so a past
  edition looks identical years later.
- **A placed part draws the composer's runs.** The composer stores the drawing
  plan on the placement (`display.runs`: a text run, a full-measure figure, an
  inline picture with the rows it was charged for), and the page renderer
  follows it instead of deciding which picture breaks the text. A measured
  figure's height is `rows × rowPx`, in page pixels. An edition composed before
  this plan existed prints one column flow, as it did then
  (`docs/page-contract.md` §6).
- **Server-rendered.** An edition is fully readable without JavaScript. JS
  serves the reader's camera, its saved preferences, and previews only. The
  fallback is every page in reading order as a plain vertical stack.

## 6. Chrome (MVP)

- Masthead with paper name, edition number, date, and the edition's window
  (see `docs/composition.md` §10). The window line is derived from the schedule,
  not from any one section's selection rule.
- Footer with an item and source count and a plain **end-of-paper marker**.
- A native `<details>` "why is this here?" disclosure on each item, rendered
  from its reasons.
- A collapsed **"Left out"** page at the end, built from `edition_cuts`.
  In The Wire, the ceiling overage list renders on the last page instead; see
  §4.
- Previous and next links, plus a per-paper history list by date. The list is
  a sidebar in the reader toolbar: it opens in place and links to each edition.
  The newest page of editions loads with the reader, so it works without
  JavaScript; when older editions are left out, the sidebar says so.
- **A quiet section prints nothing, and the edition says which one it was.** A
  section that selected nothing charges no band and no page, so the next section
  continues on the same sheet. The edition page and the reader's chrome list the
  quiet sections with their own `empty` copy, because a section that silently
  vanished is indistinguishable from one that was never set up (TASK-DK0102).
  The paper prints it too: the composer charges one row for the line and stores
  where it went (`editions.notes`, ADR-0047), so the sheet draws it at that row
  and measures nothing.
- **The paper prints an index line on page 1**: `Inside · Front Page A1 ·
  Latest B3` (ADR-0048). The composer reserves its row when the paper has two or
  more sections; the sheet draws the line in the rows reserved, reading each
  letter from that section's first placement. A section that printed nothing is
  not named, and a one-section paper charges nothing. When the front page cannot
  start its lead in the rows the index leaves, the composer prints the wider
  paper and the index does not appear. A map is worth a row; it is not worth the
  lead.

## 7. Print

Pages are fixed portrait geometry (default A4 or US Letter, per user setting),
so print output and the composed pages share dimensions. Print uses the page
geometry directly and offers no reader modes. The `@media print` stylesheet
sets `@page` margins, uses `break-inside: avoid` on items and
`break-after: avoid` on section headers, hides app chrome and the "why"
controls, and prints each link's domain beside the item. Print also drops the
screen's paper texture and tone, because toner spent reproducing grain is
wasted and hurts legibility; see `docs/reader-rebuild-design.md` (Printing).

## 8. Accessibility and feel

Semantic HTML with correct heading order, keyboard access,
`prefers-reduced-motion` respected, light and dark themes through CSS variables,
and a serif-led newspaper typographic scale. Theme and typography are
**per-user settings, not part of shared layout JSON**.

Every reading mode works at every width; the narrow-viewport default is
**Single page**, not a different renderer. The breakpoint chooses a mode, it
does not change what is rendered. The no-JS fallback is a vertical stack in
reading order, and it is not a mode a reader can select. See
`docs/reader-rebuild-design.md` (Layout and opening).

## 9. Customization (MVP)

A preset picker; a section editor with forms for title, letter, selection
fields, cap, page count, and module options (reordering by up/down buttons);
and a **raw JSON editor** with live schema validation and **dry-run preview**.

The forms edit *fields*. Only the JSON editor edits *structure*. No form should
let the user place a module or drag a block. Users who need more than the forms
offer write JSON, or import a bundle someone else wrote.

## 10. Sharing

A **bundle** is a layout plus source definitions keyed by alias. Config fields
marked `secret` or `personal` are stripped on export. Import validates the
bundle and shows what will be created and what was omitted. A source whose
plugin is not installed is created disabled, with the reason shown. The import
response **names the missing plugin**, so the user knows what to install.

## 11. Deferred

Expandable panels (needs a design discussion to avoid dashboard creep),
drag-and-drop, free-form positioning, plugin-supplied renderers.
