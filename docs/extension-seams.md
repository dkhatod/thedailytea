---
governs: backend/app/core/retention.py backend/migrations/versions/ backend/app/plugins/
verified: 2026-12-18
---

# Extension seams

> Source of truth for: reserved seams except the historical rows in §1, the
> retention registry, the core/features split.

Principle: make the right things additive, and reserve now only what is cheap
now and painful to retrofit.

## 1. Seam table

The rows reserving `DecisionProvider` stages, layout feeds and the `Summarizer` are historical: they describe or name the previous composition direction, retired on 13 November 2026 (`docs/curated-edition-design.md` §13). The rest are live.

| Idea | Where it lives | What it needs later (additive) |
|---|---|---|
| **User context and decision-model categorization** | `DecisionProvider`, reserved in the retired legacy composer (deleted, ADR-0088 am.38; no code) | An `item_annotations` side table (item version, question, provider, model, answer, probability, confidence, optional profile ID when user-context dependent); a `user_context` field; `labels` in layout feeds |
| **Summarization for blurb and teaser modules** | A `Summarizer` interface, separate from `DecisionProvider` — a name only: no `Summarizer` symbol or `summarize(` call exists in `backend/app`; no blurb or teaser module is on this tree | A per-item cached summary keyed by item version and provider; the module falls back to first-sentence extraction when no summarizer is configured. A future blurb or teaser module would be the first consumer |
| **Catalogues and moodboards** | A feature module | `collections` and `collection_entries` that pin item versions under the same retention rule; free-form positions live in the *entry*, so the paper layout rule is untouched |
| **Agent research, discount finder, friend tracker** | Plugins (that is, sources) | New item types (`report`, `offer`, `person_update`) need no migration thanks to the open envelope. Price history comes free, since each price change is a new item version. Browser automation is a **fetch-layer capability** (`ctx.render`, ADR-0036), not a manifest field: the plugin asks for a rendered page and never holds a browser. The `capabilities` manifest field was retired — nothing read it, and a field that reserves a decision you have already made is a lie |
| **Sharing** | A feature module | A `shares` table pinning an item version, with a token and expiry, and a public read-only route |
| **A new source's behaviour** | The source's own facts adapter (`backend/app/curated/facts/adapters/`), which declares its `Capabilities` (ADR-0110) | A behaviour the engine needs — the channel as the publisher's name, its rows grouped into one line — is a flag in that module, never a name in an engine file. A source that declares nothing gets the default, so a fixture source states its behaviour with one line and no engine edit. This is not the retired plugin-manifest `capabilities` field: that one belonged to the fetch layer |
| **Community sources** | Catalog and bundle formats | A catalog loader reading several providers (built-in, local directory, later a remote index). **Code plugins never install from the web**, so the trust model holds |
| **Models folder and discovery** | `MODELS_DIR` plus `DecisionProvider` | Instance-level, like plugins. Later: suggestions and Hugging Face download |

## 2. Reserved now (all cheap)

1. Manifest fields `data_class` and `timeout_s`. `data_class` governs sharing,
   whether a hosted model may see an item, whether the fetch cache is bypassed,
   and what export strips; `timeout_s` is enforced as the fetch budget.
   `capabilities` was removed: it reserved a decision the fetch layer now owns
   (`ctx.render`, ADR-0036).
2. `sources.allow_external_processing` (default false).
3. `sources.catalog_ref` (nullable), for "update available" and attribution.
4. **A retention registry** listing every table with a foreign key to
   `item_versions`. Two tests enforce it: a fast one compares the registry to the
   Alembic migrations (fails at the `verify-fast` task gate), and a slow one
   introspects live Postgres (fails in CI). A feature cannot let retention purge
   saved or shared items. See `backend/app/core/retention.py`. The **full**
   retention matrix — including the append-only tables that pin nothing and
   would otherwise grow forever — is in `docs/data-model.md` (Invariants).
5. The `core` / `features` package split enforced by `import-linter`. A feature
   brings its own routes, services, repositories and job kinds, registered at
   startup, and talks to the rest through IDs and jobs.
6. **Rule: derived data goes in side tables keyed by item version, never into
   `item_versions`.** Item versions stay immutable.
7. **Derived value versions.** `item_versions` and `profile_item_seen` carry a
   `canonical_url_version`; `item_versions` carries `content_hash_version`;
   `profiles` carries a generated `schedule_schema`. A future change to a
   normalization, hashing or schedule rule is a backfill scoped by version, not
   a silent reinterpretation of every stored row (`docs/adr/0005`).
8. **`Summarizer` seam (name only).** Unimplemented, and no `Summarizer`
   symbol or `summarize(item)` call exists in `backend/app`; the blurb and
   teaser modules it was named for are not on this tree. The intended
   implementation is a rule-based extractor (first sentence, or the source's
   own summary if the plugin captured one); the seam exists so a future model
   implementation does not change its module or schema. Do not fold this into
   `DecisionProvider`: summarization is content, not a decision, and its
   caching and provenance rules differ.

## 3. Deliberately not reserved

Each of the following is an ordinary change later, not a seam. Do not build an
interface for it now.

- Tables for collections, shares and annotations.
- A shared `entities` table.
- **Composer pipeline stages.** The stage list is closed. A new stage is a core
  change with an ADR. (Pagination and pointer resolution were added as stages
  in the schema-2 design; see `docs/decisions.md` #21. They are core stages,
  not seams.)
- **Ranker I/O.** Rankers stay pure and do no I/O in the MVP. Model calls go
  through the reserved `DecisionProvider` stage.
- **Layout `style` values and look names.** Both sets are closed. A block's
  `style` is a **role**: `lead`, `story`, `brief`, `rail`, `panel`. How a block
  prints is its **look**: `story`, `brief`, `line`, `row`, `tile`, `agenda`,
  `contents`. For the current page language see [the engine](composition-engine.md).
  A new role or a new look is a
  core change with an ADR and a page-contract unit. Plugin-supplied renderers
  are the future path, and they are deferred.
- **Plugin upload from the web.** Plugin code installation stays operator-only
  on the filesystem. The admin UI only enables or disables a loaded plugin.
- **Page-mode geometry.** Page dimensions, the 12-column grid scoped to a page,
  and the last-section-may-be-dynamic rule are core layout facts, not seams.
  Changing them is an ADR.

## 4. Decisions recorded

- **Items nobody fetched** (saved links, pasted notes, manual sources) go
  through a first-party `manual` plugin, a "Saved by me" source, so every item
  keeps a source and a version. Not in the MVP, but nothing special-cases a
  source-less item.
- **Sharing scope:** within one instance first, a public read-only link later.
  Cross-instance federation is not planned. Only `public` data-class sources
  would ever be shareable.
- **Decision-model hosting:** self-hosted models from `MODELS_DIR` are the
  default path. A hosted provider receives item content only for sources that
  opt in. Model files can run code on load in some formats, so docs prefer safe
  formats, and the operator is trusted as with plugins.
- **Image caching** is required before moodboards, since a board of broken
  images is useless.
- **Admin content access:** admins can read any user's content. Reads through
  admin routes are logged to `audit_log`. This matches the self-hosted support
  model. See `docs/auth-and-api.md`.
