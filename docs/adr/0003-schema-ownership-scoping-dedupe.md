# ADR-0003: Schema review — ownership split, scoped indexes, URL dedupe, queue hygiene

- **Status:** accepted
- **Date:** 2026-10-09
- **Deciders:** dkhatod (decisions 1–3), agent (decision 4, delegated)
- **Related:** TASK-0004 (baseline migration), TASK-0005 (implementation),
  docs/schema.md, docs/data-model.md, docs/composition.md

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
