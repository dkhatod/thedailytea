# ADR-0015: Replace reader presentation and preference contract

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed — requires owner approval before product or schema changes)
- **Date:** 2026-10-18
- **Deciders:** owner (product), agent (draft)
- **Related:** `docs/reader-rebuild-design.md`; ADR-0014 (reader state);
  `docs/layout-and-rendering.md` §5; `docs/ARCHITECTURE.md` §3

## Context

The current reader preference schema and proposed design offer two paces, a
separate 1/2-page toggle, a sliding turn and a mobile one-column reading mode.
The owner instead wants three distinct presentations of immutable composed
pages: Newspaper with a shelf and two-page spreads, Magazine with physical
page turns and no shelf, and Single page with a horizontal row overview. The
saved mode controls opening at page 1. Default zoom is an accessibility
preference; temporary zoom persists during page navigation but not between
visits unless explicitly saved. Existing `reader_prefs` rows, API clients,
and active reader work make this a migration, not just a CSS update.

## Decision (proposed)

- One reader over the unchanged frozen edition; three `mode` values
  (`newspaper`, `magazine`, `single`). No user-facing one-column renderer,
  minimap or page-count setting. Server-rendered semantic page stacking and
  print remain, including without JS.
- Persist one mode and one default-zoom preference per user, alongside
  article-reader text size and reduced-motion preference. Switching modes
  saves immediately. Temporary zoom does not change the saved default.
  Preferences remain owned by the user and exported with other user data.
- Migrate existing `reader_prefs` rows without discarding them: `pages=1` to
  `single`; `pages=2, pace=magazine` to `magazine`; `pages=2, pace=paper` to
  `newspaper`. Preserve `text_size_px` and `motion`. Remove or retire `pace`,
  `pages` and `turn` in the public preference contract after migrating
  clients. `turn=none` is **not** evidence of a reduced-motion preference;
  keep the existing `motion` setting authoritative. Backfill a neutral
  default zoom for old rows. API validation and DB constraints must agree on
  mode and allowed zoom range. A first visit with no preference chooses Single
  on a narrow viewport, Newspaper on a wide one; existing saved modes override
  width. Stale browser caches must not overwrite the server's preference.
- Retain ADR-0014's distinct `item_reads` and `item_highlights` semantics,
  per-user scoping, block-index text anchors, and retention protection.
  ADR-0015 replaces only ADR-0014's reader-prefs shape and its affected
  opening/default behavior, not its annotation or read-state invariants.
- Edition pages and placements remain immutable. Continuation cues navigate
  via stored placement targets; an article reader opens the full item version.
  Browser → SvelteKit → internal API remains the request path.

## Consequences

### Positive

- A reader's preferred mode and accessible zoom follow them across devices;
  neither a resize nor a page turn silently resets their experience.
- One presentation choice replaces coupled pace/page/turn controls.
- Frozen page layout stays the source of truth; there is no new composer mode.

### Negative

- A real preference migration, API/client update and doc reconciliation are
  required. Code expecting `pace`, `pages` or `turn` must migrate together.
- The zoom camera and double-sided magazine turn require interaction and
  reduced-motion tests, not only static render snapshots.
- Mobile page reading needs pan/zoom and a full-article overlay; there is no
  selectable one-column fallback to rely on.

### Neutral

- The no-JS semantic vertical stack is an accessibility/fallback rendering of
  stored pages, **not** the one-column mode the owner rejected.
- Future Readwise-like workflows are separate; the first article reader keeps
  highlight-plus-attached-comment only.

## Alternatives considered

- **Keep two paces and add Single as `pages=1`:** hides three different
  experiences behind coupled controls and keeps magazine-as-slideshow.
- **Browser-only preferences:** cannot follow a user across devices and is
  not reliably exportable.
- **Map `turn=none` to reduced motion:** conflates an animation choice with
  an accessibility preference that already has its own saved field.
- **Drop no-JS fallback with column mode:** violates the readable-without-JS
  and screen-reader commitments of the layout contract.

## References

- `docs/reader-rebuild-design.md` — the reader's interaction, scope and
  preference shape. It is the single owner; the earlier `docs/reader-design.md`
  is deleted.
- `docs/adr/0014-reader-state.md` — existing per-user settings, reads and
  highlights decisions; only the preference shape changes here.
- `backend/migrations/versions/20261020_0900_0008_reader_prefs.py` — existing
  persisted fields that need migration.
- `docs/composer-design.md` §8 — stored continuation destinations.
