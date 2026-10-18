# Data model

> Source of truth for: invariants, relationships in prose, retention rules.
> The concrete DDL and the ER diagram live in `docs/schema.md`.
> End-to-end interaction sequences live in `docs/user-flows.md`.

UUID primary keys, `timestamptz` in UTC. A paper's local date is derived from
the owner's timezone when composed.

## 1. Entity sketch

``` text
users ─┬─ sessions
       ├─ profiles (papers) ─┬─ profile_sources ──► sources ─┬─ source_runs
       │                     ├─ profile_item_seen            └─ items ── item_versions
       │                     └─ editions ─┬─ edition_items ──► item_versions (RESTRICT)
       │                                  └─ edition_cuts  ──► item_versions (SET NULL)
       └─ sources            jobs, plugins, instance_settings, invites, audit_log, worker_heartbeat
```

## 2. Identity and instance

- `users`: username (unique; `^[a-z0-9_]{3,}$`, lowercase, `admin` reserved;
  ADR-0001), optional email (unique when set), password hash, timezone,
  `interests` (text array), `role` (`user` | `admin`), `onboarded_at`,
  disabled flag.
- `sessions`: hashed token, user, expiry, last seen.
- `invites`: hashed token, creator, expiry, used-by.
- `instance_settings`: signup mode, default quotas. Environment variables supply
  first-start defaults.
- `audit_log`: append-only record of admin actions (actor, action, target,
  time; no content). **Admin content reads through admin routes also write a
  row here.** The row outlives its actor: `actor_id` is nullable and becomes
  `NULL` when the account is deleted, so the action, target and time survive.
  A null `actor_id` is expected, not a bug.
- `worker_heartbeat`: one row per worker with a last-beat time.

## 3. Papers

- `profiles`: user, name, `schedule` (days of week plus local time) and its
generated `schedule_schema`, `next_compose_at` (indexed; the worker polls it),
`layout` (current layout JSON) and its generated `layout_schema`, `archived_at`.
- `profile_sources`: profile, source, **alias**, priority (1 to 5), muted flag.
  Layouts reference *aliases*, never source IDs, which makes shared JSON
  portable.

## 4. Sources and the pool

- `sources`: user, plugin ID, name, `config` JSON, encrypted secrets, tags,
  enabled flag, optional `schedule_override`, `archived_at` (**soft delete**, so
  history never loses its source), `config_hash`, `allow_external_processing`
  (default false), `catalog_ref` (nullable). The unique index on
  `(user_id, plugin_id, config_hash)` is **total**, not filtered by
  `archived_at`: one row per config, ever, so refollow un-archives the existing
  row instead of guessing between archived duplicates.
- `source_state`: worker-owned fetch bookkeeping, 1:1 with `sources`: `health`,
  `consecutive_failures`, `next_fetch_at`, and the plugin's opaque `state`.
  It carries **no `user_id`** (see Invariants).
- `source_runs`: one row per ingest (see `docs/plugins.md`).
- `items`: stable identity, unique on `(source_id, external_id)`.
- `item_versions`: **append-only**. Type, schema version, title, URL, publish
  time, payload, `length_hint`, content hash, fetch time. A changed hash adds a
  version and never updates a row.

## 5. Editions

- `editions`: profile, sequential `number`, local date, compose time, trigger
  (`schedule`, `manual`, `catchup`), status (`ready` | `partial`), **frozen
  layout**, **frozen source snapshot** (aliases, plugin, settings without
  secrets, and each source's health and failure reason at compose time),
  composer version, **edition window** (`window_start`, `window_end`), and the
  per-edition `ceiling` in force at compose time.
- `edition_items`: placements in this edition. Each row is one of three
  placement types:
  - `full` — the item's primary placement. **At most one per item per
    edition**, enforced by a partial unique index.
  - `teaser` — a continuation of a `full` placement onto another page (the
    front-page jump). Carries `points_to_edition_item_id` pointing to the
    `full` placement.
  - `blurb` — a directory or pointer entry. Carries
    `points_to_edition_item_id` pointing to the `full` placement, which must be
    on a different page.

  Fields: edition, `user_id`, section key, page, module index, slot index, item
  version, placement type, `points_to_edition_item_id` (nullable, self
  reference), part (`n/N` for split placements, nullable), resolved display
  options, structured reasons.

  The item-version FK is **`ON DELETE RESTRICT`**, so retention cannot purge
  anything an edition shows. The self-reference is `ON DELETE CASCADE` — a
  pointer cannot outlive its target within the same edition. `user_id` is
  carried for scoped deletion.
- `edition_cuts`: *cut* decisions: edition, section, item version, source,
  **title and URL snapshots**, structured reasons. The item-version FK is
  `ON DELETE SET NULL`, so a "why was this cut?" record survives pruning
  without pinning the pool.

  **Cut rows are written sparingly.** Only exclusions a reader can act on are
  itemised: `cut_cap` (with `params.source` of `"section"`, `"module"`,
  `"ceiling"`, or `"dangling_pointer"`), `cut_claimed_by_section`, and
  `duplicate_of`. Items that were merely out of the section's window
  (`cut_window`) or already shown (`cut_seen`) are **counted on the edition**
  instead (`editions.cut_window_count`, `editions.cut_seen_count`). Writing a
  row for each would re-record the entire pool on every compose: with a 7-day
  window and a daily edition, an item is out-of-window roughly six times before
  it ages out. The counters also keep the "Left out" page readable, because it
  lists decisions rather than a flood of automatic noise.

**Reasons** are one versioned JSON shape
`{kind: rule|cap|window|seen|decision_model, code, params}`. A `decision_model`
reason carries question, answer, probability, confidence, provider and model,
so a future ranker needs no schema change.

## 6. Seen-once

- `profile_item_seen`: profile, item, first edition, time, and the item's
  **canonical URL** and the transform version that produced it
  (`canonical_url_version`). Keyed per *item*, not per version, so a silently
  edited article does not reappear. A section may opt out (`repeat: true`).
- A row means **"shown in a stored edition"**, not "read".
- The **window clock** is `coalesce(published_at, items.created_at)`. Never the
  fetch time: versions are pruned and re-fetched, so a fetch-based clock would
  make an old, undated item look new after every prune. Item identity is
  permanent, so it is the safe fallback.
- The stored `canonical_url` makes the seen check independent of
  `item_versions`. Duplicate detection compares it across sources, which is how
  the same article arriving from a site feed and an aggregator is shown once.

## 7. Instance-level

- `plugins`: written by the worker at startup (ID, version, manifest, load
  status, error).
- `jobs`: kind, payload, state, `run_at`, attempts, lock owner and time, last
  error, **dedupe key** (so ticks never double-enqueue). Kinds:
  `ingest_source`, `compose_profile`, `retention`, `delete_account`.
- The **catalog** of starter sources ships as versioned files in the repo
  (`docs/onboarding.md`), with no table in the MVP.

## 8. Invariants

- Editions and `item_versions` are never updated. The only deletions are
  retention and explicit user deletion. **One documented exception:** retention
  may null a pointer it no longer holds, on the three `SET NULL` edges
  (`edition_cuts.item_version_id`, `edition_cuts.source_id`,
  `profile_item_seen.first_edition_id`). Those are the only allowed updates to
  an otherwise frozen edition.
- **Placement types are structural, not editorial.** A placement is `full` if
  it is the item's primary appearance in the edition, otherwise `teaser` or
  `blurb` pointing to the `full` placement. "At most one full placement per
  item per edition" is enforced by a partial unique index on
  `(edition_id, item_version_id) WHERE placement_type = 'full'`, not by
  application code.
- **Page counts are declared, not derived.** A section's page count is a
  property of its layout, not a function of its content. Only the last section
  may declare a dynamic page template. The composer rejects a layout where a
  non-last section declares `pages: { dynamic: true }`. This is a
  composition-time invariant, not a database one.
- **Editions store the edition window, not section windows.** Section-level
  selection windows live in the frozen layout, because they are per-section and
  may differ. `editions.window_start` and `editions.window_end` describe the
  schedule-derived window and are what the masthead displays.
- Every repository query takes a `user_id` scope. There are no unscoped reads,
  and tests assert this. Every tenant-owned table carries `user_id`, and
  **composite foreign keys** to `(parent_id, user_id)` make a cross-tenant link
  impossible rather than merely untested: linking one user's paper to another's
  source is a foreign-key violation. Account deletion is one scoped
  `DELETE ... WHERE user_id = $1` per table with a "zero rows left"
  post-condition.
  - The three retention edges (`edition_cuts.item_version_id`,
    `edition_cuts.source_id`, `profile_item_seen.first_edition_id`) are
    composite too, using `ON DELETE SET NULL (column_list)` (PostgreSQL 15+).
    The null only touches the pointer, so `user_id` survives. There is no
    longer a single-column exception (ADR-0005 supersedes ADR-0003).
  - **`source_state` is the one table without `user_id`.** It is worker-owned,
    reached only through its `source_id`, and account deletion cascades to it
    from `sources`. This is deliberate, not an omission (ADR-0005).
  - `invites` is instance-level, so it is outside the scoped-delete list. Its
    `created_by` and `used_by` are `ON DELETE SET NULL`; otherwise no account
    that created or redeemed an invite could be deleted. `used_at` remains the
    durable "was used" record after `used_by` is nulled.
- **Sources belong to the user and are shared across that user's papers.** A
  source is ingested once per user. Nothing is shared between users, so one
  user's data can never appear in another's paper. Cost: two users following
  the same feed fetch it twice, mitigated by the shared fetch cache.
  `config_hash` allows a future shared ingestion layer for public sources.
- **Worker fetch state is separate from configuration.** `sources` holds what
  the user owns; `source_state` (1:1, worker-owned) holds `health`,
  `consecutive_failures`, `next_fetch_at` and the plugin's opaque `state`. A
  fetch updates only the narrow row, so it does not rewrite the wide config row
  or make `sources.updated_at` mean two different things.
  `consecutive_failures` is authoritative; `health` is derived for display.
- **Retention** (defaults configurable, 30 days): prune cut records, and prune
  `item_versions` that no edition references. **Item identity rows and
  `profile_item_seen` rows are kept**, so a feed that re-emits an old article
  cannot make it look new. Included items live as long as their edition.
  - **A version that is the latest for its item is never pruned.** The composer
    may be about to reference it, so pruning it would produce a foreign-key
    failure rather than a smaller database.
  - The **prune floor** sits above the longest permitted window plus a margin,
    for the same reason.
  - A compose that loses the race anyway (a `23503` foreign-key violation)
    retries once before failing, so retention and composition do not deadlock
    against each other.
  - **Every append-only table has a stated policy.** The registry in
    `backend/app/core/retention.py` covers the tables that pin `item_versions`.
    The retention job also owns the tables that pin nothing and would otherwise
    grow forever:

    | Table | Policy |
    | --- | --- |
    | `item_versions` | prune when no edition references it; never the latest version |
    | `edition_cuts` | prune rows older than the retention window (default 30 days) |
    | `jobs` | prune terminal rows (`succeeded`, `dead`) older than the dedupe window |
    | `source_runs` | prune older runs; keep the most recent run per source |
    | `worker_heartbeat` | delete rows whose `last_beat_at` is older than a few intervals |
    | `audit_log` | keep (append-only, small); archive by date only if it grows |
    | `invites` | delete expired **unused** rows; used rows are kept as the "who joined via which invite" record |
    | `profile_item_seen` | keep by default; prune is opt-in insurance (below) |
    | `sessions` | delete expired or revoked rows |
  - **The `profile_item_seen` prune is insurance, off by default.** The seen
    check runs *after* the window filter, so a seen row whose item is older than
    the longest permitted window plus a margin cannot change a compose outcome.
    Setting a `seen_retention_days` value enables the prune. The default keeps
    every row: at self-host scale the table stays small, and losing a row can
    make a re-emitted article appear once more. A row-count metric surfaces
    growth before it matters.
- **Derived values carry their version.** `profiles.schedule_schema` and
  `profiles.layout_schema` are generated columns; `item_versions` carries
  `content_hash_version` and, with `profile_item_seen`, `canonical_url_version`.
  A change to a normalization or hashing rule is then a backfill with a known
  scope, not a guess. `updated_at` is maintained by a `set_updated_at()` trigger
  on the six mutable tables, so it cannot drift when a repository forgets it.
- Deleting an account is an explicit job that removes editions before pool rows,
  because of the `RESTRICT` rule.
- Known limitation: media is stored as URLs, so old editions' images can break
  (see `docs/ARCHITECTURE.md`, Open items).
