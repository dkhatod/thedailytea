# ADR-0079: Account archive discovery

- **Status:** accepted by owner for the contract direction and loaded-edition unread scope
- **Date:** 2026-12-01
- **Deciders:** paper owner
- **Related:** TASK-PG0042; `docs/adr/0010-full-text-articles-body-blocks.md`; `docs/adr/0020-a-front-page-teaser-points-inside.md`

## Context

The Archive needs account-wide historical editions, bounded month and page reads, real counts, and search over printed headlines and sources. The current list at `GET /v1/profiles/{id}/editions` is scoped to one paper and accepts only a cursor and limit. Its summaries expose item count but not headline, source, reading time, date grouping, totals, or monthly counts. Edition details contain printed item metadata, but downloading every detail or traversing every historical page cannot provide bounded search and aggregation.

The checked-in repository exposes `GET /v1/profiles/default`, not the papers collection described in the request. Its `PaperOut` contains only ID and name. `docs/adr/0078-google-news-sources.md` concerns Google News, not a papers collection. The existing reader also resolves edition numbers by scanning at most five pages of 100 summaries; an older edition may exist but its reader URL may fail.

Read state stays browser-local. The owner chose unread counts and filtering limited to editions loaded in the browser, with that scope made clear in the interface. Markers never leave the browser. The owner also authorized the backend and reader lookup changes needed for old links.

## Decision

No schema change, migration, new dependency, or development database access is authorized.

1. Expose the owned papers collection with stable ID, name, and optional appearance accent and style with server defaults. Define validated appearance values and their accessible rendering separately from article content. Preserve existing per-paper authorization. Do not infer a paper's appearance from a mockup.
2. Add an account-scoped archive read contract with bounded cursor pages, optional paper and date-range filters, and literal headline/source search restricted to stories actually printed in each edition. Return a stable order with a deterministic tie-breaker and cursors bound to the query. Return an exact filtered result count, total archive count, oldest available date, and monthly counts through bounded aggregation rather than transferring all editions. Archive dates are UTC calendar dates of the composition instant; use UTC for ranges, counts, and calendar grouping.
3. Return each edition's stable ID, paper ID, number, composed instant, archive date, distinct printed story count, and nullable lead headline and source from its immutable printed content. Do not substitute current source metadata or fabricated text when frozen metadata is unavailable. Reading time is an estimate of distinct printed story text at 200 words per minute, rounded up; omit it when usable printed text is unavailable.
4. Provide a bounded, ownership-scoped lookup by paper ID and edition number for the existing reader route so old archive links do not depend on scanning a fixed number of list pages. Keep old editions immutable.
5. Keep edition-opened markers in browser storage using the existing key and its unknown-storage behavior. Do not send read markers to the backend, persist them server-side, or equate them with article read marks. Unread counts and filters cover only editions already loaded in the browser and must be labeled accordingly.
6. Historical weather remains browser-side, uses the currently saved location, is optional, and is not part of the edition contract. A historical glyph describes the current saved place, not the place where the edition was printed or read.

## Consequences

### Positive

- The Archive can request real historical data by month or page and search printed content without downloading whole editions.
- Stable, scoped lookups keep older reader links reachable without changing edition snapshots.

### Negative

- New cross-layer contracts and potentially database indexes need review, ownership tests, query-plan measurement, and OpenAPI/client updates. Any schema change or migration needs separate owner approval.
- Historical content may lack a usable lead, source, or reading-time basis. Those fields must remain absent rather than invented.
- Unread totals and filters cover only loaded editions, not the whole archive.

### Neutral

- The owner authorized the contract and reader lookup changes. A migration, schema change, dependency, and development database access still need separate approval. Existing item-level read APIs remain separate.

## Alternatives considered

- **Scan all edition pages and fetch each detail in the browser:** rejected; work and transfers grow with total history and violate bounded loading.
- **Use `/items/search`:** rejected; it searches saved items that may never have appeared in an edition and does not identify printed edition matches.
- **Present loaded pages as the whole archive:** rejected; unread state alone is explicitly scoped to loaded editions and labeled.
- **Store edition read state on the server:** rejected by the request's browser-local privacy constraint.

## Verification required before acceptance and implementation

Test two-account isolation, boundary dates and timezones, stable pagination under ties, search against printed rather than merely saved content, distinct story counts, nullable historical metadata, month totals, empty and error cases, and reader resolution beyond 500 editions. Verify that read state never leaves the browser. Measure representative aggregate and search queries. Browser tests must exercise the requested views, loading and failure recovery, local unread behavior, accessibility, and missing-location weather.

## References

- `backend/app/api/v1/editions.py`, `backend/app/schemas/editions.py`, `backend/app/repositories/editions.py`
- `backend/app/api/v1/sources.py`, `backend/app/repositories/profiles.py`
- `frontend/src/lib/paper/editionViews.ts`, `frontend/src/lib/server/editions.ts`
- `docs/mockups/archive/archive-lab.html`
