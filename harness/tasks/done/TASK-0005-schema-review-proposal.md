---
id: TASK-0005
title: "schema: full context + issue proposal for external review"
owner: "dkhatod"
branch: "task-0005-schema-review-proposal"
status: IN_PROGRESS
subproject: "foundation"
depends_on: ["TASK-0004"]
created: "2026-10-09"
updated: "2026-10-09"
---

# TASK-0005 — Schema review: full context, issues, proposal

> **To the reviewer (human or AI):** this file is self-contained. Sections 1–3
> give you the project, its invariants, and the complete live schema. Sections
> 4–6 are our review findings and the changes we have decided. Section 7 lists
> what we specifically want challenged. You do not need the repository to
> review this; the repo map in §8 tells you where each fact lives if you want
> to go deeper.

## 1. The project

**The Daily Tea** is a finite, transparent, user-configured, self-hostable,
newspaper-style aggregator. Each user configures RSS/API-style *sources* and
one or more *papers* (profiles) with a *layout* (sections, spans, caps, time
windows, rankers). A background worker ingests sources, and a deterministic
*composer* builds one **edition** per paper per slot: a frozen, finite
snapshot of items with structured reasons for every inclusion and exclusion.
The browser reads server-rendered editions plus a "Left out" page. No infinite
scroll, no live widgets — an edition has an end.

Seven principles, in priority order:

1. **Finite** — an edition has an end. No infinite scroll, no live widgets.
2. **Transparent** — every item answers "why am I here?", every omission
   "why was I left out?". The answer must be *stored data*, never a
   display-time guess.
3. **User-configured** — sources, schedule, layout are user-owned JSON.
4. **Fail small** — a failing source degrades its own slot, never a run, an
   edition, or another user.
5. **Self-hostable, no lock-in** — plain Postgres, own auth, no required
   third-party service.
6. **Extensible without rewrites** — new source types, rankers, features are
   additive.
7. **Lean** — few dependencies; reserve only what is cheap now, painful to
   retrofit.

### Hard invariants (schema-level)

- **Repo scoping.** Every repository query takes a `user_id`. No unscoped
  reads. Nothing is shared between users; one user's data can never appear in
  another's paper. (Cost, accepted: two users following the same feed fetch it
  twice; `sources.config_hash` is reserved for a future shared-ingestion
  layer.)
- **Immutability.** `editions`, `edition_items`, `edition_cuts` rows and
  `item_versions` are never updated. The only deletions are retention and
  explicit account deletion (a job that removes editions before pool rows,
  because of the RESTRICT rule).
- **Retention contract (enforced by FK behavior):**
  - `edition_items.item_version_id` is **RESTRICT** — retention can never
    purge anything an edition shows.
  - `edition_cuts.item_version_id` is **SET NULL** — a cut record survives
    pruning with its `title_snapshot`/`url_snapshot`, without pinning the pool.
  - Retention prunes cut records after 30 days and `item_versions` no edition
    references. `items` rows and `profile_item_seen` rows are kept forever, so
    a feed re-emitting an old article cannot look new.
- **Seen-once is per *item*, not per version** — a silently edited article
  does not reappear in the same paper. A section can opt out (`repeat: true`).
- **Reasons are structured**: `{kind: rule|cap|window|seen|decision_model,
  code, params}`. A ranker that returns an item without a reason is rejected.
- **Postgres 17+ only.** SQLite is rejected: the design uses
  `FOR UPDATE SKIP LOCKED` (job queue), advisory locks (migrations), partial
  indexes, JSONB, `TEXT[]`, `timestamptz`. Any Postgres 17+ server; no
  Supabase-specific features are used (the `public` schema is the only one the
  app touches; the cloud box is a plain Postgres behind Supabase).

### The data flow (why the tables are shaped this way)

1. Worker enqueues `jobs` (`ingest_source`, `compose_profile`, `retention`,
   `delete_account`) with a `dedupe_key`; claims them with
   `FOR UPDATE SKIP LOCKED`; writes one `source_runs` row per ingest.
2. Ingest upserts `items` on `(source_id, external_id)`; a changed content
   hash appends an `item_versions` row (never updates).
3. At compose time, for each section in layout order: feed match → time
   window → seen filter → claim check (an item included by an earlier section
   is cut here; one cut earlier stays available) → rank (order-only, must emit
   reasons) → cap. An item appears at most once per edition.
4. One transaction writes `editions` (with frozen layout + frozen source
   snapshot incl. per-source health, + composer version), `edition_items`
   (inclusions + reasons + resolved display), `edition_cuts` (exclusions +
   reasons + title/URL snapshots), and new `profile_item_seen` rows, then
   advances `profiles.next_compose_at`.
5. Rendering reads frozen layout + `edition_items` only, so a past edition
   renders identically years later.

## 2. Entity sketch

``` text
users ─┬─ sessions
       ├─ profiles (papers) ─┬─ profile_sources ──► sources ─┬─ source_runs
       │                     ├─ profile_item_seen            └─ items ── item_versions
       │                     └─ editions ─┬─ edition_items ──► item_versions (RESTRICT)
       │                                  └─ edition_cuts  ──► item_versions (SET NULL)
       └─ sources            jobs, plugins, instance_settings, invites, audit_log, worker_heartbeat
```

## 3. Full live schema

Verified 2026-10-09 from the running databases (local Postgres 17 container
and the shared Supabase box; column-level diff between them is empty).
Migration head: `c3d4e5f6a7b8`. All tables in `public`. `timestamptz`
abbreviated `tsz`. Identity columns are `bigint GENERATED BY DEFAULT AS
IDENTITY` (pg_dump renders them as sequence-backed; the cloud hand-built
tables use the equivalent `SERIAL`/nextval).

```sql
-- ============ identity & instance ============
CREATE TABLE users (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    username        text NOT NULL,
    email           text,
    password_hash   text NOT NULL,
    timezone        text NOT NULL DEFAULT 'UTC',
    interests       text[] NOT NULL DEFAULT '{}',
    role            text NOT NULL DEFAULT 'user',
    onboarded_at    tsz,
    disabled_at     tsz,
    created_at      tsz NOT NULL DEFAULT now(),
    updated_at      tsz NOT NULL DEFAULT now(),
    CONSTRAINT users_username_format CHECK (username ~ '^[a-z0-9_]{3,24}$' AND username <> 'admin'),
    CONSTRAINT users_role_check CHECK (role IN ('user', 'admin')),
    CONSTRAINT users_username_key UNIQUE (username)
);
CREATE UNIQUE INDEX users_email_key ON users (email) WHERE email IS NOT NULL;

CREATE TABLE sessions (
    id                  uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    user_id             uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash          bytea NOT NULL,
    expires_at          tsz NOT NULL,
    absolute_expires_at tsz NOT NULL,
    last_seen_at        tsz NOT NULL DEFAULT now(),
    created_at          tsz NOT NULL DEFAULT now(),
    revoked_at          tsz,
    CONSTRAINT sessions_token_hash_key UNIQUE (token_hash)
);
CREATE INDEX sessions_user_id_idx   ON sessions (user_id);
CREATE INDEX sessions_expires_at_idx ON sessions (expires_at);
CREATE INDEX sessions_active_idx    ON sessions (expires_at) WHERE revoked_at IS NULL;

CREATE TABLE invites (
    id         uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    token_hash bytea NOT NULL,
    created_by uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at tsz NOT NULL DEFAULT now(),
    expires_at tsz NOT NULL,
    used_by    uuid REFERENCES users(id) ON DELETE RESTRICT,
    used_at    tsz,
    CONSTRAINT invites_token_hash_key UNIQUE (token_hash)
);

CREATE TABLE instance_settings (
    key        text PRIMARY KEY,
    value      jsonb NOT NULL,
    updated_at tsz NOT NULL DEFAULT now()
);

CREATE TABLE audit_log (
    id          bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    actor_id    uuid REFERENCES users(id) ON DELETE SET NULL,
    action      text NOT NULL,
    target_type text,
    target_id   text,
    created_at  tsz NOT NULL DEFAULT now()
);
CREATE INDEX audit_log_created_at_idx ON audit_log (created_at DESC);

CREATE TABLE worker_heartbeat (
    worker_id    text PRIMARY KEY,
    last_beat_at tsz NOT NULL DEFAULT now(),
    info         jsonb NOT NULL DEFAULT '{}'
);

CREATE TABLE plugins (
    id         text PRIMARY KEY,
    version    text NOT NULL,
    manifest   jsonb NOT NULL,
    loaded     boolean NOT NULL,
    error      text,
    scanned_at tsz NOT NULL DEFAULT now()
);

-- ============ papers ============
CREATE TABLE profiles (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    user_id         uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    name            text NOT NULL,
    schedule        jsonb NOT NULL,   -- {days: [...], time: "07:00"} in owner's timezone
    next_compose_at tsz,
    layout          jsonb NOT NULL,   -- user-owned section JSON, {"schema": 1, "sections": [...]}
    layout_schema   integer NOT NULL, -- version of the layout schema above
    archived_at     tsz,
    created_at      tsz NOT NULL DEFAULT now(),
    updated_at      tsz NOT NULL DEFAULT now()
);
CREATE INDEX profiles_user_id_idx ON profiles (user_id);
CREATE INDEX profiles_due_idx ON profiles (next_compose_at)
    WHERE archived_at IS NULL AND next_compose_at IS NOT NULL;

CREATE TABLE profile_sources (
    profile_id uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    source_id  uuid NOT NULL REFERENCES sources(id) ON DELETE RESTRICT,
    alias      text NOT NULL,   -- layouts reference aliases, never source IDs
    priority   smallint NOT NULL DEFAULT 3,
    muted      boolean NOT NULL DEFAULT false,
    created_at tsz NOT NULL DEFAULT now(),
    PRIMARY KEY (profile_id, source_id),
    CONSTRAINT profile_sources_profile_id_alias_key UNIQUE (profile_id, alias),
    CONSTRAINT profile_sources_priority_check CHECK (priority >= 1 AND priority <= 5)
);

-- ============ sources & pool ============
CREATE TABLE sources (
    id                          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    user_id                     uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    plugin_id                   text NOT NULL,
    name                        text NOT NULL,
    config                      jsonb NOT NULL DEFAULT '{}',   -- plugin config, no secrets
    secrets_encrypted           bytea,                          -- encrypted with instance key
    tags                        text[] NOT NULL DEFAULT '{}',
    enabled                     boolean NOT NULL DEFAULT true,
    schedule_override           jsonb,                          -- user-level override of fetch cadence
    state                       jsonb NOT NULL DEFAULT '{}',   -- plugin-owned state
    health                      text NOT NULL DEFAULT 'unknown',
    consecutive_failures        integer NOT NULL DEFAULT 0,
    next_fetch_at               tsz,
    archived_at                 tsz,                            -- soft delete; history keeps its source
    config_hash                 text NOT NULL,                  -- reserved for shared ingestion
    allow_external_processing   boolean NOT NULL DEFAULT false, -- gated: hosted model providers
    catalog_ref                 text,                           -- pointer into the repo-shipped catalog
    created_at                  tsz NOT NULL DEFAULT now(),
    updated_at                  tsz NOT NULL DEFAULT now(),
    CONSTRAINT sources_health_check CHECK (health IN ('unknown', 'ok', 'degraded', 'failed'))
);
CREATE INDEX sources_user_id_idx ON sources (user_id);
CREATE INDEX sources_due_idx ON sources (next_fetch_at)
    WHERE enabled AND archived_at IS NULL AND next_fetch_at IS NOT NULL;

CREATE TABLE source_runs (
    id            bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    source_id     uuid NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    started_at    tsz NOT NULL,
    finished_at   tsz,
    status        text NOT NULL,
    error_code    text,
    error_detail  text,
    items_seen    integer NOT NULL DEFAULT 0,
    items_new     integer NOT NULL DEFAULT 0,
    items_invalid integer NOT NULL DEFAULT 0,
    duration_ms   integer,
    CONSTRAINT source_runs_status_check CHECK (status IN ('ok', 'partial', 'failed'))
);
CREATE INDEX source_runs_source_started_idx ON source_runs (source_id, started_at DESC);

CREATE TABLE items (
    id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    source_id   uuid NOT NULL REFERENCES sources(id) ON DELETE RESTRICT,
    external_id text NOT NULL,   -- stable ID inside the source (URL, GUID, ...)
    created_at  tsz NOT NULL DEFAULT now(),
    CONSTRAINT items_source_id_external_id_key UNIQUE (source_id, external_id)
);

CREATE TABLE item_versions (
    id             uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    item_id        uuid NOT NULL REFERENCES items(id) ON DELETE RESTRICT,
    type           text NOT NULL,   -- 'article' | 'release' | 'status_event' | ...
    schema_version integer NOT NULL,
    title          text,
    url            text,
    published_at   tsz,
    payload        jsonb NOT NULL,   -- plugin-typed content; title/url duplicated for querying
    content_hash   bytea NOT NULL,   -- changed hash => new version row, never UPDATE
    fetched_at     tsz NOT NULL DEFAULT now(),
    CONSTRAINT item_versions_item_id_content_hash_key UNIQUE (item_id, content_hash)
);
CREATE INDEX item_versions_item_fetched_idx ON item_versions (item_id, fetched_at DESC);

-- ============ editions (frozen records) ============
CREATE TABLE editions (
    id               uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    profile_id       uuid NOT NULL REFERENCES profiles(id) ON DELETE RESTRICT,
    number           integer NOT NULL,      -- sequential per profile; multiple per day allowed
    local_date       date NOT NULL,         -- in the owner's timezone at compose time
    composed_at      tsz NOT NULL,
    trigger          text NOT NULL,
    status           text NOT NULL,         -- 'partial' = at least one source unavailable
    frozen_layout    jsonb NOT NULL,        -- the layout as composed; renders identically later
    frozen_sources   jsonb NOT NULL,        -- aliases, plugin, settings w/o secrets, per-source health
    composer_version text NOT NULL,
    created_at       tsz NOT NULL DEFAULT now(),
    CONSTRAINT editions_profile_id_number_key UNIQUE (profile_id, number),
    CONSTRAINT editions_trigger_check CHECK (trigger IN ('schedule', 'manual', 'catchup')),
    CONSTRAINT editions_status_check CHECK (status IN ('ready', 'partial'))
);
CREATE INDEX editions_profile_date_idx ON editions (profile_id, local_date DESC);

CREATE TABLE edition_items (
    id              bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    edition_id      uuid NOT NULL REFERENCES editions(id) ON DELETE RESTRICT,
    section_key     text NOT NULL,
    "position"      integer NOT NULL,       -- 1-based within section; the cap is real
    item_version_id uuid NOT NULL REFERENCES item_versions(id) ON DELETE RESTRICT,
    display         jsonb NOT NULL DEFAULT '{}',  -- display options resolved at compose time
    reasons         jsonb NOT NULL,             -- [{kind, code, params}, ...], non-empty
    CONSTRAINT edition_items_edition_id_section_key_position_key
        UNIQUE (edition_id, section_key, "position")
);
CREATE INDEX edition_items_edition_idx       ON edition_items (edition_id);
CREATE INDEX edition_items_item_version_idx  ON edition_items (item_version_id);

CREATE TABLE edition_cuts (
    id              bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    edition_id      uuid NOT NULL REFERENCES editions(id) ON DELETE RESTRICT,
    section_key     text NOT NULL,
    item_version_id uuid REFERENCES item_versions(id) ON DELETE SET NULL,
    source_id       uuid REFERENCES sources(id) ON DELETE SET NULL,
    title_snapshot  text,                    -- survives pruning and source deletion
    url_snapshot    text,
    reasons         jsonb NOT NULL
);
CREATE INDEX edition_cuts_edition_idx       ON edition_cuts (edition_id);
CREATE INDEX edition_cuts_item_version_idx  ON edition_cuts (item_version_id);

CREATE TABLE profile_item_seen (
    profile_id       uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    item_id          uuid NOT NULL REFERENCES items(id) ON DELETE RESTRICT,
    first_edition_id uuid REFERENCES editions(id) ON DELETE SET NULL,
    first_seen_at    tsz NOT NULL DEFAULT now(),
    PRIMARY KEY (profile_id, item_id)
);

-- ============ queue ============
CREATE TABLE jobs (
    id           bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    kind         text NOT NULL,   -- ingest_source | compose_profile | retention | delete_account
    payload      jsonb NOT NULL DEFAULT '{}',
    state        text NOT NULL DEFAULT 'pending',
    run_at       tsz NOT NULL DEFAULT now(),
    attempts     integer NOT NULL DEFAULT 0,
    max_attempts integer NOT NULL DEFAULT 5,
    locked_by    text,
    locked_at    tsz,
    last_error   text,
    dedupe_key   text,            -- e.g. 'compose:<profile>:<slot>'; skip enqueue if pending
    created_at   tsz NOT NULL DEFAULT now(),
    updated_at   tsz NOT NULL DEFAULT now(),
    CONSTRAINT jobs_state_check CHECK (state IN ('pending','running','succeeded','failed','dead'))
);
CREATE INDEX jobs_pending_run_at_idx ON jobs (run_at) WHERE state = 'pending';

-- alembic_version (version_num varchar(32) PRIMARY KEY) — migration bookkeeping, omitted above.
```

## 4. Issues found (the review)

Strong parts, deliberately left alone: the frozen-snapshot pattern
(`frozen_layout` + `frozen_sources` + `composer_version`), the
RESTRICT/SET NULL retention contract, append-only `item_versions`,
`profile_item_seen` keyed per item, `jobs.dedupe_key`, `editions.number`
uniqueness, soft-deleted `sources`.

Ranked issues:

| # | Severity | Issue | Tables |
|---|---|---|---|
| 1 | High | **Mixed ownership in `sources`.** User-owned definition (config, secrets, name, tags, plugin_id) and worker-owned operational state (health, consecutive_failures, next_fetch_at, plugin `state`) share one row and one `updated_at`. Bundle export wants only definitions; crash recovery wants to reset only state. | `sources` |
| 2 | High | **No `user_id` on hot tables.** The scoping invariant forces `item_versions → items → sources` (3 hops) and `edition_items → editions → profiles` joins on every scoped query. | `items`, `item_versions`, `editions`, `edition_items`, `profile_item_seen` |
| 3 | Medium | **Source-scoped item identity.** Same URL via two of a user's sources = two `items`; the seen filter keys on `item_id`, so the article can appear twice, and no stored data can explain it. | `items`, `item_versions`, `profile_item_seen` |
| 4 | Medium | **`jobs` hygiene.** `dedupe_key` has no constraint (dedupe is application-only); terminal jobs are never pruned (no retention rule for `succeeded`/`dead`). | `jobs` |
| 5 | Low | **Doc/DB drift already visible.** `docs/schema.md` shows `profile_item_seen` as `seen_at` + `ON DELETE CASCADE` on `item_id`; live DB is `first_seen_at` + `RESTRICT`. Docs also declare `profile_item_seen_item_idx` which does not exist. | docs |
| 6 | Low | Small redundancies/garbage risks: `profiles.layout_schema` duplicates the `schema` field inside the layout JSON; `users.interests TEXT[]` has no defined vocabulary; `edition_cuts` can hold multiple rows per (edition, item) (cut by several sections) with no stated dedupe rule for the "Left out" page; `sessions_expires_at_idx` is redundant with `sessions_active_idx` + token-unique. | — |
| 7 | Known limitation (accepted) | Media stored as URLs; old editions' images can break. Reserved for the catalogues feature. | `item_versions.payload` |

## 5. Decisions (accepted 2026-10-09; record: docs/adr/0003)

Three rules drive the target shape:

1. **One row, one owner.** Worker-rewritable state gets its own table;
   user-editable definitions get their own. A wedged worker corrupts a
   resettable state table, not a definition row.
2. **Derived values are materialized once, next to their owner**
   (`next_compose_at`, `next_fetch_at`), never derived from two places.
3. **Denormalize `user_id` down into frozen tables** at write time — frozen
   tables never update, so scoping becomes an index prefix with zero ongoing
   cost and append-only is preserved.

Decisions (owner-approved 1–3; agent called 4):

1. **Split `sources` → definition + `source_state`.** `schedule_override`
   stays on `sources` (user config). `profiles.next_compose_at` stays for now
   (one derived column, revisit if the scheduler grows).
2. **Denormalize `user_id` into all five frozen tables** with index prefixes.
3. **Cross-source dedupe:** `item_versions.canonical_url` + index; composer
   seen-check consults it; new cut reason `duplicate_of` names the source the
   item was first seen through (transparency: answerable in both directions).
4. **Queue hygiene:** partial unique index on `dedupe_key` now (DB enforces
   dedupe); terminal-job cleanup as a stated retention rule, implemented with
   the retention job.

## 5A. Review received — triage (external review, 2026-10-09)

External review received; strong overall. Triage:

| Finding | Verdict | Note |
|---|---|---|
| 1. sources/source_state split + conditions | Accept | Same-transaction state row, NULL next_fetch_at when disabled/archived, `consecutive_failures` authoritative (health is derived display) |
| 2. Composite FKs, not test-asserted user_id | Accept | Replaces decision 2's mechanism. Missing tables added: `profile_sources`, `edition_cuts`, `source_runs`, `jobs` (nullable) |
| 3. canonical_url fixes | Accept | Nullable; copied to `profile_item_seen` at write; `repeat: true` skips the check; refollow restores by config_hash |
| 4. Rot list (frozen_sources, layout_schema, interests, aliases) | Accept | frozen_sources stores alias/name/plugin/health+reason only, no config; layout_schema becomes a generated column; interests validated on write; alias slug CHECK + save-time validation |
| 5. Growth (edition_cuts volume, window clock, source_runs, misc) | Accept | Cuts written only for unseen in-window exclusions; window/seen become counters on `editions`; window clock = `coalesce(published_at, items.created_at)`; source_runs retention + sanitized `error_detail`; terminal jobs, expired sessions, stale heartbeats, audit_log get retention rules |
| 6. profile_item_seen one row | Accept | Document: "shown in a stored edition", not "read" |
| 7. Index audit | Accept | Except: keep `editions_profile_date_idx` — the history page is a date lookup |
| A. Supabase Data API exposure | **User action, immediate** | Dashboard check; if exposed: disable Data API or harden grants. Core migrations stay plain-Postgres portable |
| B. A→B→A hash collision | Accept | Drop `UNIQUE(item_id, content_hash)`; insert only on hash change vs latest; hash over plugin-declared stable fields |
| C. "Never updated" vs SET NULL | Accept (doc) | Retention null-transitions on `edition_cuts.item_version_id`, `profile_item_seen.first_edition_id` are the only allowed updates |
| D. Retention/compose race | Accept (code) | Never prune an item's latest version; prune floor above longest window + margin; one retry on 23503 |
| E. Edition number race | Accept (code) | `FOR UPDATE` on the profile row at compose start; serializes composes per paper |
| F. reasons non-empty CHECK | Accept | On both edition tables; principle 2 in the database |
| G. jobs.user_id + result | Accept | Nullable user_id (no FK), `result jsonb` |
| H. failed vs dead | Accept (doc) | failed = retryable while attempts remain; dead = terminal after max_attempts |
| I. Drop reserved columns | **Reject** | `allow_external_processing` is load-bearing for the reserved decision-model stage (composition.md §4); `catalog_ref` for catalog import (onboarding). Cheap reserved seams per principle 7 |
| J. config_hash unique + restore-on-refollow | Accept | `UNIQUE (user_id, plugin_id, config_hash) WHERE archived_at IS NULL` |
| K. Small constraints | Accept | lower(email) unique, alias slug, invites pairing CHECK, source_runs 'running' state + finished consistency |
| L. next_compose_at two writers | Accept (code) | One function owns the computation; worker skips + records invalid timezones |
| M. Cloud via Alembic only; schema.md from DB | Accept (process) | No more hand-built cloud tables; CI schema diff; ADR-0004 candidate |
| N. UUIDv7 | Defer | PG17 target; revisit at volume |

## 6. Proposed DDL for the changes (revised after review)

```sql
-- ============ d1: ownership split ============
CREATE TABLE source_state (
    source_id            uuid PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE,
    health               text NOT NULL DEFAULT 'unknown',
    consecutive_failures integer NOT NULL DEFAULT 0,   -- authoritative
    next_fetch_at        tsz,                          -- NULL while disabled/archived
    state                jsonb NOT NULL DEFAULT '{}',  -- plugin-owned
    updated_at           tsz NOT NULL DEFAULT now(),
    CONSTRAINT source_state_health_check CHECK (health IN ('unknown','ok','degraded','failed'))
);
CREATE INDEX source_state_due_idx ON source_state (next_fetch_at)
    WHERE next_fetch_at IS NOT NULL;
-- app rules: state row created in the same transaction as the source; health is
-- derived from consecutive_failures (display only)
ALTER TABLE sources DROP COLUMN health, DROP COLUMN consecutive_failures,
    DROP COLUMN next_fetch_at, DROP COLUMN state, DROP INDEX sources_due_idx;

-- ============ d2: tenant-scoped user_id, composite FKs ============
ALTER TABLE profiles ADD CONSTRAINT profiles_id_user_id_key UNIQUE (id, user_id);
ALTER TABLE sources  ADD CONSTRAINT sources_id_user_id_key  UNIQUE (id, user_id);

ALTER TABLE items ADD COLUMN user_id uuid NOT NULL,
    ADD CONSTRAINT items_id_user_id_key UNIQUE (id, user_id),
    ADD CONSTRAINT items_source_uid_fkey
        FOREIGN KEY (source_id, user_id) REFERENCES sources (id, user_id) ON DELETE RESTRICT;

ALTER TABLE item_versions ADD COLUMN user_id uuid NOT NULL,
    ADD CONSTRAINT item_versions_id_user_id_key UNIQUE (id, user_id),
    ADD CONSTRAINT item_versions_item_uid_fkey
        FOREIGN KEY (item_id, user_id) REFERENCES items (id, user_id) ON DELETE RESTRICT;

ALTER TABLE editions ADD COLUMN user_id uuid NOT NULL,
    ADD CONSTRAINT editions_id_user_id_key UNIQUE (id, user_id),
    ADD CONSTRAINT editions_profile_uid_fkey
        FOREIGN KEY (profile_id, user_id) REFERENCES profiles (id, user_id) ON DELETE RESTRICT;

ALTER TABLE edition_items ADD COLUMN user_id uuid NOT NULL,
    ADD CONSTRAINT edition_items_edition_uid_fkey
        FOREIGN KEY (edition_id, user_id) REFERENCES editions (id, user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT edition_items_version_uid_fkey
        FOREIGN KEY (item_version_id, user_id) REFERENCES item_versions (id, user_id) ON DELETE RESTRICT;

ALTER TABLE profile_sources ADD COLUMN user_id uuid NOT NULL,
    ADD CONSTRAINT profile_sources_profile_uid_fkey
        FOREIGN KEY (profile_id, user_id) REFERENCES profiles (id, user_id) ON DELETE CASCADE,
    ADD CONSTRAINT profile_sources_source_uid_fkey
        FOREIGN KEY (source_id, user_id) REFERENCES sources (id, user_id) ON DELETE RESTRICT;

ALTER TABLE profile_item_seen ADD COLUMN user_id uuid NOT NULL,
    ADD CONSTRAINT profile_item_seen_profile_uid_fkey
        FOREIGN KEY (profile_id, user_id) REFERENCES profiles (id, user_id) ON DELETE CASCADE,
    ADD CONSTRAINT profile_item_seen_item_uid_key UNIQUE (item_id, user_id),
    ADD CONSTRAINT profile_item_seen_item_uid_fkey
        FOREIGN KEY (item_id, user_id) REFERENCES items (id, user_id) ON DELETE RESTRICT;

ALTER TABLE edition_cuts ADD COLUMN user_id uuid NOT NULL,
    ADD CONSTRAINT edition_cuts_edition_uid_fkey
        FOREIGN KEY (edition_id, user_id) REFERENCES editions (id, user_id) ON DELETE RESTRICT;
-- item_version_id is a plain SET NULL FK: a cross-user link is impossible by
-- construction (the pool is tenant-scoped) and asserted by scoping tests; a
-- composite SET NULL would also null user_id, which Postgres cannot express.

ALTER TABLE source_runs ADD COLUMN user_id uuid NOT NULL,
    ADD CONSTRAINT source_runs_source_uid_fkey
        FOREIGN KEY (source_id, user_id) REFERENCES sources (id, user_id) ON DELETE CASCADE;

ALTER TABLE jobs ADD COLUMN user_id uuid;   -- nullable, no FK: scopes 202+job polling

CREATE INDEX items_uid_idx             ON items (user_id);
CREATE INDEX item_versions_uid_idx     ON item_versions (user_id);
CREATE INDEX editions_uid_idx          ON editions (user_id);
CREATE INDEX edition_items_uid_idx     ON edition_items (user_id);
CREATE INDEX edition_cuts_uid_idx      ON edition_cuts (user_id);
CREATE INDEX profile_sources_uid_idx   ON profile_sources (user_id);
CREATE INDEX profile_item_seen_uid_idx ON profile_item_seen (user_id);
CREATE INDEX source_runs_uid_idx       ON source_runs (user_id);
CREATE INDEX jobs_uid_idx              ON jobs (user_id) WHERE user_id IS NOT NULL;
-- account deletion becomes one DELETE per table + a zero-rows post-condition

-- ============ d3: canonical_url ============
ALTER TABLE item_versions ADD COLUMN canonical_url text;   -- NULL: status_event has no URL
CREATE INDEX item_versions_uid_canonical_idx
    ON item_versions (user_id, canonical_url) WHERE canonical_url IS NOT NULL;
ALTER TABLE profile_item_seen ADD COLUMN canonical_url text;   -- copied at write time
CREATE INDEX profile_item_seen_url_idx
    ON profile_item_seen (profile_id, canonical_url) WHERE canonical_url IS NOT NULL;
-- composer: seen check extends to URL match; repeat:true sections skip it;
-- duplicate => cut reason 'duplicate_of' naming the first-seen source
-- refollow: restore the archived source by (user_id, plugin_id, config_hash)

-- ============ d4: queue ============
CREATE UNIQUE INDEX jobs_dedupe_active_uq ON jobs (dedupe_key)
    WHERE state IN ('pending', 'running') AND dedupe_key IS NOT NULL;
ALTER TABLE jobs ADD COLUMN result jsonb;   -- e.g. {"edition_id": "..."}
-- failed = retryable while attempts < max_attempts; dead = terminal (doc)
-- retention: prune terminal jobs older than the dedupe window (with the job)

-- ============ d5: content-hash fix (finding B) ============
ALTER TABLE item_versions DROP CONSTRAINT item_versions_item_id_content_hash_key;
-- app rules: add a version only when the hash differs from the latest;
-- hash over plugin-declared stable fields (not volatile payload)

-- ============ d6: cheap DB guards ============
ALTER TABLE edition_items ADD CONSTRAINT edition_items_reasons_check
    CHECK (jsonb_typeof(reasons) = 'array' AND jsonb_array_length(reasons) > 0);
ALTER TABLE edition_cuts  ADD CONSTRAINT edition_cuts_reasons_check
    CHECK (jsonb_typeof(reasons) = 'array' AND jsonb_array_length(reasons) > 0);
ALTER TABLE profile_sources ADD CONSTRAINT profile_sources_alias_format
    CHECK (alias ~ '^[a-z0-9][a-z0-9-]{0,31}$');
CREATE UNIQUE INDEX users_email_lower_key ON users (lower(email)) WHERE email IS NOT NULL;
DROP INDEX users_email_key;
ALTER TABLE invites ADD CONSTRAINT invites_used_pairing
    CHECK ((used_by IS NULL) = (used_at IS NULL));
ALTER TABLE source_runs DROP CONSTRAINT source_runs_status_check,
    ADD CONSTRAINT source_runs_status_check
        CHECK (status IN ('running', 'ok', 'partial', 'failed')),
    ADD CONSTRAINT source_runs_finished_check
        CHECK (status = 'running' OR finished_at IS NOT NULL);
CREATE UNIQUE INDEX sources_config_hash_active_uq ON sources (user_id, plugin_id, config_hash)
    WHERE archived_at IS NULL;   -- US-6 duplicate rejection + restore-on-refollow
ALTER TABLE editions ADD COLUMN cut_window_count integer NOT NULL DEFAULT 0,
    ADD COLUMN cut_seen_count integer NOT NULL DEFAULT 0;
-- (cut rows are written only for unseen, in-window exclusions: cut_cap,
-- cut_claimed_by_section, duplicate_of; window/seen are the counters)
-- window clock: coalesce(published_at, items.created_at) — doc + composer
-- "never updated": the only allowed null-transitions are
-- edition_cuts.item_version_id and profile_item_seen.first_edition_id

-- ============ d7: index audit ============
DROP INDEX edition_items_edition_idx;   -- UNIQUE(eid, section, position) prefix covers it
DROP INDEX sessions_active_idx;         -- token lookup uses the unique index
-- editions_profile_date_idx kept: history page is a date lookup
CREATE INDEX profile_sources_source_idx       ON profile_sources (source_id);
CREATE INDEX profile_item_seen_item_idx       ON profile_item_seen (item_id);
CREATE INDEX profile_item_seen_edition_idx    ON profile_item_seen (first_edition_id) WHERE first_edition_id IS NOT NULL;
CREATE INDEX edition_cuts_source_idx          ON edition_cuts (source_id) WHERE source_id IS NOT NULL;
CREATE INDEX audit_log_actor_idx              ON audit_log (actor_id) WHERE actor_id IS NOT NULL;
DROP INDEX edition_cuts_item_version_idx;
CREATE INDEX edition_cuts_item_version_idx    ON edition_cuts (item_version_id) WHERE item_version_id IS NOT NULL;
DROP INDEX jobs_pending_run_at_idx;
CREATE INDEX jobs_pending_run_at_idx          ON jobs (run_at, id) WHERE state = 'pending';

-- ============ d8: layout schema single source ============
ALTER TABLE profiles DROP COLUMN layout_schema;
ALTER TABLE profiles ADD COLUMN layout_schema integer
    GENERATED ALWAYS AS ((layout->>'schema')::int) STORED;
```

## 7. What we want challenged

1. Is the `sources` / `source_state` split worth a 1:1 join in the ingest hot
   path, or is the entanglement cost overstated?
2. Denormalized `user_id`: correct Postgres idiom here, or premature
   optimization at self-host scale (one user's tens of thousands of rows)?
3. `canonical_url` on `item_versions` vs. `items` (identity-level dedupe) —
   we chose version-level because the URL can change across versions; is that
   the right layer?
4. Anything in the frozen-record set that will rot: `frozen_sources` JSON
   duplicating `sources`, `display` JSON on `edition_items`, `interests`
   without a vocabulary.
5. Retention/growth: anything unbounded we missed? (`editions` and
   `edition_items` are finite by construction; `profile_item_seen` and `items`
   are intentionally kept forever; `jobs` and `audit_log` are the open
   questions.)
6. Should `profile_item_seen` be keyed per `(profile, item)` with a *list* of
   first-seen sections, or does one row suffice for the "seen once" promise?
7. Index audit: which of the current indexes are redundant or missing for
   the documented queries (history page, Left-out page, due sources, due
   profiles, seen filter)?

## 8. Repo map (if you go deeper)

| Fact | Source of truth |
|---|---|
| DDL | `docs/schema.md` (this file's §3 is the verified live shape) |
| Invariants, retention | `docs/data-model.md` §8 |
| Composer pipeline, reason codes | `docs/composition.md` |
| Layout JSON, rendering | `docs/layout-and-rendering.md` |
| Plugin trust model, `ctx.http` | `docs/plugins.md` |
| Auth, scoping of the API | `docs/auth-and-api.md` |
| Schema decisions | `docs/adr/` (0001 username, 0002 scoping, 0003 this review) |
| Migrations | `backend/migrations/versions/` (head `c3d4e5f6a7b8`) |
| Retention registry (tests assert it matches FKs to `item_versions`) | `backend/app/core/retention.py` |

## Terminal Status

External review received 2026-10-09; triage in §5A, revised DDL in §6. Open:
user action A (Supabase Data API check). Implementation (d1–d8, doc updates,
composer rules D/E/L) lands in a follow-up task after the Data API check.
