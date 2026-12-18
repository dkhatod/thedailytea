# Database schema

**TL;DR:** the concrete Postgres catalog: §2 is the ER diagram sketch, §3 the DDL by area (§3.4
covers `editions`, `edition_page_plans` and `edition_plan_wire`), §5 the extension rules. Section 3
is generated from the live database, not edited by hand; invariants and retention are in
`docs/data-model.md`. The diagram is a sketch; generated expressions appear as `...`, and triggers,
policies and migration order need the migrations.

| | |
|---|---|
| **Status** | Catalog snapshot. Migrations define the schema. Rationale lives in `docs/data-model.md`. |
| **Audience** | Backend devs, reviewers, agents writing migrations. |
| **Role** | Concrete schema, generated from the database. Section 3 is not edited by hand. |

The diagram is a sketch. For invariants and retention see [the data model](data-model.md). For triggers, policies and migration order inspect [the migrations](../backend/migrations/versions/).

**Section 3 is generated** from the live database by
`scripts/gen_schema_doc.py` (ADR-0004). It was hand-maintained until
2026-10-09 and had drifted: the file described 18 tables while the database had
19, and several definitions were wrong (`profile_item_seen` showed `seen_at`
and `ON DELETE CASCADE`, `editions.profile_id` showed `CASCADE`, `jobs` showed a
`done` state and a `BIGSERIAL` id). The snapshot is not executable DDL: generated expressions appear as `...`, and triggers and policies require separate inspection. To
change the DDL, write a migration and re-run the generator; never edit between
the `GENERATED-DDL` markers. Run `uv run python scripts/gen_schema_doc.py --check` against a database migrated to the intended revision. Require `up to date`, not just exit code zero: an unreachable database skips the comparison. CI does not currently enforce it.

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
    sources ||--|| source_state : "tracks"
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
        int schedule_schema
        timestamptz next_compose_at
        jsonb layout
        int layout_schema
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
        text config_hash
        bool allow_external_processing
        text catalog_ref
    }
    source_state {
        uuid source_id PK
        text health
        int consecutive_failures
        timestamptz next_fetch_at
        jsonb state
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
        text canonical_url
        int canonical_url_version
        int content_hash_version
        bytea content_hash
        timestamptz fetched_at
    }
    editions {
        uuid id PK
        uuid profile_id FK
        int number
        date local_date
        text trigger
        text status
        jsonb frozen_layout
        jsonb frozen_sources
        text composer_version
    }
```

Key reading:

- `users` owns everything. Every scoped query filters by `user_id`.
- `items` are stable identities. `item_versions` are immutable content.
- `editions` and their rows are frozen snapshots.
- The `edition_items` **and** `edition_cuts` FKs are composite to
  `(id, user_id)`, and the three retention edges
  (`edition_cuts.item_version_id`, `edition_cuts.source_id`,
  `profile_item_seen.first_edition_id`) use `ON DELETE SET NULL (column_list)`.
  The pointer can be lost; `user_id` cannot.

---

## 3. DDL

**Generated from the database** by `scripts/gen_schema_doc.py` (ADR-0004).
Do not edit this section by hand: run the script instead. Use the catalog comparison above before relying on this snapshot.

The prose around the DDL is hand-written and safe to edit. Types are rendered
for readability (`TIMESTAMPTZ`, `TEXT`); the migrations remain the executable
truth for exact spelling.

<!-- GENERATED-DDL: begin (scripts/gen_schema_doc.py) -->

### 3.1 Identity

Every user-owned row in the system hangs off one of these. `users` is
the account; `sessions` is how a browser proves it is that account. `invites`
and `instance_settings` are instance-level controls, and `audit_log` is the
append-only record of privileged actions.

``` sql
CREATE TABLE users (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    username TEXT NOT NULL,
    email TEXT,
    password_hash TEXT NOT NULL,
    timezone TEXT DEFAULT 'UTC' NOT NULL,
    interests TEXT[] DEFAULT '{}' NOT NULL,
    role TEXT DEFAULT 'user' NOT NULL,
    onboarded_at TIMESTAMPTZ,
    disabled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK (((interests IS NULL) OR (cardinality(interests) <= 50))),
    CHECK ((role = ANY (ARRAY['user'::text, 'admin'::text]))),
    CHECK ((timezone <> ''::text)),
    CHECK (((username ~ '^[a-z0-9_]{3,}$'::text) AND (username <> 'admin'::text))),
    UNIQUE (username)
);
CREATE UNIQUE INDEX users_email_lower_key ON users USING btree (lower(email)) WHERE (email IS NOT NULL);
```

``` sql
CREATE TABLE sessions (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    token_hash BYTEA NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    revoked_at TIMESTAMPTZ,
    PRIMARY KEY (id),
    UNIQUE (token_hash)
);
ALTER TABLE sessions ADD CONSTRAINT sessions_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
CREATE INDEX sessions_expires_at_idx ON sessions USING btree (expires_at);
CREATE INDEX sessions_user_id_idx ON sessions USING btree (user_id);
```

``` sql
CREATE TABLE invites (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    token_hash BYTEA NOT NULL,
    created_by UUID,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    used_by UUID,
    used_at TIMESTAMPTZ,
    PRIMARY KEY (id),
    UNIQUE (token_hash),
    CHECK (((used_by IS NULL) OR (used_at IS NOT NULL)))
);
ALTER TABLE invites ADD CONSTRAINT invites_created_by_fkey
  FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE invites ADD CONSTRAINT invites_used_by_fkey
  FOREIGN KEY (used_by) REFERENCES users(id) ON DELETE SET NULL;
```

``` sql
CREATE TABLE instance_settings (
    key TEXT NOT NULL,
    value JSONB NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (key)
);
```

``` sql
CREATE TABLE audit_log (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY NOT NULL,
    actor_id UUID,
    action TEXT NOT NULL,
    target_type TEXT,
    target_id TEXT,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id)
);
ALTER TABLE audit_log ADD CONSTRAINT audit_log_actor_id_fkey
  FOREIGN KEY (actor_id) REFERENCES users(id) ON DELETE SET NULL;
CREATE INDEX audit_log_actor_id_idx ON audit_log USING btree (actor_id) WHERE (actor_id IS NOT NULL);
CREATE INDEX audit_log_created_at_idx ON audit_log USING btree (created_at DESC);
```

``` sql
CREATE TABLE worker_heartbeat (
    worker_id TEXT NOT NULL,
    last_beat_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    info JSONB DEFAULT '{}' NOT NULL,
    PRIMARY KEY (worker_id)
);
```

``` sql
CREATE TABLE connections (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    provider TEXT NOT NULL,
    external_account_id TEXT NOT NULL,
    display_name TEXT DEFAULT '' NOT NULL,
    scopes TEXT[] DEFAULT '{}' NOT NULL,
    refresh_token_encrypted BYTEA,
    access_token_encrypted BYTEA,
    access_expires_at TIMESTAMPTZ,
    status TEXT DEFAULT 'connected' NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (user_id, provider, external_account_id),
    UNIQUE (id, user_id),
    CHECK ((provider = 'spotify'::text)),
    CHECK ((status = ANY (ARRAY['connected'::text, 'needs_reconnect'::text])))
);
ALTER TABLE connections ADD CONSTRAINT connections_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
```

``` sql
CREATE TABLE connection_states (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    provider TEXT NOT NULL,
    state_hash TEXT NOT NULL,
    code_verifier_encrypted BYTEA NOT NULL,
    return_to TEXT DEFAULT '/sources' NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ,
    PRIMARY KEY (id),
    CHECK ((provider = 'spotify'::text)),
    CHECK (("left"(return_to, 1) = '/'::text)),
    UNIQUE (state_hash)
);
ALTER TABLE connection_states ADD CONSTRAINT connection_states_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
CREATE INDEX connection_states_expires_at_idx ON connection_states USING btree (expires_at);
```

### 3.2 Papers

A *paper* (also called a profile) is one configured newspaper: a
schedule, a layout, and a set of linked sources. `profiles` holds the
configuration and `profile_sources` the links, which is why a source can serve
several papers at once. `profile_desks` records section choices per paper.

``` sql
CREATE TABLE profiles (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    name TEXT NOT NULL,
    schedule JSONB NOT NULL,
    next_compose_at TIMESTAMPTZ,
    layout JSONB NOT NULL,
    layout_schema INT NOT NULL GENERATED ALWAYS AS ... STORED,
    schedule_schema INT NOT NULL GENERATED ALWAYS AS ... STORED,
    archived_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    composer TEXT DEFAULT 'curated' NOT NULL,  -- migration 0042 (legacy rows flipped; downgrade restores default only)
    PRIMARY KEY (id),
    CHECK ((composer = ANY (ARRAY['legacy'::text, 'intent'::text, 'curated'::text]))),
    UNIQUE (id, user_id),
    CHECK ((jsonb_typeof(layout) = 'object'::text)),
    CHECK ((jsonb_typeof(schedule) = 'object'::text))
);
ALTER TABLE profiles ADD CONSTRAINT profiles_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT;
CREATE INDEX profiles_due_idx ON profiles USING btree (next_compose_at) WHERE ((archived_at IS NULL) AND (next_compose_at IS NOT NULL));
CREATE INDEX profiles_user_id_idx ON profiles USING btree (user_id);
```

``` sql
CREATE TABLE profile_sources (
    profile_id UUID NOT NULL,
    source_id UUID NOT NULL,
    alias TEXT NOT NULL,
    priority SMALLINT DEFAULT 3 NOT NULL,
    muted BOOLEAN DEFAULT false NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    user_id UUID NOT NULL,
    desk TEXT,
    treatment TEXT,
    PRIMARY KEY (profile_id, source_id),
    CHECK ((alias ~ '^[a-z0-9][a-z0-9-]{0,31}$'::text)),
    CHECK (((priority >= 1) AND (priority <= 5))),
    UNIQUE (profile_id, alias),
    CHECK (((treatment IS NULL) OR (treatment = ANY (ARRAY['always_feature'::text, 'list_only'::text]))))
);
ALTER TABLE profile_sources ADD CONSTRAINT profile_sources_profile_id_user_fkey
  FOREIGN KEY (profile_id, user_id) REFERENCES profiles(id, user_id) ON DELETE CASCADE;
ALTER TABLE profile_sources ADD CONSTRAINT profile_sources_source_id_user_fkey
  FOREIGN KEY (source_id, user_id) REFERENCES sources(id, user_id) ON DELETE RESTRICT;
CREATE INDEX profile_sources_source_id_idx ON profile_sources USING btree (source_id);
CREATE INDEX profile_sources_user_id_idx ON profile_sources USING btree (user_id);
```

``` sql
CREATE TABLE follow_episodes (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    profile_id UUID NOT NULL,
    source_id UUID NOT NULL,
    opened_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    closed_at TIMESTAMPTZ,
    PRIMARY KEY (id),
    CHECK (((closed_at IS NULL) OR (closed_at >= opened_at)))
);
ALTER TABLE follow_episodes ADD CONSTRAINT follow_episodes_profile_id_user_fkey
  FOREIGN KEY (profile_id, user_id) REFERENCES profiles(id, user_id) ON DELETE CASCADE;
ALTER TABLE follow_episodes ADD CONSTRAINT follow_episodes_source_id_user_fkey
  FOREIGN KEY (source_id, user_id) REFERENCES sources(id, user_id) ON DELETE CASCADE;
CREATE UNIQUE INDEX follow_episodes_open_uq ON follow_episodes USING btree (user_id, profile_id, source_id) WHERE (closed_at IS NULL);
```

``` sql
CREATE TABLE profile_desks (
    profile_id UUID NOT NULL,
    user_id UUID NOT NULL,
    desk_id TEXT NOT NULL,
    room TEXT DEFAULT 'usual' NOT NULL,
    hidden BOOLEAN DEFAULT false NOT NULL,
    position SMALLINT,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (profile_id, desk_id),
    CHECK ((("position" IS NULL) OR ("position" >= 0))),
    CHECK ((room = ANY (ARRAY['less'::text, 'usual'::text, 'more'::text])))
);
ALTER TABLE profile_desks ADD CONSTRAINT profile_desks_profile_id_user_fkey
  FOREIGN KEY (profile_id, user_id) REFERENCES profiles(id, user_id) ON DELETE CASCADE;
```

``` sql
CREATE TABLE profile_item_seen (
    profile_id UUID NOT NULL,
    item_id UUID NOT NULL,
    first_edition_id UUID,
    first_seen_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    user_id UUID NOT NULL,
    canonical_url TEXT,
    canonical_url_version SMALLINT,
    PRIMARY KEY (profile_id, item_id),
    CHECK (((canonical_url IS NULL) = (canonical_url_version IS NULL)))
);
ALTER TABLE profile_item_seen ADD CONSTRAINT profile_item_seen_first_edition_id_user_fkey
  FOREIGN KEY (first_edition_id, user_id) REFERENCES editions(id, user_id) ON DELETE SET NULL (first_edition_id);
ALTER TABLE profile_item_seen ADD CONSTRAINT profile_item_seen_item_id_user_fkey
  FOREIGN KEY (item_id, user_id) REFERENCES items(id, user_id) ON DELETE RESTRICT;
ALTER TABLE profile_item_seen ADD CONSTRAINT profile_item_seen_profile_id_user_fkey
  FOREIGN KEY (profile_id, user_id) REFERENCES profiles(id, user_id) ON DELETE CASCADE;
CREATE INDEX profile_item_seen_first_edition_id_idx ON profile_item_seen USING btree (first_edition_id) WHERE (first_edition_id IS NOT NULL);
CREATE INDEX profile_item_seen_item_id_idx ON profile_item_seen USING btree (item_id);
CREATE INDEX profile_item_seen_url_idx ON profile_item_seen USING btree (profile_id, canonical_url) WHERE (canonical_url IS NOT NULL);
CREATE INDEX profile_item_seen_user_id_idx ON profile_item_seen USING btree (user_id);
```

### 3.3 Sources and the pool

`sources` is user configuration; `source_state` is the worker's fetch
bookkeeping, kept in its own narrow table so a poll does not rewrite the config
row. `items` is stable identity and `item_versions` is the immutable history of
what that item said.

``` sql
CREATE TABLE sources (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    plugin_id TEXT NOT NULL,
    name TEXT NOT NULL,
    config JSONB DEFAULT '{}' NOT NULL,
    secrets_encrypted BYTEA,
    tags TEXT[] DEFAULT '{}' NOT NULL,
    enabled BOOLEAN DEFAULT true NOT NULL,
    schedule_override JSONB,
    archived_at TIMESTAMPTZ,
    config_hash TEXT NOT NULL,
    allow_external_processing BOOLEAN DEFAULT false NOT NULL,
    catalog_ref TEXT,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    stated_name TEXT,
    display_alias TEXT,
    PRIMARY KEY (id),
    CHECK ((jsonb_typeof(config) = 'object'::text)),
    CHECK (((display_alias IS NULL) OR ((btrim(display_alias) <> ''::text) AND (length(display_alias) <= 60)))),
    UNIQUE (id, user_id),
    CHECK ((name <> ''::text)),
    CHECK (((stated_name IS NULL) OR (btrim(stated_name) <> ''::text)))
);
ALTER TABLE sources ADD CONSTRAINT sources_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT;
CREATE UNIQUE INDEX sources_config_hash_uq ON sources USING btree (user_id, plugin_id, config_hash);
CREATE INDEX sources_user_id_idx ON sources USING btree (user_id);
CREATE INDEX sources_user_name_idx ON sources USING btree (user_id, lower(name), id);
```

``` sql
CREATE TABLE source_state (
    source_id UUID NOT NULL,
    health TEXT DEFAULT 'unknown' NOT NULL,
    consecutive_failures INT DEFAULT 0 NOT NULL,
    next_fetch_at TIMESTAMPTZ,
    state JSONB DEFAULT '{}' NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (source_id),
    CHECK ((consecutive_failures >= 0)),
    CHECK ((health = ANY (ARRAY['unknown'::text, 'ok'::text, 'degraded'::text, 'failed'::text]))),
    CHECK ((jsonb_typeof(state) = 'object'::text))
);
ALTER TABLE source_state ADD CONSTRAINT source_state_source_id_fkey
  FOREIGN KEY (source_id) REFERENCES sources(id) ON DELETE CASCADE;
CREATE INDEX source_state_due_idx ON source_state USING btree (next_fetch_at) WHERE (next_fetch_at IS NOT NULL);
```

``` sql
CREATE TABLE source_runs (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY NOT NULL,
    source_id UUID NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    status TEXT NOT NULL,
    error_code TEXT,
    error_detail TEXT,
    items_seen INT DEFAULT 0 NOT NULL,
    items_new INT DEFAULT 0 NOT NULL,
    items_invalid INT DEFAULT 0 NOT NULL,
    duration_ms INT,
    user_id UUID NOT NULL,
    PRIMARY KEY (id),
    CHECK (((items_seen >= 0) AND (items_new >= 0) AND (items_invalid >= 0))),
    CHECK (((duration_ms IS NULL) OR (duration_ms >= 0))),
    CHECK (((status = 'running'::text) OR (finished_at IS NOT NULL))),
    CHECK ((status = ANY (ARRAY['running'::text, 'ok'::text, 'partial'::text, 'failed'::text])))
);
ALTER TABLE source_runs ADD CONSTRAINT source_runs_source_id_user_fkey
  FOREIGN KEY (source_id, user_id) REFERENCES sources(id, user_id) ON DELETE CASCADE;
CREATE UNIQUE INDEX source_runs_id_user_uq ON source_runs USING btree (id, user_id);
CREATE INDEX source_runs_source_started_idx ON source_runs USING btree (source_id, started_at DESC);
CREATE INDEX source_runs_user_id_idx ON source_runs USING btree (user_id);
```

``` sql
CREATE TABLE items (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    source_id UUID NOT NULL,
    external_id TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    user_id UUID NOT NULL,
    PRIMARY KEY (id),
    CHECK ((external_id <> ''::text)),
    UNIQUE (id, user_id),
    UNIQUE (source_id, external_id)
);
ALTER TABLE items ADD CONSTRAINT items_source_id_user_fkey
  FOREIGN KEY (source_id, user_id) REFERENCES sources(id, user_id) ON DELETE RESTRICT;
CREATE UNIQUE INDEX items_id_source_user_uq ON items USING btree (id, source_id, user_id);
CREATE INDEX items_source_created_idx ON items USING btree (source_id, created_at DESC);
CREATE INDEX items_user_id_idx ON items USING btree (user_id);
```

``` sql
CREATE TABLE item_versions (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    item_id UUID NOT NULL,
    type TEXT NOT NULL,
    schema_version INT NOT NULL,
    title TEXT,
    url TEXT,
    canonical_url TEXT,
    canonical_url_version SMALLINT,
    published_at TIMESTAMPTZ,
    payload JSONB NOT NULL,
    content_hash BYTEA NOT NULL,
    content_hash_version SMALLINT NOT NULL,
    fetched_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    user_id UUID NOT NULL,
    revision BIGINT NOT NULL,
    source_run_id BIGINT,
    PRIMARY KEY (id),
    CHECK (((canonical_url IS NULL) = (canonical_url_version IS NULL))),
    CHECK ((content_hash_version >= 1)),
    UNIQUE (id, user_id),
    UNIQUE (item_id, revision),
    CHECK ((jsonb_typeof(payload) = 'object'::text)),
    CHECK ((schema_version >= 1)),
    CHECK ((type <> ''::text))
);
ALTER TABLE item_versions ADD CONSTRAINT item_versions_item_id_user_fkey
  FOREIGN KEY (item_id, user_id) REFERENCES items(id, user_id) ON DELETE RESTRICT;
ALTER TABLE item_versions ADD CONSTRAINT item_versions_source_run_id_user_fkey
  FOREIGN KEY (source_run_id, user_id) REFERENCES source_runs(id, user_id) ON DELETE SET NULL;
CREATE UNIQUE INDEX item_versions_id_item_user_uq ON item_versions USING btree (id, item_id, user_id);
CREATE INDEX item_versions_uid_canonical_idx ON item_versions USING btree (user_id, canonical_url) WHERE (canonical_url IS NOT NULL);
CREATE INDEX item_versions_user_id_idx ON item_versions USING btree (user_id);
```

``` sql
CREATE TABLE recipes (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    name TEXT NOT NULL,
    recipe JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK ((name <> ''::text)),
    CHECK ((jsonb_typeof(recipe) = 'object'::text)),
    UNIQUE (user_id, name)
);
ALTER TABLE recipes ADD CONSTRAINT recipes_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
CREATE INDEX recipes_user_id_created_idx ON recipes USING btree (user_id, created_at);
```

### 3.4 Editions

An edition preserves the result: `edition_page_plans` curated pages, `edition_plan_wire`
the reader's slices, `edition_items` membership and legacy placement; cuts retained.

``` sql
CREATE TABLE editions (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    profile_id UUID NOT NULL,
    number INT NOT NULL,
    local_date DATE NOT NULL,
    composed_at TIMESTAMPTZ NOT NULL,
    trigger TEXT NOT NULL,
    status TEXT NOT NULL,
    frozen_layout JSONB NOT NULL,
    frozen_sources JSONB NOT NULL,
    composer_version TEXT NOT NULL,
    cut_window_count INT DEFAULT 0 NOT NULL,
    cut_seen_count INT DEFAULT 0 NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    user_id UUID NOT NULL,
    page_count INT,
    geometry JSONB,
    type_spec JSONB,
    layout_schema INT GENERATED ALWAYS AS ... STORED,
    notes JSONB,
    composer_plan JSONB,
    composer_reasons JSONB,
    PRIMARY KEY (id),
    CHECK ((cut_seen_count >= 0)),
    CHECK ((cut_window_count >= 0)),
    CHECK ((jsonb_typeof(frozen_layout) = 'object'::text)),
    CHECK ((jsonb_typeof(frozen_sources) = 'object'::text)),
    CHECK (((geometry IS NULL) OR (jsonb_typeof(geometry) = 'object'::text))),
    UNIQUE (id, user_id),
    CHECK ((number >= 1)),
    CHECK (((page_count IS NULL) OR (page_count >= 1))),
    UNIQUE (profile_id, number),
    CHECK ((status = 'ready'::text)),
    CHECK ((trigger = ANY (ARRAY['schedule'::text, 'manual'::text, 'catchup'::text]))),
    CHECK (((type_spec IS NULL) OR (jsonb_typeof(type_spec) = 'object'::text)))
);
ALTER TABLE editions ADD CONSTRAINT editions_profile_id_user_fkey
  FOREIGN KEY (profile_id, user_id) REFERENCES profiles(id, user_id) ON DELETE RESTRICT;
CREATE INDEX editions_list_idx ON editions USING btree (profile_id, user_id, composed_at DESC, id DESC);
CREATE INDEX editions_profile_date_idx ON editions USING btree (profile_id, local_date DESC);
CREATE INDEX editions_user_id_idx ON editions USING btree (user_id);
```

``` sql
CREATE TABLE edition_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY NOT NULL,
    edition_id UUID NOT NULL,
    section_key TEXT NOT NULL,
    position INT NOT NULL,
    item_version_id UUID NOT NULL,
    display JSONB DEFAULT '{}' NOT NULL,
    reasons JSONB NOT NULL,
    user_id UUID NOT NULL,
    page TEXT,
    row SMALLINT,
    col SMALLINT,
    col_span SMALLINT,
    row_span SMALLINT,
    block_key TEXT,
    role TEXT,
    part SMALLINT,
    parts SMALLINT,
    continues_on_page TEXT,
    continued_from_page TEXT,
    lines INT,
    block_start SMALLINT,
    block_end SMALLINT,
    PRIMARY KEY (id),
    CHECK (((block_start IS NULL) OR (block_end IS NULL) OR ((block_start >= 0) AND (block_end >= block_start)))),
    CHECK ((jsonb_typeof(display) = 'object'::text)),
    UNIQUE (edition_id, section_key, "position"),
    CHECK (((("row" IS NULL) OR ("row" >= 0)) AND ((col IS NULL) OR (col >= 0)) AND ((col_span IS NULL) OR (col_span >= 1)) AND ((row_span IS NULL) OR (row_span >= 1)))),
    CHECK (((lines IS NULL) OR (lines >= 0))),
    CHECK (((page IS NULL) OR (page ~ '^[A-Z]{1,2}[0-9]{1,3}$'::text))),
    CHECK ((((continues_on_page IS NULL) OR (continues_on_page ~ '^[A-Z]{1,2}[0-9]{1,3}$'::text)) AND ((continued_from_page IS NULL) OR (continued_from_page ~ '^[A-Z]{1,2}[0-9]{1,3}$'::text)))),
    CHECK (((part IS NULL) OR (parts IS NULL) OR ((part >= 1) AND (parts >= 1) AND (part <= parts)))),
    CHECK (((page IS NULL) OR (("row" IS NOT NULL) AND (col IS NOT NULL) AND (col_span IS NOT NULL) AND (row_span IS NOT NULL) AND (block_key IS NOT NULL) AND (role IS NOT NULL)))),
    CHECK (("position" >= 0)),
    CHECK (((jsonb_typeof(reasons) = 'array'::text) AND (jsonb_array_length(reasons) > 0) AND (NOT jsonb_path_exists(reasons, '$[*]?((((!(exists (@."kind")) || !(exists (@."code"))) || !(exists (@."params"))) || @."kind".type() != "string") || @."code".type() != "string")'::jsonpath)))),
    CHECK (((role IS NULL) OR (role = ANY (ARRAY['main'::text, 'filler'::text, 'pull_quote'::text])))),
    CHECK (((parts IS NULL) OR (parts = 1) OR ((block_start IS NOT NULL) AND (block_end IS NOT NULL))))
);
ALTER TABLE edition_items ADD CONSTRAINT edition_items_edition_id_user_fkey
  FOREIGN KEY (edition_id, user_id) REFERENCES editions(id, user_id) ON DELETE RESTRICT;
ALTER TABLE edition_items ADD CONSTRAINT edition_items_item_version_id_user_fkey
  FOREIGN KEY (item_version_id, user_id) REFERENCES item_versions(id, user_id) ON DELETE RESTRICT;
CREATE INDEX edition_items_item_version_idx ON edition_items USING btree (item_version_id);
CREATE UNIQUE INDEX edition_items_part_once_idx ON edition_items USING btree (edition_id, item_version_id, block_key, part) WHERE (part IS NOT NULL);
CREATE UNIQUE INDEX edition_items_unplaced_once_idx ON edition_items USING btree (edition_id, item_version_id) WHERE (part IS NULL);
CREATE INDEX edition_items_user_id_idx ON edition_items USING btree (user_id);
```

``` sql
CREATE TABLE edition_cuts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY NOT NULL,
    edition_id UUID NOT NULL,
    section_key TEXT NOT NULL,
    item_version_id UUID,
    source_id UUID,
    title_snapshot TEXT,
    url_snapshot TEXT,
    reasons JSONB NOT NULL,
    user_id UUID NOT NULL,
    PRIMARY KEY (id),
    CHECK (((jsonb_typeof(reasons) = 'array'::text) AND (jsonb_array_length(reasons) > 0) AND (NOT jsonb_path_exists(reasons, '$[*]?((((!(exists (@."kind")) || !(exists (@."code"))) || !(exists (@."params"))) || @."kind".type() != "string") || @."code".type() != "string")'::jsonpath))))
);
ALTER TABLE edition_cuts ADD CONSTRAINT edition_cuts_edition_id_user_fkey
  FOREIGN KEY (edition_id, user_id) REFERENCES editions(id, user_id) ON DELETE RESTRICT;
ALTER TABLE edition_cuts ADD CONSTRAINT edition_cuts_item_version_id_user_fkey
  FOREIGN KEY (item_version_id, user_id) REFERENCES item_versions(id, user_id) ON DELETE SET NULL (item_version_id);
ALTER TABLE edition_cuts ADD CONSTRAINT edition_cuts_source_id_user_fkey
  FOREIGN KEY (source_id, user_id) REFERENCES sources(id, user_id) ON DELETE SET NULL (source_id);
CREATE INDEX edition_cuts_edition_idx ON edition_cuts USING btree (edition_id);
CREATE INDEX edition_cuts_item_version_idx ON edition_cuts USING btree (item_version_id) WHERE (item_version_id IS NOT NULL);
CREATE INDEX edition_cuts_source_id_idx ON edition_cuts USING btree (source_id) WHERE (source_id IS NOT NULL);
CREATE INDEX edition_cuts_user_id_idx ON edition_cuts USING btree (user_id);
```

``` sql
CREATE TABLE edition_page_plans (
    edition_id UUID NOT NULL,
    user_id UUID NOT NULL,
    frame_id TEXT NOT NULL,
    schema_version SMALLINT NOT NULL,
    page_plan JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (edition_id, frame_id),
    CHECK ((jsonb_typeof(page_plan) = 'object'::text)),
    CHECK ((schema_version >= 1))
);
ALTER TABLE edition_page_plans ADD CONSTRAINT edition_page_plans_edition_id_fkey
  FOREIGN KEY (edition_id) REFERENCES editions(id) ON DELETE CASCADE;
ALTER TABLE edition_page_plans ADD CONSTRAINT edition_page_plans_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
CREATE INDEX idx_edition_page_plans_user ON edition_page_plans USING btree (user_id, edition_id);
```

``` sql
CREATE TABLE edition_plan_wire (
    edition_id UUID NOT NULL,
    user_id UUID NOT NULL,
    frame_id TEXT NOT NULL,
    page_n SMALLINT NOT NULL,
    gzip BYTEA NOT NULL,
    etag TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (edition_id, frame_id, page_n),
    CHECK ((etag <> ''::text)),
    CHECK ((octet_length(gzip) > 0)),
    CHECK ((page_n >= 0))
);
ALTER TABLE edition_plan_wire ADD CONSTRAINT edition_plan_wire_edition_id_fkey
  FOREIGN KEY (edition_id) REFERENCES editions(id) ON DELETE CASCADE;
ALTER TABLE edition_plan_wire ADD CONSTRAINT edition_plan_wire_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
CREATE INDEX idx_edition_plan_wire_user ON edition_plan_wire USING btree (user_id, edition_id);
```

``` sql
CREATE TABLE publication_requests (
    user_id UUID NOT NULL,
    profile_id UUID NOT NULL,
    request_key TEXT NOT NULL,
    edition_id UUID NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (user_id, profile_id, request_key),
    UNIQUE (edition_id)
);
ALTER TABLE publication_requests ADD CONSTRAINT publication_requests_edition_id_user_fkey
  FOREIGN KEY (edition_id, user_id) REFERENCES editions(id, user_id) ON DELETE CASCADE;
ALTER TABLE publication_requests ADD CONSTRAINT publication_requests_profile_id_user_fkey
  FOREIGN KEY (profile_id, user_id) REFERENCES profiles(id, user_id) ON DELETE CASCADE;
```

``` sql
CREATE TABLE qualifications (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    profile_id UUID NOT NULL,
    source_id UUID NOT NULL,
    item_id UUID NOT NULL,
    item_version_id UUID NOT NULL,
    evidence_key TEXT NOT NULL,
    edition_id UUID,
    decided_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK ((evidence_key <> ''::text)),
    UNIQUE (user_id, profile_id, item_version_id, evidence_key),
    UNIQUE (id, user_id)
);
ALTER TABLE qualifications ADD CONSTRAINT qualifications_edition_id_user_fkey
  FOREIGN KEY (edition_id, user_id) REFERENCES editions(id, user_id) ON DELETE CASCADE;
ALTER TABLE qualifications ADD CONSTRAINT qualifications_item_id_source_id_user_fkey
  FOREIGN KEY (item_id, source_id, user_id) REFERENCES items(id, source_id, user_id) ON DELETE RESTRICT;
ALTER TABLE qualifications ADD CONSTRAINT qualifications_item_version_id_item_id_user_fkey
  FOREIGN KEY (item_version_id, item_id, user_id) REFERENCES item_versions(id, item_id, user_id) ON DELETE RESTRICT;
ALTER TABLE qualifications ADD CONSTRAINT qualifications_profile_id_user_fkey
  FOREIGN KEY (profile_id, user_id) REFERENCES profiles(id, user_id) ON DELETE CASCADE;
ALTER TABLE qualifications ADD CONSTRAINT qualifications_source_id_user_fkey
  FOREIGN KEY (source_id, user_id) REFERENCES sources(id, user_id) ON DELETE CASCADE;
```

``` sql
CREATE TABLE qualification_matches (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    qualification_id UUID NOT NULL,
    rule_key TEXT NOT NULL,
    reason JSONB NOT NULL,
    PRIMARY KEY (id),
    CHECK ((jsonb_typeof(reason) = 'object'::text)),
    UNIQUE (qualification_id, rule_key)
);
ALTER TABLE qualification_matches ADD CONSTRAINT qualification_matches_qualification_id_user_fkey
  FOREIGN KEY (qualification_id, user_id) REFERENCES qualifications(id, user_id) ON DELETE CASCADE;
```

### 3.5 Instance-level

Tables that belong to the instance rather than to a user. `jobs` is
the work queue; `plugins` is what the worker found at startup.

``` sql
CREATE TABLE plugins (
    id TEXT NOT NULL,
    version TEXT NOT NULL,
    manifest JSONB NOT NULL,
    loaded BOOLEAN NOT NULL,
    error TEXT,
    scanned_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK ((jsonb_typeof(manifest) = 'object'::text))
);
```

``` sql
CREATE TABLE jobs (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY NOT NULL,
    kind TEXT NOT NULL,
    payload JSONB DEFAULT '{}' NOT NULL,
    state TEXT DEFAULT 'pending' NOT NULL,
    run_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    attempts INT DEFAULT 0 NOT NULL,
    max_attempts INT DEFAULT 5 NOT NULL,
    locked_by TEXT,
    locked_at TIMESTAMPTZ,
    last_error TEXT,
    dedupe_key TEXT,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    user_id UUID,
    result JSONB,
    PRIMARY KEY (id),
    CHECK ((attempts >= 0)),
    CHECK ((kind <> ''::text)),
    CHECK ((max_attempts >= 1)),
    CHECK ((jsonb_typeof(payload) = 'object'::text)),
    CHECK ((state = ANY (ARRAY['pending'::text, 'running'::text, 'succeeded'::text, 'failed'::text, 'dead'::text])))
);
CREATE UNIQUE INDEX jobs_dedupe_active_uq ON jobs USING btree (dedupe_key) WHERE ((state = ANY (ARRAY['pending'::text, 'running'::text])) AND (dedupe_key IS NOT NULL));
CREATE INDEX jobs_pending_run_at_idx ON jobs USING btree (run_at, id) WHERE (state = 'pending'::text);
CREATE INDEX jobs_stale_running_idx ON jobs USING btree (locked_at) WHERE (state = 'running'::text);
CREATE INDEX jobs_user_id_idx ON jobs USING btree (user_id) WHERE (user_id IS NOT NULL);
```

``` sql
CREATE TABLE instance_secrets (
    name TEXT NOT NULL,
    payload BYTEA NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_by UUID,
    PRIMARY KEY (name),
    CHECK ((length(payload) > 0))
);
ALTER TABLE instance_secrets ADD CONSTRAINT instance_secrets_updated_by_fkey
  FOREIGN KEY (updated_by) REFERENCES users(id) ON DELETE SET NULL;
```

``` sql
CREATE TABLE auth_throttle (
    scope TEXT NOT NULL,
    key TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    attempts INT DEFAULT 0 NOT NULL,
    PRIMARY KEY (scope, key, window_start),
    CHECK ((attempts >= 0))
);
CREATE INDEX auth_throttle_window_start_idx ON auth_throttle USING btree (window_start);
```

### 3.6 Reading and writing

A mark in the margin is the reader's (ADR-0014), and a notebook note
keeps its own identity and the material it keeps (ADR-0025). A note points at
marks and items through composite foreign keys, so a link across two readers is
a foreign-key violation rather than a bug a test has to catch. Notebook appearance
belongs to the account; responsive workspace geometry stays on each device
(ADR-0026).

``` sql
CREATE TABLE item_reads (
    user_id UUID NOT NULL,
    edition_id UUID NOT NULL,
    item_id UUID NOT NULL,
    read_at TIMESTAMPTZ,
    seen_at TIMESTAMPTZ,
    passed_at TIMESTAMPTZ,
    depth_bp SMALLINT DEFAULT 0 NOT NULL,
    dismissed_at TIMESTAMPTZ,
    PRIMARY KEY (user_id, edition_id, item_id),
    CHECK (((read_at IS NOT NULL) OR (seen_at IS NOT NULL) OR (passed_at IS NOT NULL) OR (dismissed_at IS NOT NULL))),
    CHECK (((depth_bp >= 0) AND (depth_bp <= 10000))),
    CHECK (((depth_bp = 0) OR (read_at IS NOT NULL)))
);
ALTER TABLE item_reads ADD CONSTRAINT item_reads_edition_id_fkey
  FOREIGN KEY (edition_id) REFERENCES editions(id) ON DELETE CASCADE;
ALTER TABLE item_reads ADD CONSTRAINT item_reads_item_id_fkey
  FOREIGN KEY (item_id) REFERENCES items(id) ON DELETE CASCADE;
ALTER TABLE item_reads ADD CONSTRAINT item_reads_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
CREATE INDEX item_reads_edition_idx ON item_reads USING btree (user_id, edition_id);
CREATE INDEX item_reads_item_idx ON item_reads USING btree (user_id, item_id);
```

``` sql
CREATE TABLE item_highlights (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    item_version_id UUID NOT NULL,
    block_index INT NOT NULL,
    start_offset INT NOT NULL,
    end_offset INT NOT NULL,
    quote TEXT NOT NULL,
    colour TEXT DEFAULT 'amber' NOT NULL,
    note TEXT,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    origin_edition_id UUID,
    origin_title TEXT,
    origin_url TEXT,
    origin_source_name TEXT,
    PRIMARY KEY (id),
    CHECK ((block_index >= 0)),
    CHECK ((colour = ANY (ARRAY['amber'::text, 'sky'::text, 'rose'::text, 'sage'::text]))),
    UNIQUE (id, user_id),
    CHECK ((end_offset > start_offset)),
    CHECK ((start_offset >= 0))
);
ALTER TABLE item_highlights ADD CONSTRAINT item_highlights_item_version_id_fkey
  FOREIGN KEY (item_version_id) REFERENCES item_versions(id) ON DELETE RESTRICT;
ALTER TABLE item_highlights ADD CONSTRAINT item_highlights_origin_edition_id_fkey
  FOREIGN KEY (origin_edition_id) REFERENCES editions(id) ON DELETE SET NULL;
ALTER TABLE item_highlights ADD CONSTRAINT item_highlights_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
CREATE UNIQUE INDEX item_highlights_once_idx ON item_highlights USING btree (user_id, item_version_id, block_index, start_offset, end_offset);
CREATE INDEX item_highlights_version_idx ON item_highlights USING btree (item_version_id, block_index);
```

``` sql
CREATE TABLE notes (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    title TEXT NOT NULL,
    body TEXT DEFAULT '' NOT NULL,
    properties JSONB DEFAULT '[]' NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (id, user_id),
    CHECK ((jsonb_typeof(properties) = 'array'::text)),
    CHECK ((title <> ''::text)),
    UNIQUE (user_id, title)
);
ALTER TABLE notes ADD CONSTRAINT notes_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
```

``` sql
CREATE TABLE note_marks (
    note_id UUID NOT NULL,
    user_id UUID NOT NULL,
    highlight_id UUID NOT NULL,
    position INT DEFAULT 0 NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (note_id, highlight_id),
    CHECK (("position" >= 0))
);
ALTER TABLE note_marks ADD CONSTRAINT note_marks_highlight_id_user_fkey
  FOREIGN KEY (highlight_id, user_id) REFERENCES item_highlights(id, user_id) ON DELETE CASCADE;
ALTER TABLE note_marks ADD CONSTRAINT note_marks_note_id_user_fkey
  FOREIGN KEY (note_id, user_id) REFERENCES notes(id, user_id) ON DELETE CASCADE;
CREATE INDEX note_marks_highlight_idx ON note_marks USING btree (highlight_id);
```

``` sql
CREATE TABLE note_sources (
    note_id UUID NOT NULL,
    user_id UUID NOT NULL,
    item_id UUID NOT NULL,
    position INT DEFAULT 0 NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    item_version_id UUID,
    PRIMARY KEY (note_id, item_id),
    CHECK (("position" >= 0))
);
ALTER TABLE note_sources ADD CONSTRAINT note_sources_item_id_user_fkey
  FOREIGN KEY (item_id, user_id) REFERENCES items(id, user_id) ON DELETE CASCADE;
ALTER TABLE note_sources ADD CONSTRAINT note_sources_item_version_id_user_fkey
  FOREIGN KEY (item_version_id, user_id) REFERENCES item_versions(id, user_id) ON DELETE RESTRICT;
ALTER TABLE note_sources ADD CONSTRAINT note_sources_note_id_user_fkey
  FOREIGN KEY (note_id, user_id) REFERENCES notes(id, user_id) ON DELETE CASCADE;
CREATE INDEX note_sources_item_idx ON note_sources USING btree (item_id);
```

``` sql
CREATE TABLE note_aside_marks (
    note_id UUID NOT NULL,
    user_id UUID NOT NULL,
    highlight_id UUID NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (note_id, highlight_id)
);
ALTER TABLE note_aside_marks ADD CONSTRAINT note_aside_marks_highlight_id_user_fkey
  FOREIGN KEY (highlight_id, user_id) REFERENCES item_highlights(id, user_id) ON DELETE CASCADE;
ALTER TABLE note_aside_marks ADD CONSTRAINT note_aside_marks_note_id_user_fkey
  FOREIGN KEY (note_id, user_id) REFERENCES notes(id, user_id) ON DELETE CASCADE;
CREATE INDEX note_aside_marks_highlight_idx ON note_aside_marks USING btree (highlight_id);
```

``` sql
CREATE TABLE notebook_prefs (
    user_id UUID NOT NULL,
    theme TEXT DEFAULT 'light' NOT NULL,
    accent TEXT DEFAULT 'default' NOT NULL,
    font TEXT DEFAULT 'serif' NOT NULL,
    size INT DEFAULT 19 NOT NULL,
    width TEXT DEFAULT 'focused' NOT NULL,
    density TEXT DEFAULT 'comfortable' NOT NULL,
    source_mode BOOLEAN DEFAULT false NOT NULL,
    PRIMARY KEY (user_id),
    CHECK ((accent = ANY (ARRAY['default'::text, 'blue'::text, 'sage'::text, 'plum'::text]))),
    CHECK ((density = ANY (ARRAY['comfortable'::text, 'compact'::text]))),
    CHECK ((font = ANY (ARRAY['serif'::text, 'sans'::text, 'mono'::text]))),
    CHECK (((size >= 15) AND (size <= 25))),
    CHECK ((theme = ANY (ARRAY['light'::text, 'sepia'::text, 'night'::text]))),
    CHECK ((width = ANY (ARRAY['focused'::text, 'full'::text])))
);
ALTER TABLE notebook_prefs ADD CONSTRAINT notebook_prefs_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
```

``` sql
CREATE TABLE reader_prefs (
    user_id UUID NOT NULL,
    pace TEXT DEFAULT 'paper' NOT NULL,
    pages SMALLINT DEFAULT '2'::smallint NOT NULL,
    text_size_px NUMERIC DEFAULT 17.0 NOT NULL,
    turn TEXT DEFAULT 'slide' NOT NULL,
    motion TEXT DEFAULT 'auto' NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (user_id),
    CHECK ((motion = ANY (ARRAY['auto'::text, 'reduce'::text]))),
    CHECK ((pace = ANY (ARRAY['paper'::text, 'magazine'::text]))),
    CHECK ((pages = ANY (ARRAY[1, 2]))),
    CHECK (((text_size_px >= (14)::numeric) AND (text_size_px <= (26)::numeric))),
    CHECK ((turn = ANY (ARRAY['none'::text, 'slide'::text])))
);
ALTER TABLE reader_prefs ADD CONSTRAINT reader_prefs_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
```

``` sql
CREATE TABLE appearance_prefs (
    user_id UUID NOT NULL,
    time_preference TEXT NOT NULL,
    PRIMARY KEY (user_id),
    CHECK ((time_preference = ANY (ARRAY['auto'::text, 'day'::text, 'night'::text])))
);
ALTER TABLE appearance_prefs ADD CONSTRAINT appearance_prefs_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
```

``` sql
CREATE TABLE weather_prefs (
    user_id UUID NOT NULL,
    location_version INT,
    label TEXT,
    latitude NUMERIC,
    longitude NUMERIC,
    unit TEXT NOT NULL,
    mode TEXT DEFAULT 'manual' NOT NULL,
    PRIMARY KEY (user_id),
    CHECK ((((location_version IS NULL) AND (label IS NULL) AND (latitude IS NULL) AND (longitude IS NULL)) OR ((location_version IS NOT NULL) AND (location_version = 1) AND (label IS NOT NULL) AND ((length(label) >= 1) AND (length(label) <= 200)) AND (latitude IS NOT NULL) AND ((latitude >= ('-90'::integer)::numeric) AND (latitude <= (90)::numeric)) AND (longitude IS NOT NULL) AND ((longitude >= ('-180'::integer)::numeric) AND (longitude <= (180)::numeric))))),
    CHECK ((mode = ANY (ARRAY['manual'::text, 'device'::text]))),
    CHECK (((location_version IS NOT NULL) OR (mode = 'manual'::text))),
    CHECK ((unit = ANY (ARRAY['F'::text, 'C'::text])))
);
ALTER TABLE weather_prefs ADD CONSTRAINT weather_prefs_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
```

### 3.7 Ungrouped tables

Review these tables and assign them to a section in GROUPS.

``` sql
CREATE TABLE read_clearings (
    user_id UUID NOT NULL,
    scope_key TEXT NOT NULL,
    generation BIGINT DEFAULT 0 NOT NULL,
    cleared_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (user_id, scope_key),
    CHECK ((generation >= 0))
);
ALTER TABLE read_clearings ADD CONSTRAINT read_clearings_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
```

<!-- GENERATED-DDL: end -->

---

## 4. How team members use this file

- **Backend devs.** The DDL is the contract. Migrations must match. If you need
  a new column, add it here and to a migration in the same PR.
- **Frontend devs.** Read the ER diagram. You never write SQL. You read the API
  responses that the API projects from these tables. The schema tells you what
  the API can expose.
- **Schema changes.** Check repository callers, migrations and the [data model](data-model.md).
  Follow the [documentation triggers](../harness/harness.toml).
- **Reviewers.** The invariants in `docs/data-model.md` are checkable against
  this file. If a migration violates an invariant, reject it.

---

## 5. Extension rules

- Add tables freely. Prefer a new side table over a new column on an existing
  one.
- Add columns only when nullability and default are clear.
- Never `UPDATE` a row in `item_versions` or `editions`. That breaks history.
- **Every persisted JSON or derived value carries its version.** `schedule` and
  `layout` carry a generated `*_schema` column; `canonical_url` and
  `content_hash` carry a `*_version`. A change to the derivation is a backfill
  scoped by that version.
- **Every append-heavy table has a retention policy.** The registry test covers
  the tables that pin `item_versions`; the full matrix is in
  `docs/data-model.md` (Invariants).
- Every new table that references `item_versions` must be added to the
  retention registry. A test enforces this. See `docs/extension-seams.md`.
- Every new user-scoped table must have a `user_id` column and an index on it. A
  repository test asserts scoping. `source_state` is the sole documented
  exception (worker-owned, reached through `source_id`).
