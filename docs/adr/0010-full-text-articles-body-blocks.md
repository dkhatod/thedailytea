# ADR-0010: Full-text articles — structured body blocks in the RSS plugin and editions API

- **Status:** accepted
- **Date:** 2026-10-14
- **Deciders:** dkatod (design: dkatod + AI agent)
- **Related:** issue #30, issue #18 (reader, in flight), issue #10, issue #24,
  issue #33 (feed full-content checker, follow-up), ADR-0009,
  docs/plugins.md §2-3, docs/composition-engine.md, docs/auth-and-api.md §4,
  docs/data-model.md §5-8

## Context

The Reader (issue #18) is built for full text: its article renderer draws a
`body` when present and falls back to the summary. But a real edition today
shows headlines only, for two reasons:

1. The RSS plugin cuts the feed's `description` to 500 characters and never
   reads `content:encoded` (RSS) or `content` (Atom), so the full post body is
   discarded at ingest.
2. `GET /v1/editions/{id}` returns only `section_key`, `position`, `title`,
   `url`, `reasons` per item — no type, date, source name, summary, body,
   author, or image.

The `item_versions.payload` column is JSONB and free-form, and the content-hash
allowlist (`STABLE_FIELDS` in `backend/app/composition/versions.py`) already
lists `body` — the schema anticipated this change. No migration is needed.

Substack was verified live (Oct 2026): its RSS 2.0 feed carries the full post
in `content:encoded` (HTML, ~6.5 KB for a typical post), a short
`description`, `dc:creator`, `pubDate`, `link`, `guid`. Substack is the MVP
target and it works.

**Copyright (decided):** we store and show the full text. The application is
self-hosted; the user chose the source; this is personal reading, not
redistribution.

**Dependency on the reader branch (decided):** the reader is unmerged and its
author is reworking it; it will take a while to land. This ADR covers the
backend half on `main`. The frontend mapping is a small follow-up done after
the reader merges, re-checked against whatever its rework produces. The block
schema below must be communicated to the reader author.

## Decision

### 1. The RSS plugin emits the full body as structured blocks

The plugin reads `content:encoded` (RSS) or `content` (Atom) and converts the
HTML to a list of **structured blocks** stored as `payload.body`:

```json
"body": [
  { "kind": "paragraph", "text": "Full paragraph text." },
  { "kind": "heading", "level": 2, "text": "A section" },
  { "kind": "image", "url": "https://…", "alt": "optional" },
  { "kind": "list", "ordered": false, "items": ["one", "two"] },
  { "kind": "quote", "text": "A block quote" },
  { "kind": "code", "text": "monospaced text" }
]
```

- Blocks are in document order; images keep their position in the article.
- Six kinds, closed set: `paragraph`, `heading` (1-6), `image`, `list`
  (nested lists flatten to one level), `quote`, `code`.
- Conversion is a walk over the HTML parsed with the standard library's
  lenient `html.parser.HTMLParser`. No new dependency. (Not `ElementTree`:
  real feed bodies are not well-formed XML — a live Substack post fails
  `ElementTree` on a bare `&`. `html.parser` tolerates that, and it decodes
  entities.)
- Atom `content` may be `type="xhtml"` (a namespaced `<div>` document);
  extract its text content before the same walk.
- Inline formatting (bold, italic, links) is flattened to plain text: link
  URLs are dropped in the MVP. Text whitespace is collapsed; entity
  references are decoded by the parser.
- `div`, `section`, `article`, `span` and similar wrappers are transparent:
  recurse into them. Empty blocks are dropped.
- `payload.summary` is unchanged: the 500-char description. It serves the
  card/lead preview.
- `payload.image` is the first `image` block in the body (`{url, alt?}`),
  present only when the body has an image. It serves the card/lead figure.

### 2. Full content only: no body, no item

An entry without a parseable full body is **not emitted** as an item:

- RSS entry with no `content:encoded` → dropped.
- Atom entry with no `content` → dropped (a `summary`-only Atom entry is not
  a full article).
- `content:encoded` present but not parseable as XML/HTML → that entry is
  dropped, the rest of the feed still produces items (fail small: one broken
  entry never fails the run).

Nothing downstream (rankers, composition, API, reader) special-cases
missing bodies.

### 3. The editions detail endpoint carries the reading fields

`EditionItemEntry` (`backend/app/schemas/editions.py`) grows:

| field          | type                     | source                                   |
|----------------|--------------------------|------------------------------------------|
| `type`         | `str`                    | `item_versions.type`                     |
| `published_at` | `datetime \| None`       | `item_versions.published_at`             |
| `source`       | `str \| None`            | `frozen_sources[alias].name`, alias from the item's `matched_feed` reason; falls back to the alias |
| `summary`      | `str \| None`            | `payload.summary`                        |
| `body`         | `list[dict] \| None`     | `payload.body`                           |
| `author`       | `str \| None`            | `payload.author`                         |
| `image`        | `dict \| None`           | `payload.image`                          |

- One endpoint, full payload. An edition is at most a few hundred KB; the
  response is immutable-cached with an ETag derived from the body, so the
  cache self-heals when the shape changes. No lazy/per-item endpoint.
- Source-name resolution happens in Python over the already-fetched
  `reasons` and `frozen_sources` JSONB; no new join.
- `GET /editions/{id}/cuts` is unchanged (title/URL snapshots only).
- The OpenAPI spec and the generated frontend client regenerate
  automatically (doc trigger: auto).

### 4. Scope

- **In:** plugin body extraction + conversion, payload fields, API fields,
  tests.
- **Out:** the reader frontend (follow-up after issue #18 merges), the feed
  full-content checker (issue #33), inline links, image downloading,
  Markdown export, per-item endpoints, any schema migration.

## Consequences

### Positive
- Substack posts are readable in full, in reading order, with headings,
  images in place, lists, quotes and code.
- Zero new dependencies on either side of the stack; the plugin stays
  stdlib-only inside its boundary.
- No migration: `payload` is JSONB, `body` is already a stable hash field, so
  a body change correctly triggers a new `item_version`.
- The closed block set is trivial to render (each kind maps to one fixed
  element) and carries no XSS surface: the reader renders text and fixed
  tags, never raw HTML.

### Negative
- Feeds whose posts are description-only (many personal blogs) produce no
  items until issue #33 tells the user why.
- Inline links are lost; a post that references a tweet keeps the tweet's
  text but not its URL.
- The editions response grows from a few KB to a few hundred KB per edition.

### Neutral
- The reader branch must adopt the block schema; its current `body: string[]`
  assumption is superseded by this ADR.
- Older editions composed before this change have no `body` in their
  payloads; the reader falls back to the summary for them, as it does today.

## Alternatives considered

- **Plain paragraphs (`body: string[]`):** what the reader branch assumes
  today. Loses headings and image placement. Rejected after discussion:
  images mid-article (tweets, inspiration) must stay in place.
- **Markdown (`body: str`):** preserves formatting and placement as text, but
  the reader would need a Markdown renderer *plus* a sanitiser (rendered
  Markdown is an XSS surface) — two new frontend dependencies for a benefit
  (text-format body) that has no current consumer. Rejected; revisit if the
  body is ever exported, diffed, or fed to an LLM.
- **Store HTML and sanitise at render time:** pushes the security boundary
  into the reader and makes the frozen edition depend on renderer behaviour.
  Rejected.
- **Fall back to the description as a short body:** rejected — an excerpt
  undermines the point of the project (decided with the owner).
- **Per-item lazy endpoint for the body:** machinery the MVP does not need;
  the full-payload response is cached and immutable. Rejected for now.

## References

- Live Substack feed inspection, 2026-10-14 (Interconnects: `content:encoded`
  present, `enclosure` empty, images inline in the body HTML).
- `plugins/rss/rss/__init__.py` (current summary-only extraction).
- `backend/app/api/v1/editions.py`, `backend/app/schemas/editions.py`.
- `backend/app/composition/versions.py` (`STABLE_FIELDS`).
- Reader branch `ISSUE#18`: `frontend/src/lib/renderers/Article.svelte`,
  `frontend/src/lib/layout/adapt.ts`.
