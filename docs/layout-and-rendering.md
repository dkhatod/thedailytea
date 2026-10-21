# Layout and rendering

> Source of truth for: layout JSON schema, sections/pages/modules, presets,
> renderer registry, print, sharing.

A layout is JSON, validated by a versioned schema. The composer reads its
selection fields and its page structure; the renderer reads its presentation
fields.

## 1. Structure

``` text
Paper
 └─ Section   (A, B, C …)   lettered, owns one selection rule and a fixed page count
     └─ Page  (A1, A2 …)    fixed portrait geometry
         └─ Module          a block: { style, span, cap, … }
             └─ Slot        one item's position within a module
```

Layout order, DOM order and reading order are identical at every level. There
is no dense packing and no free-form positioning.

- A **section** owns a selection rule (`feed`, `window`, `rank`, `cap`) and a
  fixed `pages` array. Sections are the units the reader navigates by.
- A **page** is a fixed portrait geometry. Pages do not reflow; they scale.
- A **module** declares a `style` and a `span` on a 12-column grid, and a
  `cap` on how many items it will hold. Position is fixed; size is dynamic
  (see §3).
- A **slot** is the placement of one item inside a module. The composer fills
  slots in rank order.

### Schema 2, in full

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
          { "style": "pointer",   "span": 4, "cap": 8, "detail": "excerpt" },
          { "style": "secondary", "span": 4, "cap": 1 },
          { "style": "briefs",    "span": 4, "cap": 3 },
          { "style": "weather",   "span": 4 }
        ] }
      ]
    },
    {
      "key": "brief", "letter": "B", "title": "In Brief",
      "selection": { "window": "24h", "rank": "newest_first", "cap": 60 },
      "pages": [
        { "modules": [ { "style": "brief-list", "span": 12, "cap": 20 } ] },
        { "modules": [ { "style": "brief-list", "span": 12, "cap": 20 } ] },
        { "modules": [ { "style": "brief-list", "span": 12, "cap": 20 } ] }
      ]
    },
    {
      "key": "long", "letter": "C", "title": "Worth the Time",
      "selection": { "types": ["longform"], "window": "7d",
                     "rank": "source_priority", "cap": 2 },
      "pages": [
        { "modules": [ { "style": "feature", "span": 12, "cap": 2 } ] }
      ]
    },
    {
      "key": "back", "letter": "D", "title": "The Back Page",
      "selection": { "special": "back_page" },
      "pages": [
        { "modules": [
          { "style": "left-out",   "span": 12, "cap": 10 },
          { "style": "end-marker", "span": 12 }
        ] }
      ]
    }
  ]
}
```

## 2. Fields

**Section**
- `key` — stable identifier, referenced by `edition_items.section_key`.
- `letter` — display letter (A, B, C…). Stable per paper.
- `title` — display name. Describes the reader's job, not the mechanism.
- `selection` — the selection rule consumed by the composer. Fields:
  `feed` (`aliases` / `tags` / `types`), `window`, `rank`, `cap`, `repeat`,
  `empty`. Or `special: "back_page"` for a section that reads edition state
  rather than the pool.
- `pages` — a fixed array of pages, or a dynamic template (§3).

**Page**
- `modules` — an ordered array of module objects.

**Module**
- `style` — one of the closed enum below.
- `span` — 1 to 12. Modules in declared order fill the 12-column grid.
- `cap` — the maximum number of items this module will hold.
- `detail` — for `pointer` only: `"headline"` (dense) or `"excerpt"` (WSJ
  style). Default `"headline"`.
- `display` — renderer options, validated against each renderer's declared
  option schema.

**`style` is a closed enum (MVP):**

`lead`, `secondary`, `feature`, `list`, `brief-list`, `briefs`, `grid`,
`rows`, `compact`, `pointer`, `weather`, `left-out`, `end-marker`.

An unknown `style` falls back to `list`. New styles are a core change; see
`docs/extension-seams.md`. Plugin-supplied renderers remain deferred.

## 3. Rules

**Position is fixed. Size is dynamic.** A module always renders at its declared
position on its page. How much vertical space it occupies depends on how many
items it holds — a `brief-list` with a `cap` of 20 that contains 12 items takes
only the space 12 items need.

**Gaps flow down.** When a module is shorter than the space it could have used,
the modules below it move up into the gap. Modules never grow to absorb a
neighbor's shortfall. A module may render *smaller* than its slot; it may never
render *larger* than its slot.

**The page must be full.** If the last row leaves a gap, the composer fills it
with a declared filler (a brief, a quote, the weather, a stat). A composed page
has no white space. This is the newspaper convention and also makes the
"finite" guarantee visual.

**Page counts are fixed per section, with one exception.** A section declares
`pages` as a fixed array. The composer fills those pages; it does not add or
remove them. Underflow renders an empty state on the page (§6). **Only the last
section in layout order may declare a dynamic template:**

```json
"pages": { "dynamic": true, "template": { "modules": [ … ] } }
```

The template repeats as many times as the content requires. This is safe
because nothing follows the last section — its growth cannot displace a page
the reader has already learned. At most one section per paper may be dynamic.
The composer rejects a layout where a non-last section declares a dynamic
template.

**Layout migration.** Layouts migrate forward on read, so a `schema: 1` layout
renders after being upgraded in memory. Schema 1 had no page structure;
migration places each schema-1 section's modules onto its own page, in order.

**Unknown keys.** On save: rejected. The user is editing in this instance;
errors are loud. On import: accepted, dropped, and reported, with the omitted
keys named in the response — a bundle from a newer instance must not fail.

**Validation.** `profiles.layout_schema` is a generated column holding the
validated schema version; migrations run on read.

## 4. Presets

Ship as layout files in `backend/app/layouts/presets/`. Each is a schema-2
layout. Choosing a preset copies it into the paper, and from then on it is the
user's own JSON.

| File | Pages | Sections | For |
|---|---|---|---|
| `the_daily.json` | 6 | Front · In Brief · Worth the Time · Back Page | default; generalist; any source mix |
| `the_skim.json` | 2 | Front · In Brief | low-effort readers; few sources |
| `the_weekender.json` | 7 | Front · The Week · Long Reads · Back Page | weekly cadence; depth readers |
| `the_wire.json` | dynamic | The Wire (one dynamic section) | completionists; no editorial judgment |
| `the_watchlist.json` | 6 | Front · Watch · Listen · Back Page | media-heavy source mixes |

Deferred: `the_archive.json` depends on saved items and unread tracking, which
do not exist yet.

Presets select by tag and type, never by alias, so they work for a brand-new
user with an empty source list.

**The Daily** is the generalist default. It must look right with any source mix
— all newsletters, all YouTube, all RSS — because most users will create one
paper and never change it.

**The Skim** is The Daily compressed: one front page, one brief page, and a
headline-only pointer module. It is the preset that tests whether the model
survives at two pages. It does, because the letters A and B still exist; a
reader who starts on The Skim and upgrades to The Daily already knows the map.

**The Weekender** is the weekly-depth preset: one full-page hero, three pages
of items with a 7-day window, two pages of features. No pointer module — a
weekly paper does not need a table of contents, because you have time to read
it.

**The Wire** is the anti-curation preset. One section, `pages` declared
dynamic, no `cap` on the section (only per-module caps). It respects the global
per-edition ceiling (see `docs/composition.md` §10) and states any overage on
the last page: *"N items over today's ceiling, oldest first,"* followed by a
compact list of the excluded items. The user may raise their own ceiling in
paper settings. The promise of The Wire is not "unlimited"; it is "nothing
hidden."

**The Watchlist** uses media-oriented modules (`grid` for video thumbnails,
`rows` for audio with play affordances). It exists to prove the renderer
branches cleanly on `media_type` and to give media-only source mixes a paper
that reads well.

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
  (see `docs/composition.md` §9). The window line is derived from the schedule,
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
- **Empty sections do not collapse.** A section that selected nothing renders
  an empty state on its page — a short notice ("Nothing new since the last
  edition") and any declared filler. The page count is unchanged; only its
  contents vary.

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
