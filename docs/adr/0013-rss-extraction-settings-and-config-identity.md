# ADR-0013: Per-source RSS extraction settings, and config identity vs. settings

- **Status:** accepted; the API and UI parts are superseded by ADR-0014
  (`PATCH /v1/sources/{id}/extraction` and the `/home` checkboxes are
  replaced by the schema-driven settings page). The extraction semantics and
  the identity-vs-settings rule stand.
- **Date:** 2026-10-20
- **Deciders:** Andy Chang
- **Related:** TASK-AC0001, docs/adr/0010-full-text-articles-body-blocks.md,
  docs/data-model.md §4, docs/plugins.md §1 §4

## Context

The user story: *"As a user, I would like to be able to customize what
content is extrapolated from a source (RSS)."* Scoped (with the user) to
which parts of each article are pulled out — full text vs. a summary only,
and whether images are included — editable any time after the source is
added, affecting only future fetches.

Two things already depend on the shape of `sources.config`:

1. **Identity.** `(user_id, plugin_id, config_hash)` is a total unique index
   — the mechanism that makes re-following the same feed reuse the same row
   (docs/data-model.md §4). `config_hash` was computed from the whole
   `config` dict.
2. **Versioning.** `item_versions.content_hash` is computed from a fixed set
   of payload fields (`STABLE_FIELDS` in `app/composition/versions.py`,
   including `body` and `summary`), which decides whether a fetch writes a
   new version.

Putting extraction settings inside `config` without changing (1) would mean
editing a setting changes `config_hash`, which the dedup index reads as "a
different source" — silently forking that feed's item-pool history.

## Decision

- **`config` holds both identity and settings; `config_hash` must not.** A
  new pure function, `identity_config(config)`, in
  `app/core/sources/__init__.py`, returns only the fields that identify
  *which feed this is* — today just `{"url": ...}` for RSS. `config_hash` is
  always computed as `config_hash(identity_config(config))`, never
  `config_hash(config)` directly. This is the general rule for every future
  plugin, not an RSS special case: each plugin's identity subset is declared
  explicitly, never inferred from whatever keys a config dict happens to
  have.
- **Two RSS config keys, both optional, both defaulting to today's
  behavior:** `full_text` (default `true`) and `include_images` (default
  `true`). A source with neither key — every source that existed before this
  ADR — is unaffected.
- **A conditional, narrow override of ADR-0010 §2.** That ADR's "full content
  only: no body, no item" rule still applies exactly as before whenever
  `full_text` is true (the default). It is skipped only for a source
  explicitly set to `full_text: false`, which emits a summary-only item
  instead of dropping it. The rule is not reversed, just made conditional.
- **A summary-only item omits the `body` key entirely — it is never set to
  `[]`.** `app/api/v1/editions.py` reads `payload.get("body")` (→ `None`
  when absent) into a nullable field, and the reader's existing fallback in
  `frontend/src/lib/renderers/Article.svelte` —
  `item.body ?? (item.summary ? [one paragraph] : [])` — only triggers on
  `null`/`undefined`, not on `[]`. Omitting the key makes a summary-only
  article render its summary as the body, through a fallback that already
  existed, with no renderer change.
- **`include_images: false` strips images from both places they can appear**:
  the top-level `payload.image` (the lead image) and any `image`-kind blocks
  inside `payload.body`. One source of truth: the per-source field list is
  filtered once, in `_rss_item`/`_atom_entry`, before `_item()` builds the
  payload — `_item()` itself needed no new parameter, since its existing
  "first image block in body" scan naturally finds nothing once image blocks
  are already filtered out.
- **Editable any time, via a real update path**, not a bigger add-form:
  `PATCH /v1/sources/{id}/extraction` (partial — either field may be
  omitted, leaving the other setting as it was), backed by
  `SourceRepository.update_config()`, which merges a patch into `config` and
  never touches `config_hash`. The Add-a-Substack flow is unchanged;
  settings are always edited after the fact.
- **A changed setting affects future fetches only.** Nothing already stored
  (`item_versions`, `editions`) is rewritten — the invariant holds simply
  because this story never updates either table, only inserts.

## Consequences

### Positive
- A user can get a shorter, image-free paper per source, without losing that
  source's history or forking it into a second row.
- The identity/settings split is now a documented convention other plugins
  can follow instead of re-deriving.

### Negative
- **Toggling `full_text` changes more than it has to.** Because `body` is in
  `STABLE_FIELDS`, re-fetching an item whose *underlying content hasn't
  changed* still writes a new `item_version` the first time it's fetched
  after the toggle — the payload shape changed (the key appears or
  disappears), so the hash changes. This is expected and harmless (the old
  version is never rewritten), but it means a toggle can produce a burst of
  "new" versions that aren't really new content.
- **Toggling `include_images` alone may not visibly do anything until some
  other stable field changes.** `image` is not in `STABLE_FIELDS` (a
  pre-existing property of the hashing design, not introduced here), so if
  title/body/summary/url/published_at are otherwise unchanged, no new
  version is written and the stored (old) version — image included or not —
  keeps being read. Not fixed here: changing `STABLE_FIELDS` is a separate,
  broader content-hash policy decision.
- `plugins/rss/config.schema.json` is extended with the two new fields, but
  — as before this ADR — nothing in the backend actually loads or enforces
  that file against a submitted `config`. It remains a UI-hint artifact,
  not a validator. Fixing that is out of scope here.

### Neutral
- `sources.config` now routinely holds settings a plugin's identity doesn't
  care about. This was always schema-legal (`config` is just a JSON object);
  this ADR is what makes it a deliberate pattern rather than an accident.

## Alternatives considered

- **A second column for settings, separate from `config`:** would need a
  migration and still need an identity/settings split inside that new
  column for the next plugin's needs — no simpler, and the schema change is
  unnecessary since `config` already allows arbitrary object shape.
- **Recompute `config_hash` over the whole config but exclude settings keys
  by name at the call site:** rejected in favor of an explicit
  `identity_config()` allowlist — a denylist silently includes any new key
  added later unless someone remembers to exclude it; an allowlist fails
  safe.
- **Re-fetch and reprocess stored items when a setting changes:** rejected
  with the user before planning — it would rewrite history the immutability
  invariant exists to protect, for a feature whose whole point is "future
  fetches only."
- **A generic `PATCH /v1/sources/{id}` with a discriminated body:** deferred
  until a second plugin actually needs editable settings; one plugin does
  not justify the discrimination machinery yet.

## References

- `backend/app/core/sources/__init__.py` (`identity_config`)
- `backend/app/core/sources/extraction.py` (`extraction_patch`, defaults)
- `backend/app/repositories/sources.py` (`SourceRepository.update_config`)
- `backend/app/services/sources.py` (`update_source_extraction`,
  `extraction_fields`)
- `backend/app/api/v1/sources.py` (`PATCH /v1/sources/{id}/extraction`)
- `plugins/rss/rss/__init__.py` (`_rss_item`, `_atom_entry`, `_item`)
- `backend/tests/test_source_extraction_db.py`
