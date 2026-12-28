# Database schema

The concrete PostgreSQL catalog for the clean 43-table baseline. Migrations define the schema; rationale, invariants, retention and erase order live in [data model](data-model.md). Section 3 is generated from a database migrated to the single baseline revision (`0001_baseline`) by `scripts/gen_schema_doc.py`; never edit between the `GENERATED-DDL` markers. The snapshot is not executable DDL: generated expressions appear as `...`, and triggers, policies and migration order require the migrations.

## 1. Why Postgres only

The schema depends on PostgreSQL: `FOR UPDATE SKIP LOCKED` for the job queue, `RESTRICT` and column-list `SET NULL` for deletion safety, `JSONB` operators, `TEXT[]`, `TIMESTAMPTZ`, partial indexes and advisory locks. SQLite cannot provide these guarantees. Any PostgreSQL 17+ server works; [development setup](development-setup.md) and [development databases](development-databases.md) own local/test/production profiles and the dev-only reset path.

## 2. ER overview

The generated DDL in section 3 is the table catalog; there is no hand-maintained diagram. Core relations: `users` own `papers`, `sources` and `paper_sources`; `sources` yield `items` and `item_versions`; `papers` produce immutable `editions` with `edition_items`, `edition_cuts`, `edition_page_plans`, `edition_plan_wire` and publication evidence; `jobs`/`job_requests` hold the queue and its 24-hour replay baseline; reading tables keep highlights, reads, notes and kept material. [Data model](data-model.md) owns the entity map and invariants.

<!-- GENERATED-DDL: begin (scripts/gen_schema_doc.py) -->

### 3.1 Accounts

Every reader-owned row hangs off `users`. Sessions, auth throttles and
the five account preference rows live here.

``` sql
CREATE TABLE users (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    username TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    timezone TEXT DEFAULT 'UTC' NOT NULL,
    role TEXT DEFAULT 'user' NOT NULL,
    fetch_policy TEXT DEFAULT 'safe' NOT NULL,
    fetch_policy_warning_version TEXT,
    fetch_policy_acknowledged_at TIMESTAMPTZ,
    onboarded_at TIMESTAMPTZ,
    disabled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK (((fetch_policy <> 'stealth'::text) OR ((fetch_policy_warning_version = 'stealth-fetch-v1'::text) AND (fetch_policy_acknowledged_at IS NOT NULL)))),
    CHECK ((fetch_policy = ANY (ARRAY['safe'::text, 'stealth'::text]))),
    CHECK ((role = ANY (ARRAY['user'::text, 'admin'::text]))),
    CHECK ((timezone <> ''::text)),
    CHECK (((username ~ '^[a-z0-9_]{3,}$'::text) AND (username <> 'admin'::text))),
    UNIQUE (username)
);
```

``` sql
CREATE TABLE sessions (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    token_hash BYTEA NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (token_hash)
);
ALTER TABLE sessions ADD CONSTRAINT sessions_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
CREATE INDEX sessions_expires_at_idx ON sessions USING btree (expires_at);
CREATE INDEX sessions_user_id_idx ON sessions USING btree (user_id);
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

``` sql
CREATE TABLE music_follows (
    user_id UUID NOT NULL,
    schema_version INT DEFAULT 1 NOT NULL,
    artists JSONB DEFAULT '[]' NOT NULL,
    PRIMARY KEY (user_id),
    CHECK ((jsonb_typeof(artists) = 'array'::text)),
    CHECK ((schema_version = 1))
);
ALTER TABLE music_follows ADD CONSTRAINT music_follows_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
```

``` sql
CREATE TABLE reader_prefs (
    user_id UUID NOT NULL,
    pace TEXT DEFAULT 'paper' NOT NULL,
    pages SMALLINT DEFAULT 2 NOT NULL,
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

### 3.2 Papers

A paper is one configured newspaper. `papers` holds its schedule;
`paper_sources` links account sources; `paper_sections`, `paper_source_routes`
and `paper_section_graphs` hold its sections, source routes and routing graph.

``` sql
CREATE TABLE papers (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    name TEXT NOT NULL,
    schedule JSONB NOT NULL,
    next_compose_at TIMESTAMPTZ,
    schedule_schema INT NOT NULL GENERATED ALWAYS AS ... STORED,
    archived_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (id, user_id),
    CHECK ((jsonb_typeof(schedule) = 'object'::text))
);
ALTER TABLE papers ADD CONSTRAINT papers_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT;
CREATE INDEX papers_due_idx ON papers USING btree (next_compose_at) WHERE ((archived_at IS NULL) AND (next_compose_at IS NOT NULL));
CREATE INDEX papers_user_id_idx ON papers USING btree (user_id);
```

``` sql
CREATE TABLE paper_sources (
    paper_id UUID NOT NULL,
    source_id UUID NOT NULL,
    alias TEXT NOT NULL,
    priority SMALLINT DEFAULT 3 NOT NULL,
    muted BOOLEAN DEFAULT false NOT NULL,
    section_key TEXT,
    treatment TEXT,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    user_id UUID NOT NULL,
    PRIMARY KEY (paper_id, source_id),
    CHECK ((alias ~ '^[a-z0-9][a-z0-9-]{0,31}$'::text)),
    UNIQUE (paper_id, alias),
    CHECK (((priority >= 1) AND (priority <= 5))),
    CHECK (((treatment IS NULL) OR (treatment = ANY (ARRAY['always_feature'::text, 'list_only'::text]))))
);
ALTER TABLE paper_sources ADD CONSTRAINT paper_sources_paper_id_user_fkey
  FOREIGN KEY (paper_id, user_id) REFERENCES papers(id, user_id) ON DELETE CASCADE;
ALTER TABLE paper_sources ADD CONSTRAINT paper_sources_source_id_user_fkey
  FOREIGN KEY (source_id, user_id) REFERENCES sources(id, user_id) ON DELETE RESTRICT;
CREATE INDEX paper_sources_paper_user_idx ON paper_sources USING btree (paper_id, user_id);
CREATE INDEX paper_sources_source_user_idx ON paper_sources USING btree (source_id, user_id);
```

``` sql
CREATE TABLE paper_sections (
    paper_id UUID NOT NULL,
    section_key TEXT NOT NULL,
    user_id UUID NOT NULL,
    room TEXT DEFAULT 'usual' NOT NULL,
    hidden BOOLEAN DEFAULT false NOT NULL,
    position SMALLINT,
    name TEXT,
    parent_section_key TEXT,
    cloth TEXT,
    custom BOOLEAN DEFAULT false NOT NULL,
    intent JSONB,
    capabilities JSONB,
    required_capabilities JSONB,
    priority SMALLINT,
    cap SMALLINT,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (paper_id, section_key),
    CHECK (((cap IS NULL) OR (cap >= 1))),
    CHECK (((custom = false) OR (name IS NOT NULL))),
    CHECK (((parent_section_key IS NULL) OR (parent_section_key <> section_key))),
    CHECK ((("position" IS NULL) OR ("position" >= 0))),
    CHECK (((priority >= 0) AND (priority <= 99))),
    CHECK ((room = ANY (ARRAY['less'::text, 'usual'::text, 'more'::text])))
);
ALTER TABLE paper_sections ADD CONSTRAINT paper_sections_paper_id_user_fkey
  FOREIGN KEY (paper_id, user_id) REFERENCES papers(id, user_id) ON DELETE CASCADE;
ALTER TABLE paper_sections ADD CONSTRAINT paper_sections_parent_fkey
  FOREIGN KEY (paper_id, parent_section_key) REFERENCES paper_sections(paper_id, section_key) ON DELETE SET NULL (parent_section_key) DEFERRABLE INITIALLY DEFERRED;
CREATE INDEX paper_sections_paper_user_idx ON paper_sections USING btree (paper_id, user_id);
```

``` sql
CREATE TABLE paper_source_routes (
    paper_id UUID NOT NULL,
    source_id UUID NOT NULL,
    section_key TEXT NOT NULL,
    user_id UUID NOT NULL,
    relation TEXT NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (paper_id, source_id, section_key),
    CHECK ((relation = ANY (ARRAY['also'::text, 'never'::text])))
);
ALTER TABLE paper_source_routes ADD CONSTRAINT paper_source_routes_paper_id_source_id_fkey
  FOREIGN KEY (paper_id, source_id) REFERENCES paper_sources(paper_id, source_id) ON DELETE CASCADE;
ALTER TABLE paper_source_routes ADD CONSTRAINT paper_source_routes_paper_id_user_fkey
  FOREIGN KEY (paper_id, user_id) REFERENCES papers(id, user_id) ON DELETE CASCADE;
CREATE INDEX paper_source_routes_paper_user_idx ON paper_source_routes USING btree (paper_id, user_id);
```

``` sql
CREATE TABLE paper_section_graphs (
    paper_id UUID NOT NULL,
    user_id UUID NOT NULL,
    graph JSONB NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (paper_id),
    CHECK ((jsonb_typeof(graph) = 'object'::text))
);
ALTER TABLE paper_section_graphs ADD CONSTRAINT paper_section_graphs_paper_id_user_fkey
  FOREIGN KEY (paper_id, user_id) REFERENCES papers(id, user_id) ON DELETE CASCADE;
```

### 3.3 Sources and ingest

`sources` is account configuration and `source_state` is worker fetch
bookkeeping scoped to the same owner. `items` is stable identity and
`item_versions` is the append-only content history.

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
    removed_at TIMESTAMPTZ,
    config_hash TEXT NOT NULL,
    stated_name TEXT,
    display_alias TEXT,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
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
    user_id UUID NOT NULL,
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
ALTER TABLE source_state ADD CONSTRAINT source_state_source_id_user_fkey
  FOREIGN KEY (source_id, user_id) REFERENCES sources(id, user_id) ON DELETE CASCADE;
CREATE INDEX source_state_due_idx ON source_state USING btree (next_fetch_at) WHERE (next_fetch_at IS NOT NULL);
CREATE INDEX source_state_user_id_idx ON source_state USING btree (user_id);
```

``` sql
CREATE TABLE source_runs (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY NOT NULL,
    user_id UUID NOT NULL,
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
    fetch_policy TEXT DEFAULT 'safe' NOT NULL,
    policy_reason JSONB,
    PRIMARY KEY (id),
    CHECK (((items_seen >= 0) AND (items_new >= 0) AND (items_invalid >= 0))),
    CHECK (((duration_ms IS NULL) OR (duration_ms >= 0))),
    CHECK ((fetch_policy = ANY (ARRAY['safe'::text, 'stealth'::text]))),
    CHECK (((status = 'running'::text) = (finished_at IS NULL))),
    UNIQUE (id, user_id),
    CHECK (((policy_reason IS NULL) OR (jsonb_typeof(policy_reason) = 'object'::text))),
    CHECK ((status = ANY (ARRAY['running'::text, 'ok'::text, 'partial'::text, 'failed'::text])))
);
ALTER TABLE source_runs ADD CONSTRAINT source_runs_source_id_user_fkey
  FOREIGN KEY (source_id, user_id) REFERENCES sources(id, user_id) ON DELETE CASCADE;
CREATE INDEX source_runs_source_started_idx ON source_runs USING btree (source_id, started_at DESC);
CREATE INDEX source_runs_user_id_idx ON source_runs USING btree (user_id);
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

``` sql
CREATE TABLE items (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    source_id UUID NOT NULL,
    external_id TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK ((external_id <> ''::text)),
    UNIQUE (id, source_id, user_id),
    UNIQUE (id, user_id),
    UNIQUE (source_id, external_id)
);
ALTER TABLE items ADD CONSTRAINT items_source_id_user_fkey
  FOREIGN KEY (source_id, user_id) REFERENCES sources(id, user_id) ON DELETE RESTRICT;
CREATE INDEX items_source_created_idx ON items USING btree (source_id, created_at DESC);
CREATE INDEX items_user_created_idx ON items USING btree (user_id, created_at DESC, id DESC);
CREATE INDEX items_user_id_idx ON items USING btree (user_id);
```

``` sql
CREATE TABLE item_versions (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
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
    revision BIGINT NOT NULL,
    source_run_id BIGINT,
    search_text TEXT NOT NULL GENERATED ALWAYS AS ... STORED,
    PRIMARY KEY (id),
    CHECK (((canonical_url IS NULL) = (canonical_url_version IS NULL))),
    CHECK ((octet_length(content_hash) = 32)),
    CHECK ((content_hash_version >= 1)),
    UNIQUE (id, item_id, user_id),
    UNIQUE (id, user_id),
    UNIQUE (item_id, revision),
    CHECK ((jsonb_typeof(payload) = 'object'::text)),
    CHECK ((revision >= 1)),
    CHECK ((schema_version >= 1)),
    CHECK ((type <> ''::text))
);
ALTER TABLE item_versions ADD CONSTRAINT item_versions_item_id_user_fkey
  FOREIGN KEY (item_id, user_id) REFERENCES items(id, user_id) ON DELETE RESTRICT;
ALTER TABLE item_versions ADD CONSTRAINT item_versions_source_run_id_user_fkey
  FOREIGN KEY (source_run_id, user_id) REFERENCES source_runs(id, user_id) ON DELETE SET NULL (source_run_id);
CREATE INDEX item_versions_search_text_trgm_idx ON item_versions USING gin (search_text gin_trgm_ops);
CREATE INDEX item_versions_source_run_idx ON item_versions USING btree (source_run_id, user_id) WHERE (source_run_id IS NOT NULL);
CREATE INDEX item_versions_uid_canonical_idx ON item_versions USING btree (user_id, canonical_url) WHERE (canonical_url IS NOT NULL);
CREATE INDEX item_versions_user_id_idx ON item_versions USING btree (user_id);
```

### 3.4 Editions

A published edition is an immutable keepsake: its header, printed
membership, cuts, page plans, reader wire, publication request and qualification
evidence are written once and cascaded by explicit erase order.

``` sql
CREATE TABLE editions (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    paper_id UUID NOT NULL,
    user_id UUID NOT NULL,
    number INT NOT NULL,
    local_date DATE NOT NULL,
    composed_at TIMESTAMPTZ NOT NULL,
    trigger TEXT NOT NULL,
    scheduled_slot TIMESTAMPTZ,
    style_snapshot JSONB NOT NULL,
    source_snapshot JSONB NOT NULL,
    composition_plan JSONB NOT NULL,
    composition_version TEXT NOT NULL,
    plan_schema_version SMALLINT NOT NULL,
    renderer_version TEXT NOT NULL,
    artifact_manifest JSONB NOT NULL,
    replay_recipe JSONB,
    cut_window_count INT DEFAULT 0 NOT NULL,
    cut_seen_count INT DEFAULT 0 NOT NULL,
    page_count INT NOT NULL,
    notes JSONB,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK ((jsonb_typeof(artifact_manifest) = 'object'::text)),
    CHECK ((jsonb_typeof(composition_plan) = 'object'::text)),
    CHECK ((cut_seen_count >= 0)),
    CHECK ((cut_window_count >= 0)),
    UNIQUE (id, paper_id, user_id),
    UNIQUE (id, user_id),
    CHECK ((number >= 1)),
    CHECK ((page_count >= 1)),
    UNIQUE (paper_id, number),
    CHECK ((plan_schema_version >= 1)),
    CHECK (((replay_recipe IS NULL) OR (jsonb_typeof(replay_recipe) = 'object'::text))),
    CHECK ((jsonb_typeof(source_snapshot) = 'object'::text)),
    CHECK ((jsonb_typeof(style_snapshot) = 'object'::text)),
    CHECK ((trigger = ANY (ARRAY['schedule'::text, 'manual'::text, 'catchup'::text])))
);
ALTER TABLE editions ADD CONSTRAINT editions_paper_id_user_fkey
  FOREIGN KEY (paper_id, user_id) REFERENCES papers(id, user_id) ON DELETE RESTRICT;
CREATE INDEX editions_list_idx ON editions USING btree (paper_id, user_id, composed_at DESC, id DESC);
CREATE INDEX editions_paper_date_idx ON editions USING btree (paper_id, local_date DESC);
CREATE INDEX editions_user_id_idx ON editions USING btree (user_id);
```

``` sql
CREATE TABLE edition_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY NOT NULL,
    edition_id UUID NOT NULL,
    user_id UUID NOT NULL,
    rundown_group TEXT NOT NULL,
    position INT NOT NULL,
    item_version_id UUID NOT NULL,
    reasons JSONB NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (edition_id, item_version_id),
    UNIQUE (edition_id, rundown_group, "position"),
    CHECK (("position" >= 0)),
    CHECK (((jsonb_typeof(reasons) = 'array'::text) AND (jsonb_array_length(reasons) > 0) AND (NOT jsonb_path_exists(reasons, '$[*]?((((!(exists (@."kind")) || !(exists (@."code"))) || !(exists (@."params"))) || @."kind".type() != "string") || @."code".type() != "string")'::jsonpath))))
);
ALTER TABLE edition_items ADD CONSTRAINT edition_items_edition_id_user_fkey
  FOREIGN KEY (edition_id, user_id) REFERENCES editions(id, user_id) ON DELETE RESTRICT;
ALTER TABLE edition_items ADD CONSTRAINT edition_items_item_version_id_user_fkey
  FOREIGN KEY (item_version_id, user_id) REFERENCES item_versions(id, user_id) ON DELETE RESTRICT;
CREATE INDEX edition_items_user_id_idx ON edition_items USING btree (user_id);
CREATE INDEX edition_items_version_user_idx ON edition_items USING btree (item_version_id, user_id);
```

``` sql
CREATE TABLE edition_cuts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY NOT NULL,
    edition_id UUID NOT NULL,
    user_id UUID NOT NULL,
    rundown_group TEXT NOT NULL,
    item_version_id UUID,
    source_id UUID,
    title_snapshot TEXT,
    url_snapshot TEXT,
    reasons JSONB NOT NULL,
    PRIMARY KEY (id),
    CHECK (((jsonb_typeof(reasons) = 'array'::text) AND (jsonb_array_length(reasons) > 0) AND (NOT jsonb_path_exists(reasons, '$[*]?((((!(exists (@."kind")) || !(exists (@."code"))) || !(exists (@."params"))) || @."kind".type() != "string") || @."code".type() != "string")'::jsonpath))))
);
ALTER TABLE edition_cuts ADD CONSTRAINT edition_cuts_edition_id_user_fkey
  FOREIGN KEY (edition_id, user_id) REFERENCES editions(id, user_id) ON DELETE RESTRICT;
ALTER TABLE edition_cuts ADD CONSTRAINT edition_cuts_item_version_id_user_fkey
  FOREIGN KEY (item_version_id, user_id) REFERENCES item_versions(id, user_id) ON DELETE SET NULL (item_version_id);
ALTER TABLE edition_cuts ADD CONSTRAINT edition_cuts_source_id_user_fkey
  FOREIGN KEY (source_id, user_id) REFERENCES sources(id, user_id) ON DELETE SET NULL (source_id);
CREATE INDEX edition_cuts_edition_user_idx ON edition_cuts USING btree (edition_id, user_id);
CREATE INDEX edition_cuts_item_version_user_idx ON edition_cuts USING btree (item_version_id, user_id) WHERE (item_version_id IS NOT NULL);
CREATE INDEX edition_cuts_source_user_idx ON edition_cuts USING btree (source_id, user_id) WHERE (source_id IS NOT NULL);
CREATE INDEX edition_cuts_user_id_idx ON edition_cuts USING btree (user_id);
```

``` sql
CREATE TABLE edition_page_plans (
    edition_id UUID NOT NULL,
    user_id UUID NOT NULL,
    frame_id TEXT NOT NULL,
    page_plan JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (edition_id, frame_id),
    CHECK ((jsonb_typeof(page_plan) = 'object'::text))
);
ALTER TABLE edition_page_plans ADD CONSTRAINT edition_page_plans_edition_id_user_fkey
  FOREIGN KEY (edition_id, user_id) REFERENCES editions(id, user_id) ON DELETE CASCADE;
CREATE INDEX idx_edition_page_plans_user ON edition_page_plans USING btree (user_id, edition_id);
```

``` sql
CREATE TABLE edition_pictures (
    edition_id UUID NOT NULL,
    user_id UUID NOT NULL,
    digest TEXT NOT NULL,
    source_digest TEXT NOT NULL,
    input_digest TEXT NOT NULL,
    transform TEXT NOT NULL,
    source_transform TEXT,
    source_url TEXT NOT NULL,
    credit TEXT,
    media_type TEXT NOT NULL,
    width_px INT NOT NULL,
    height_px INT NOT NULL,
    bytes BYTEA NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (edition_id, digest),
    CHECK ((octet_length(bytes) > 0)),
    CHECK ((digest ~ '^[0-9a-f]{64}$'::text)),
    CHECK ((input_digest ~ '^[0-9a-f]{64}$'::text)),
    CHECK ((media_type = 'image/webp'::text)),
    CHECK (((width_px > 0) AND (height_px > 0))),
    CHECK ((source_digest ~ '^[0-9a-f]{64}$'::text)),
    CHECK ((source_url <> ''::text)),
    CHECK ((transform <> ''::text))
);
ALTER TABLE edition_pictures ADD CONSTRAINT edition_pictures_edition_id_user_fkey
  FOREIGN KEY (edition_id, user_id) REFERENCES editions(id, user_id) ON DELETE CASCADE;
CREATE INDEX idx_edition_pictures_user ON edition_pictures USING btree (user_id, edition_id);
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
ALTER TABLE edition_plan_wire ADD CONSTRAINT edition_plan_wire_edition_id_user_fkey
  FOREIGN KEY (edition_id, user_id) REFERENCES editions(id, user_id) ON DELETE CASCADE;
CREATE INDEX idx_edition_plan_wire_user ON edition_plan_wire USING btree (user_id, edition_id);
```

``` sql
CREATE TABLE publication_requests (
    user_id UUID NOT NULL,
    paper_id UUID NOT NULL,
    request_key TEXT NOT NULL,
    edition_id UUID NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (user_id, paper_id, request_key),
    UNIQUE (edition_id),
    CHECK ((request_key <> ''::text))
);
ALTER TABLE publication_requests ADD CONSTRAINT publication_requests_edition_id_paper_id_user_fkey
  FOREIGN KEY (edition_id, paper_id, user_id) REFERENCES editions(id, paper_id, user_id) ON DELETE CASCADE;
ALTER TABLE publication_requests ADD CONSTRAINT publication_requests_paper_id_user_fkey
  FOREIGN KEY (paper_id, user_id) REFERENCES papers(id, user_id) ON DELETE CASCADE;
CREATE INDEX publication_requests_paper_user_idx ON publication_requests USING btree (paper_id, user_id);
```

``` sql
CREATE TABLE qualifications (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    paper_id UUID NOT NULL,
    source_id UUID NOT NULL,
    item_id UUID NOT NULL,
    item_version_id UUID NOT NULL,
    evidence_key TEXT NOT NULL,
    edition_id UUID,
    decided_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK ((evidence_key <> ''::text)),
    UNIQUE (user_id, paper_id, item_version_id, evidence_key),
    UNIQUE (id, user_id)
);
ALTER TABLE qualifications ADD CONSTRAINT qualifications_edition_id_user_fkey
  FOREIGN KEY (edition_id, user_id) REFERENCES editions(id, user_id) ON DELETE SET NULL (edition_id);
ALTER TABLE qualifications ADD CONSTRAINT qualifications_item_id_source_id_user_fkey
  FOREIGN KEY (item_id, source_id, user_id) REFERENCES items(id, source_id, user_id) ON DELETE RESTRICT;
ALTER TABLE qualifications ADD CONSTRAINT qualifications_item_version_id_item_id_user_fkey
  FOREIGN KEY (item_version_id, item_id, user_id) REFERENCES item_versions(id, item_id, user_id) ON DELETE RESTRICT;
ALTER TABLE qualifications ADD CONSTRAINT qualifications_paper_id_user_fkey
  FOREIGN KEY (paper_id, user_id) REFERENCES papers(id, user_id) ON DELETE CASCADE;
ALTER TABLE qualifications ADD CONSTRAINT qualifications_source_id_user_fkey
  FOREIGN KEY (source_id, user_id) REFERENCES sources(id, user_id) ON DELETE CASCADE;
CREATE INDEX qualifications_edition_user_idx ON qualifications USING btree (edition_id, user_id);
CREATE INDEX qualifications_paper_user_idx ON qualifications USING btree (paper_id, user_id);
CREATE INDEX qualifications_user_id_idx ON qualifications USING btree (user_id);
```

``` sql
CREATE TABLE qualification_matches (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    qualification_id UUID NOT NULL,
    rule_key TEXT NOT NULL,
    reason JSONB NOT NULL,
    PRIMARY KEY (id),
    CHECK (((jsonb_typeof(reason) = 'object'::text) AND (reason ? 'kind'::text) AND (reason ? 'code'::text) AND (reason ? 'params'::text) AND (jsonb_typeof((reason -> 'kind'::text)) = 'string'::text) AND (jsonb_typeof((reason -> 'code'::text)) = 'string'::text))),
    CHECK ((rule_key <> ''::text)),
    UNIQUE (qualification_id, rule_key)
);
ALTER TABLE qualification_matches ADD CONSTRAINT qualification_matches_qualification_id_user_fkey
  FOREIGN KEY (qualification_id, user_id) REFERENCES qualifications(id, user_id) ON DELETE CASCADE;
CREATE INDEX qualification_matches_user_id_idx ON qualification_matches USING btree (user_id);
```

### 3.5 Platform and plugins

Instance-level rows: the job queue and its idempotent replay baseline,
worker heartbeat, instance settings and encrypted secrets, and the installed
plugin inventory.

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
    error JSONB,
    dedupe_key TEXT,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    user_id UUID,
    result JSONB,
    PRIMARY KEY (id),
    CHECK ((attempts >= 0)),
    CHECK (((error IS NULL) OR ((jsonb_typeof(error) = 'object'::text) AND (error ? 'code'::text) AND (error ? 'category'::text) AND (error ? 'retryable'::text)))),
    UNIQUE (id, user_id),
    CHECK ((kind <> ''::text)),
    CHECK ((max_attempts >= 1)),
    CHECK ((jsonb_typeof(payload) = 'object'::text)),
    CHECK ((state = ANY (ARRAY['pending'::text, 'running'::text, 'succeeded'::text, 'failed'::text, 'dead'::text, 'cancelled'::text])))
);
CREATE UNIQUE INDEX jobs_dedupe_active_uq ON jobs USING btree (dedupe_key) WHERE ((state = ANY (ARRAY['pending'::text, 'running'::text])) AND (dedupe_key IS NOT NULL));
CREATE INDEX jobs_pending_run_at_idx ON jobs USING btree (run_at, id) WHERE (state = 'pending'::text);
CREATE INDEX jobs_stale_running_idx ON jobs USING btree (locked_at) WHERE (state = 'running'::text);
CREATE INDEX jobs_user_id_idx ON jobs USING btree (user_id) WHERE (user_id IS NOT NULL);
```

``` sql
CREATE TABLE job_requests (
    user_id UUID NOT NULL,
    verb TEXT NOT NULL,
    resource_id UUID NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    response_status SMALLINT NOT NULL,
    response JSONB NOT NULL,
    job_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (user_id, verb, resource_id, idempotency_key),
    CHECK ((expires_at > created_at)),
    CHECK (((char_length(idempotency_key) >= 1) AND (char_length(idempotency_key) <= 128))),
    CHECK ((request_digest ~ '^[0-9a-f]{64}$'::text)),
    CHECK ((jsonb_typeof(response) = 'object'::text)),
    CHECK (((response_status >= 200) AND (response_status <= 299))),
    CHECK ((verb <> ''::text))
);
ALTER TABLE job_requests ADD CONSTRAINT job_requests_user_id_job_id_fkey
  FOREIGN KEY (user_id, job_id) REFERENCES jobs(user_id, id) ON DELETE CASCADE;
CREATE INDEX job_requests_user_job_idx ON job_requests USING btree (user_id, job_id);
```

``` sql
CREATE TABLE worker_heartbeat (
    worker_id TEXT NOT NULL,
    last_beat_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    info JSONB DEFAULT '{}' NOT NULL,
    PRIMARY KEY (worker_id),
    CHECK ((jsonb_typeof(info) = 'object'::text))
);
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
CREATE TABLE instance_secrets (
    name TEXT NOT NULL,
    payload BYTEA NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    updated_by UUID,
    PRIMARY KEY (name),
    CHECK ((octet_length(payload) > 0))
);
ALTER TABLE instance_secrets ADD CONSTRAINT instance_secrets_updated_by_fkey
  FOREIGN KEY (updated_by) REFERENCES users(id) ON DELETE SET NULL;
```

### 3.6 Reading

Read state and Notebook material. Composite foreign keys carry
`user_id`, so a link across two readers is a foreign-key violation rather than
a bug a test has to catch.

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
ALTER TABLE item_reads ADD CONSTRAINT item_reads_edition_id_user_fkey
  FOREIGN KEY (edition_id, user_id) REFERENCES editions(id, user_id) ON DELETE CASCADE;
ALTER TABLE item_reads ADD CONSTRAINT item_reads_item_id_user_fkey
  FOREIGN KEY (item_id, user_id) REFERENCES items(id, user_id) ON DELETE CASCADE;
CREATE INDEX item_reads_edition_idx ON item_reads USING btree (user_id, edition_id);
CREATE INDEX item_reads_edition_rev_idx ON item_reads USING btree (edition_id, user_id);
CREATE INDEX item_reads_item_idx ON item_reads USING btree (user_id, item_id);
CREATE INDEX item_reads_item_rev_idx ON item_reads USING btree (item_id, user_id);
```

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
    UNIQUE (user_id, item_version_id, block_index, start_offset, end_offset),
    CHECK ((end_offset > start_offset)),
    CHECK ((start_offset >= 0))
);
ALTER TABLE item_highlights ADD CONSTRAINT item_highlights_item_version_id_user_fkey
  FOREIGN KEY (item_version_id, user_id) REFERENCES item_versions(id, user_id) ON DELETE RESTRICT;
ALTER TABLE item_highlights ADD CONSTRAINT item_highlights_origin_edition_id_user_fkey
  FOREIGN KEY (origin_edition_id, user_id) REFERENCES editions(id, user_id) ON DELETE SET NULL (origin_edition_id);
ALTER TABLE item_highlights ADD CONSTRAINT item_highlights_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
CREATE INDEX item_highlights_origin_idx ON item_highlights USING btree (origin_edition_id, user_id) WHERE (origin_edition_id IS NOT NULL);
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
CREATE INDEX note_marks_highlight_user_idx ON note_marks USING btree (highlight_id, user_id);
```

``` sql
CREATE TABLE note_sources (
    note_id UUID NOT NULL,
    user_id UUID NOT NULL,
    item_id UUID NOT NULL,
    item_version_id UUID NOT NULL,
    position INT DEFAULT 0 NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (note_id, item_id),
    CHECK (("position" >= 0))
);
ALTER TABLE note_sources ADD CONSTRAINT note_sources_item_id_user_fkey
  FOREIGN KEY (item_id, user_id) REFERENCES items(id, user_id) ON DELETE CASCADE;
ALTER TABLE note_sources ADD CONSTRAINT note_sources_item_version_id_user_fkey
  FOREIGN KEY (item_version_id, user_id) REFERENCES item_versions(id, user_id) ON DELETE RESTRICT;
ALTER TABLE note_sources ADD CONSTRAINT note_sources_note_id_user_fkey
  FOREIGN KEY (note_id, user_id) REFERENCES notes(id, user_id) ON DELETE CASCADE;
CREATE INDEX note_sources_item_user_idx ON note_sources USING btree (item_id, user_id);
CREATE INDEX note_sources_item_version_user_idx ON note_sources USING btree (item_version_id, user_id);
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
CREATE INDEX note_aside_marks_highlight_user_idx ON note_aside_marks USING btree (highlight_id, user_id);
```

<!-- GENERATED-DDL: end -->

## 4. Changing the schema

Change the hand-reviewed single baseline migration (`backend/migrations/versions/0001_baseline.py`) and the Core metadata catalog in `backend/app/models/` together when a slice requires it; then regenerate section 3 against a database migrated to head:

```bash
uv run python scripts/gen_schema_doc.py --check
```

Require `up to date`; the check is fail-closed (exit 2 NOT MEASURED when no database is reachable or it is not at this tree's Alembic head, exit 1 when stale), and `--fresh-db` checks against a disposable database migrated from this tree. [Migrations](migrations.md) and [data model](data-model.md) own the steps and invariants.

## 5. Extension rules

- Prefer the smallest new side table or column; do not add speculative tables. Composition owns no tables and no network.
- Every user-scoped table carries `user_id` and composite ownership foreign keys; ownership allowlists are owned by [data model](data-model.md) §8.
- Never `UPDATE` a row in `editions`, `item_versions`, `edition_items`, `edition_page_plans`, `edition_plan_wire`, `publication_requests`, `qualifications` or `qualification_matches`; `edition_cuts`, `item_versions` and `qualifications` permit only the documented null-pointer transition.
- **Every persisted JSON or derived value carries its version.** `schedule` has a generated `schedule_schema`; `canonical_url` and `content_hash` carry a `*_version`; editions carry `plan_schema_version` and `renderer_version`.
- **Retention is policy plus constraints.** Every table that pins `item_versions` is in `app.core.retention.RETENTION_REGISTRY`, enforced by tests; see [extension seams](extension-seams.md).
- Account erase follows `app.services.account_erase.ERASE_ORDER`; never delete a root account row ahead of its owned rows.
