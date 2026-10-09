# Database schema

| | |
|---|---|
| **Status** | Source of truth for DDL. Rationale lives in `docs/data-model.md`. |
| **Audience** | Backend devs, reviewers, agents writing migrations. |
| **Role** | Concrete schema. Every migration must match this file. |

This file holds the DDL and the ER diagram. `docs/data-model.md` holds the
invariants and the retention rules. When they disagree, `data-model.md` is the
intent and this file is the drift.

> **Known drift (2026-10-09).** The DDL below is hand-maintained and no longer
> matches the database: the live `public` schema has 20 tables and this file has
> 18, and several definitions differ (see `docs/KNOWN-ISSUES.md`, "OPEN:
> `docs/schema.md` has drifted"). Until it is regenerated from the database,
> **treat the migrations and the live schema as the source of truth** and this
> file as intent. Differences already known: `profile_item_seen` is
> `first_seen_at` with `item_id ON DELETE RESTRICT` (not `seen_at`/`CASCADE`);
> `editions.profile_id` is `RESTRICT`; `jobs` uses an identity id, `dead`
> instead of `done`, and `jobs_dedupe_active_uq`; `sources` no longer carries
> health/counters/`next_fetch_at` (moved to `source_state`); `canonical_url`
> exists on `item_versions` and `profile_item_seen`; and `sessions` has no
> `absolute_expires_at`.

---

## 1. Why Postgres only

We support one database engine: PostgreSQL. We do not support SQLite.

SQLite cannot provide the guarantees this schema depends on. The schema uses
`FOR UPDATE SKIP LOCKED` for the job queue, `RESTRICT` and `SET NULL` for
retention safety, `JSONB` with operators, `TEXT[]`, `TIMESTAMPTZ`, partial
indexes, and advisory locks for migrations. SQLite supports none of these well.

Supporting both engines would require two repository paths or a
lowest-common-denominator schema. Both cost more than the portability buys.

Any PostgreSQL 17+ server works: the `docker compose up postgres` container
(the development default), a locally installed Postgres, or a hosted instance.
The engine is the only fixed part. See `docs/testing-and-deployment.md`
(Deployment) for how the development and test databases are arranged.

---

## 2. ER diagram

``` mermaid
erDiagram
    users ||--o{ sessions : "has"
    users ||--o{ invites : "creates"
    users ||--o{ profiles : "owns"
    users ||--o{ sources : "owns"
    users ||--o{ audit_log : "acts"

    profiles ||--o{ profile_sources : "links"
    sources  ||--o{ profile_sources : "linked by"
    profiles ||--o{ editions : "produces"
    profiles ||--o{ profile_item_seen : "remembers"

    sources ||--o{ source_runs : "runs"
    sources ||--o{ items : "yields"
    items   ||--o{ item_versions : "versions"

    editions ||--o{ edition_items : "contains"
    editions ||--o{ edition_cuts  : "cuts"
    item_versions ||--o{ edition_items : "shown as"
    item_versions ||--o{ edition_cuts  : "cut as"

    editions ||--o{ profile_item_seen : "first shown in"

    users {
        uuid id PK
        text username UK
        text email UK_null
        text password_hash
        text timezone
        text[] interests
        text role
        timestamptz onboarded_at
        timestamptz disabled_at
    }
    profiles {
        uuid id PK
        uuid user_id FK
        text name
        jsonb schedule
        timestamptz next_compose_at
        jsonb layout
        timestamptz archived_at
    }
    sources {
        uuid id PK
        uuid user_id FK
        text plugin_id
        jsonb config
        bytea secrets_encrypted
        text[] tags
        bool enabled
        text health_status
        text config_hash
        bool allow_external_processing
        text catalog_ref
    }
    items {
        uuid id PK
        uuid source_id FK
        text external_id
    }
    item_versions {
        uuid id PK
        uuid item_id FK
        text type
        int schema_version
        text content_hash
        timestamptz fetched_at
    }
    editions {
        uuid id PK
        uuid profile_id FK
        int number
        date local_date
        text trigger
        text status
        jsonb layout
        jsonb source_snapshot
        text composer_version
    }
```

Key reading:

- `users` owns everything. Every scoped query filters by `user_id`.
- `items` are stable identities. `item_versions` are immutable content.
- `editions` and their rows are frozen snapshots.
- The `edition_items` FK is `RESTRICT`. The `edition_cuts` FK is `SET NULL`.
  This is the difference between "cannot lose" and "may lose the pointer."

---

## 3. DDL

All tables use UUID primary keys (except append-only logs and the job queue,
which use `BIGSERIAL`). All times are `TIMESTAMPTZ` in UTC.

### 3.1 Identity

``` sql
CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username        TEXT NOT NULL UNIQUE
                    CHECK (username ~ '^[a-z0-9_]{3,24}$' AND username <> 'admin'),
    email           TEXT,
    password_hash   TEXT NOT NULL,
    timezone        TEXT NOT NULL DEFAULT 'UTC',
    interests       TEXT[] NOT NULL DEFAULT '{}',
    role            TEXT NOT NULL DEFAULT 'user'
                    CHECK (role IN ('user', 'admin')),
    onboarded_at    TIMESTAMPTZ,
    disabled_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Identifier rules from ADR-0001: username is primary (unique, lowercase,
-- case-insensitive, `admin` reserved). Email is optional; unique when set,
-- so it stays usable for a future Mailer without being mandatory.
CREATE UNIQUE INDEX users_email_key ON users (email) WHERE email IS NOT NULL;

CREATE TABLE sessions (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash    BYTEA NOT NULL UNIQUE,
    expires_at    TIMESTAMPTZ NOT NULL,
    last_seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX sessions_user_id_idx    ON sessions (user_id);
CREATE INDEX sessions_expires_at_idx ON sessions (expires_at);

CREATE TABLE invites (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    token_hash   BYTEA NOT NULL UNIQUE,
    created_by   UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    expires_at   TIMESTAMPTZ NOT NULL,
    used_by      UUID REFERENCES users(id) ON DELETE SET NULL,
    used_at      TIMESTAMPTZ,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE instance_settings (
    key         TEXT PRIMARY KEY,
    value       JSONB NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by  UUID REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE audit_log (
    id                BIGSERIAL PRIMARY KEY,
    ts                TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor_id          UUID REFERENCES users(id) ON DELETE SET NULL,
    action            TEXT NOT NULL,
    target_user_id    UUID REFERENCES users(id) ON DELETE SET NULL,
    target_resource   TEXT,
    params            JSONB NOT NULL DEFAULT '{}'
);
CREATE INDEX audit_log_ts_idx       ON audit_log (ts DESC);
CREATE INDEX audit_log_actor_idx    ON audit_log (actor_id);
CREATE INDEX audit_log_target_idx   ON audit_log (target_user_id);

CREATE TABLE worker_heartbeat (
    worker_id     TEXT PRIMARY KEY,
    last_beat_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    info          JSONB NOT NULL DEFAULT '{}'
);
```

### 3.2 Papers

``` sql
CREATE TABLE profiles (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    schedule        JSONB NOT NULL,
    next_compose_at TIMESTAMPTZ NOT NULL,
    layout          JSONB NOT NULL,
    archived_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX profiles_user_id_idx ON profiles (user_id);
CREATE INDEX profiles_due_idx
    ON profiles (next_compose_at)
    WHERE archived_at IS NULL;

CREATE TABLE profile_sources (
    profile_id  UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    source_id   UUID NOT NULL REFERENCES sources(id)  ON DELETE CASCADE,
    alias       TEXT NOT NULL,
    priority    SMALLINT NOT NULL DEFAULT 3
                CHECK (priority BETWEEN 1 AND 5),
    muted       BOOLEAN NOT NULL DEFAULT false,
    PRIMARY KEY (profile_id, source_id),
    UNIQUE (profile_id, alias)
);
```

### 3.3 Sources and the pool

``` sql
CREATE TABLE sources (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    plugin_id                   TEXT NOT NULL,
    name                        TEXT NOT NULL,
    config                      JSONB NOT NULL DEFAULT '{}',
    secrets_encrypted           BYTEA,
    secrets_key_version         TEXT NOT NULL DEFAULT 'v1',
    tags                        TEXT[] NOT NULL DEFAULT '{}',
    enabled                     BOOLEAN NOT NULL DEFAULT true,
    schedule_override           JSONB,
    state                       JSONB NOT NULL DEFAULT '{}',
    health_status               TEXT NOT NULL DEFAULT 'ok'
                                CHECK (health_status IN ('ok', 'degraded', 'failed')),
    consecutive_failures        INT NOT NULL DEFAULT 0,
    next_fetch_at               TIMESTAMPTZ,
    archived_at                 TIMESTAMPTZ,
    config_hash                 TEXT NOT NULL,
    allow_external_processing   BOOLEAN NOT NULL DEFAULT false,
    catalog_ref                 TEXT,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX sources_user_id_idx ON sources (user_id);
CREATE INDEX sources_plugin_id_idx ON sources (plugin_id);
CREATE INDEX sources_due_idx
    ON sources (next_fetch_at)
    WHERE enabled AND archived_at IS NULL;

CREATE TABLE source_runs (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id      UUID NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    status         TEXT NOT NULL
                   CHECK (status IN ('ok', 'partial', 'failed')),
    error_code     TEXT,
    duration_ms    INT NOT NULL,
    items_created  INT NOT NULL DEFAULT 0,
    items_dropped  INT NOT NULL DEFAULT 0,
    started_at     TIMESTAMPTZ NOT NULL,
    finished_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX source_runs_source_idx ON source_runs (source_id, started_at DESC);

CREATE TABLE items (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id       UUID NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    external_id     TEXT NOT NULL,
    first_seen_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_id, external_id)
);

CREATE TABLE item_versions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    item_id         UUID NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    type            TEXT NOT NULL,
    schema_version  INT NOT NULL,
    title           TEXT NOT NULL,
    url             TEXT NOT NULL,
    published_at    TIMESTAMPTZ,
    payload         JSONB NOT NULL,
    content_hash    TEXT NOT NULL,
    fetched_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX item_versions_item_idx
    ON item_versions (item_id, fetched_at DESC);
CREATE INDEX item_versions_fetched_idx
    ON item_versions (fetched_at);
```

`item_versions` is append-only. The application never issues `UPDATE` or
`DELETE` against it except through the retention job.

### 3.4 Editions

``` sql
CREATE TABLE editions (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id        UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    number            INT NOT NULL,
    local_date        DATE NOT NULL,
    composed_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    trigger           TEXT NOT NULL
                      CHECK (trigger IN ('schedule', 'manual', 'catchup')),
    status            TEXT NOT NULL
                      CHECK (status IN ('ready', 'partial')),
    layout            JSONB NOT NULL,
    source_snapshot   JSONB NOT NULL,
    composer_version  TEXT NOT NULL,
    UNIQUE (profile_id, number)
);
CREATE INDEX editions_profile_idx ON editions (profile_id, composed_at DESC);

CREATE TABLE edition_items (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    edition_id        UUID NOT NULL REFERENCES editions(id) ON DELETE CASCADE,
    section_key       TEXT NOT NULL,
    position          INT NOT NULL,
    item_version_id   UUID NOT NULL
                      REFERENCES item_versions(id) ON DELETE RESTRICT,
    display_options   JSONB NOT NULL DEFAULT '{}',
    reasons           JSONB NOT NULL,
    UNIQUE (edition_id, section_key, position)
);
CREATE INDEX edition_items_edition_idx ON edition_items (edition_id);

CREATE TABLE edition_cuts (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    edition_id        UUID NOT NULL REFERENCES editions(id) ON DELETE CASCADE,
    section_key       TEXT NOT NULL,
    item_version_id   UUID REFERENCES item_versions(id) ON DELETE SET NULL,
    source_id         UUID REFERENCES sources(id)       ON DELETE SET NULL,
    title_snapshot    TEXT NOT NULL,
    url_snapshot      TEXT NOT NULL,
    reasons           JSONB NOT NULL
);
CREATE INDEX edition_cuts_edition_idx ON edition_cuts (edition_id);

CREATE TABLE profile_item_seen (
    profile_id        UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    item_id           UUID NOT NULL REFERENCES items(id)    ON DELETE CASCADE,
    first_edition_id  UUID REFERENCES editions(id) ON DELETE SET NULL,
    seen_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (profile_id, item_id)
);
CREATE INDEX profile_item_seen_item_idx ON profile_item_seen (item_id);
```

The two FK behaviors on `item_versions` are the retention contract:

- `edition_items.item_version_id` is **`RESTRICT`**. Retention cannot purge
  anything an edition shows.
- `edition_cuts.item_version_id` is **`SET NULL`**. A cut record survives pool
  pruning with its snapshot fields.

### 3.5 Instance-level

``` sql
CREATE TABLE plugins (
    id           TEXT PRIMARY KEY,
    version      TEXT NOT NULL,
    manifest     JSONB NOT NULL,
    loaded       BOOLEAN NOT NULL DEFAULT false,
    error        TEXT,
    scanned_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE jobs (
    id            BIGSERIAL PRIMARY KEY,
    kind          TEXT NOT NULL,
    payload       JSONB NOT NULL,
    state         TEXT NOT NULL DEFAULT 'pending'
                  CHECK (state IN ('pending', 'running', 'done', 'failed')),
    run_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    attempts      INT NOT NULL DEFAULT 0,
    locked_by     TEXT,
    locked_at     TIMESTAMPTZ,
    last_error    TEXT,
    dedupe_key    TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at   TIMESTAMPTZ
);

CREATE INDEX jobs_pending_idx
    ON jobs (run_at)
    WHERE state = 'pending';

CREATE UNIQUE INDEX jobs_dedupe_idx
    ON jobs (dedupe_key)
    WHERE dedupe_key IS NOT NULL
      AND state IN ('pending', 'running');
```

The job claim uses:

``` sql
WITH claimed AS (
    SELECT id FROM jobs
    WHERE state = 'pending' AND run_at <= now()
    ORDER BY run_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE jobs
SET state = 'running', locked_by = $1, locked_at = now(), attempts = attempts + 1
FROM claimed
WHERE jobs.id = claimed.id
RETURNING jobs.*;
```

The `WHERE state = 'pending'` partial index keeps the claim cheap, even with a
large history of finished jobs.

---

## 4. How team members use this file

- **Backend devs.** The DDL is the contract. Migrations must match. If you need
  a new column, add it here and to a migration in the same PR.
- **Frontend devs.** Read the ER diagram. You never write SQL. You read the API
  responses that the API projects from these tables. The schema tells you what
  the API can expose.
- **Agents.** When a task touches `backend/app/repositories/` or
  `backend/migrations/`, run `harness recall --domain data-model` before you
  start. The doc trigger in `harness.toml` warns you.
- **Reviewers.** The invariants in `docs/data-model.md` are checkable against
  this file. If a migration violates an invariant, reject it.

---

## 5. Extension rules

- Add tables freely. Prefer a new side table over a new column on an existing
  one.
- Add columns only when nullability and default are clear.
- Never `UPDATE` a row in `item_versions` or `editions`. That breaks history.
- Every new table that references `item_versions` must be added to the
  retention registry. A test enforces this. See `docs/extension-seams.md`.
- Every new user-scoped table must have a `user_id` column and an index on it.
  A repository test asserts scoping.
