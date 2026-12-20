# ADR-0003: Schema review — ownership split, scoped indexes, URL dedupe, queue hygiene

- **Status:** accepted, with revisions 2026-10-09 (external review); superseded
  in part 2026-10-12 by ADR-0005 (baseline squash and invariant fixes)
- **Date:** 2026-10-09
- **Deciders:** dkhatod (decisions 1–3), agent (decision 4, delegated)
- **Related:** TASK-0004 (baseline migration), TASK-0005 (implementation),
  docs/schema.md, docs/data-model.md, docs/composition-engine.md

## Context

A full review of the 19 live tables (verified against the Supabase and local
databases) against the seven core principles found four weaknesses:

1. **Mixed ownership.** `sources` holds user-owned definition (config, secrets,
   name, tags) and worker-owned operational state (health, consecutive_failures,
   next_fetch_at, plugin `state`) in one row. Bundle import/export wants only
   definitions; worker crash-recovery wants to reset only state.
2. **No `user_id` on hot tables.** The invariant "every repository query takes
   a `user_id`" currently requires `item_versions → items → sources` and
   `edition_items → editions → profiles` joins to scope a query.
3. **Source-scoped item identity.** The same URL arriving via two of a user's
   sources produces two `items`; `profile_item_seen` keys on `item_id`, so the
   article can appear twice and no stored data can explain why.
4. **`jobs` has no enforced dedupe and no terminal cleanup policy.**

The frozen-snapshot parts of the schema (`editions`, `edition_items`,
`edition_cuts`, append-only `item_versions`, the RESTRICT/SET NULL retention
contract) were reviewed and kept as-is.

## Decision

Four changes, in this order. All are additive and guarded migrations; no
existing data is rewritten except backfills noted.

1. **Split `sources` into definition + state.** New `source_state` table,
   1:1 with `sources`, PK `source_id`, worker-owned: `health`,
   `consecutive_failures`, `next_fetch_at`, plugin `state` JSONB. Columns move
   out of `sources`; the `sources_due_idx` partial index moves to
   `source_state`. `schedule_override` stays on `sources` (it is user
   configuration, not worker state). `profiles.next_compose_at` stays in
   `profiles` for now: it is one derived column, not an ownership violation —
   revisit if the scheduler grows.
2. **Denormalize `user_id` into the frozen tables.** `items`, `item_versions`,
   `editions`, `edition_items`, `profile_item_seen` each gain
   `user_id UUID NOT NULL` with an index prefixed by `user_id`. Written once at
   insert; never updated, so append-only is preserved. Scoping becomes an
   index prefix. The join path remains for verification queries and tests.
3. **Cross-source URL dedupe.** `item_versions` gains `canonical_url TEXT NOT
   NULL` (normalize: lowercased host, strip tracking parameters) plus a
   non-unique index `(user_id, canonical_url)`. The composer's seen filter
   consults it; a cut reason `duplicate_of` (kind `rule`) names the source the
   item was first seen through, satisfying "why am I here?" in both directions.
4. **Queue hygiene.** Partial unique index on `jobs (dedupe_key)`
   `WHERE state IN ('pending','running') AND dedupe_key IS NOT NULL` — the
   dedupe invariant is now enforced by the database. Terminal-job cleanup is
   a stated retention rule (prune `succeeded`/`dead` older than the dedupe
   window) to be implemented together with the retention job; not a schema
   change.

## Revisions (external review, 2026-10-09)

The review accepted the direction and corrected three specifics. Recorded
here so the ADR matches what will ship (full DDL in TASK-0005 §6, revised):

1. **Decision 2 mechanism.** The justification moves from performance to
   tenant safety: composite FKs make a user-profile mismatch *impossible*,
   and account deletion becomes one `DELETE … WHERE user_id = $1` per table.
   Tables covered: `items`, `item_versions`, `editions`, `edition_items`,
   `profile_item_seen`, plus `profile_sources`, `edition_cuts`, `source_runs`
   (NOT NULL) and `jobs` (nullable — scopes the 202+job polling endpoint). An
   asymmetry remains: `edition_cuts.item_version_id` keeps a plain SET NULL FK
   because a composite FK's `ON DELETE SET NULL` would also null `user_id`;
   cross-user links there are impossible by construction (scoped pool) and
   asserted by scoping tests.

   > **Superseded 2026-10-12 (ADR-0005).** That asymmetry is gone. PostgreSQL
   > 15 added `ON DELETE SET NULL (column_list)`, and the project runs
   > PostgreSQL 17, so a composite FK can null only the pointer and keep
   > `user_id`. All three retention edges now use it. The "cannot express"
   > reasoning above was correct only for PostgreSQL < 15.
2. **Decision 3 fixes.** `canonical_url` is nullable (`status_event` items
   have no URL); it is copied into `profile_item_seen` at write time (indexed
   `(profile_id, canonical_url)`) so the seen check survives later URL changes;
   `repeat: true` sections skip the duplicate check; unfollow-then-refollow
   restores the archived source by `config_hash` instead of minting new rows.
3. **Decision 4 (dedupe) added.** `jobs` gains `user_id` and `result jsonb`;
   `failed`/`dead` semantics documented; `UNIQUE (user_id, plugin_id,
   config_hash) WHERE archived_at IS NULL` activates `config_hash` and powers
   restore-on-refollow.

Rejected in review: removing the reserved `allow_external_processing` and
`catalog_ref` columns (both are cheap seams for stages that docs name
specifically) and UUIDv7 (PG17 target; revisit at volume).

## Revision 2 (long-term review, 2026-10-12)

ADR-0005 records the second review and the squash into one baseline. It changes
four things this ADR decided:

1. **All retention edges are composite.** `edition_cuts.item_version_id`,
   `edition_cuts.source_id` and `profile_item_seen.first_edition_id` use
   `ON DELETE SET NULL (column_list)`. The asymmetry documented above was a
   PostgreSQL < 15 limitation.
2. **`config_hash` uniqueness is total.** The `WHERE archived_at IS NULL`
   predicate allowed two archived rows to share a hash, which made
   restore-on-refollow ambiguous. The index is now
   `UNIQUE (user_id, plugin_id, config_hash)` with no predicate.
3. **`invites` no longer blocks account deletion.** `created_by` and `used_by`
   are `ON DELETE SET NULL`.
4. **Derived values are versioned.** `canonical_url` and `content_hash` gained
   `*_version` columns; `schedule` gained a generated `schedule_schema`.

`source_state` remains the only tenant-owned table without `user_id`, now
documented as a deliberate exception rather than an unstated one.

## Consequences

### Positive

- One row, one owner: a wedged worker corrupts a resettable state table, not a
  user definition row. Bundle export becomes the definition row.
- Scoped reads stop paying 3-hop joins on every hot query.
- "Why did I see that twice?" is answerable from stored data, not display-time
  guessing — the transparency principle applied to the pool.
- Double-enqueue is impossible, not merely unlikely.

### Negative

- `source_state` costs one 1:1 join in the ingest hot path; mitigated by the
  hot queries joining on `source_id` directly.
- `user_id` duplicates information the joins already imply; a test must assert
  the copies agree with the join path (existing scoping tests cover this).
- Canonicalization is a defined transform, so a normalization change alters
  dedupe behavior; the transform is versioned in code and unit-tested.
- The `sources` split touches the ingest write path (repositories), a `gated`
  seam; this ADR is the review record for that change.

## Rejected alternatives

- **Keep `sources` unified, document the boundary.** Cheapest, but the bundle
  feature and crash-recovery both land in the MVP and would then fight the
  table shape.
- **Composer-only dedupe without a schema column.** Works, but the cut reason
  cannot name the other source, and seen-state across sources stays
  unrecoverable from stored data.
- **Unique constraint on `items (user_id, canonical_url)`.** Rejected: two
  sources legitimately produce two `items` for one URL; the duplicate is
  reported, not merged.
