# Layout and rendering

> Source of truth for: layout JSON schema, renderer registry, print, sharing.

A layout is JSON, validated by a versioned schema. The composer reads its
selection fields, and the renderer reads its presentation fields.

## 1. Layout shape

``` json
{
  "schema": 1,
  "name": "Weekday morning",
  "sections": [
    { "key": "lead", "title": "Top story", "span": 8, "style": "lead",
      "feed": { "tags": ["tech"], "types": ["article"] },
      "window": "24h", "rank": "source_priority", "cap": 1 },

    { "key": "deliveries", "title": "Arriving today", "span": 4, "style": "list",
      "feed": { "aliases": ["parcels"] },
      "window": "today", "repeat": true, "empty": "Nothing arriving today." },

    { "key": "music", "title": "New releases", "span": 12, "style": "grid",
      "feed": { "types": ["release"] }, "window": "7d", "rank": "newest_first", "cap": 6,
      "display": { "release": { "show_cover": true } } }
  ]
}
```

## 2. Rules

- **Grid:** 12 columns. Each section takes a `span` of 1 to 12. Sections sit in
  layout order. Consecutive sections whose spans fit share a row (8 + 4 above).
  There is no dense packing and no positioning. DOM order, reading order and
  layout order are identical. **The 12-column flow grid is the MVP grid.** It
  is not an extension point.
- **Narrow screens:** every section becomes full width, order preserved.
- **`style` is a closed enum** in the MVP: `lead`, `list`, `grid`, `compact`.
  An unknown `style` falls back to `list`. New styles are a core change.
- **Unknown keys on save:** rejected. The user is editing in this instance.
  Errors are loud.
- **Unknown keys on import:** accepted, dropped, and reported. A bundle from a
  newer instance must not fail. The import response lists what was omitted.
- **Validation:** layouts migrate forward on read, so frozen layouts in old
  editions always render.

## 3. Presets

Ship as layout files in the repo: `front_page`, `single_column`, `compact`.
They select by tag and type, never by alias, so they work for a brand-new user.
Choosing one copies it into the paper, and from then on it is the user's own
JSON.

## 4. Rendering

- **Renderer registry** keyed by item type and schema version. Each renderer
  declares an option schema, and the settings UI is generated from it ("show
  cover art" appears wherever a section contains releases). MVP renderers:
  `article`, `release`, `status_event`, plus the generic fallback (title, link,
  source, date, summary if present).
- **Editions render from their frozen layout** and `edition_items`, so a past
  edition looks identical years later.
- **Server-rendered.** An edition is fully readable without JavaScript. JS
  serves settings and previews only.

## 5. Chrome (MVP)

- Masthead with paper name, edition number and date.
- Footer with an item and source count and a plain **end-of-paper marker**.
- A native `<details>` "why is this here?" disclosure on each item, rendered
  from its reasons.
- A collapsed **"Left out"** page at the end, built from `edition_cuts`.
- Previous and next links, plus a per-paper history list by date. The list is
  a sidebar in the reader toolbar: it opens in place and links to each edition.
  The newest page of editions loads with the reader, so it works without
  JavaScript; when older editions are left out, the sidebar says so.

## 6. Print

The same page with an `@media print` stylesheet and a Print button; no separate
view. It sets `@page` margins, uses `break-inside: avoid` on items and
`break-after: avoid` on section headers, hides app chrome and the "why"
controls, and prints each link's domain beside the item.

## 7. Accessibility and feel

Semantic HTML with correct heading order, keyboard access,
`prefers-reduced-motion` respected, light and dark themes through CSS variables,
and a serif-led newspaper typographic scale. Theme and typography are
**per-user settings, not part of shared layout JSON**.

## 8. Customization (MVP)

A preset picker; a section editor with forms for title, span, cap, window, feed
and display options (reordering by up/down buttons); and a **raw JSON editor**
with live schema validation and **dry-run preview**.

## 9. Sharing

A **bundle** is a layout plus source definitions keyed by alias. Config fields
marked `secret` or `personal` are stripped on export. Import validates the
bundle and shows what will be created and what was omitted. A source whose
plugin is not installed is created disabled, with the reason shown. The import
response **names the missing plugin**, so the user knows what to install.

## 10. Deferred

Expandable panels (needs a design discussion to avoid dashboard creep),
drag-and-drop, free-form positioning, plugin-supplied renderers.
