from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pgsql


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("username", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("timezone", sa.Text(), server_default=sa.text("'UTC'"), nullable=False),
        sa.Column("role", sa.Text(), server_default=sa.text("'user'"), nullable=False),
        sa.Column("fetch_policy", sa.Text(), server_default=sa.text("'safe'"), nullable=False),
        sa.Column("fetch_policy_warning_version", sa.Text()),
        sa.Column("fetch_policy_acknowledged_at", sa.DateTime(timezone=True)),
        sa.Column("onboarded_at", sa.DateTime(timezone=True)),
        sa.Column("disabled_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('user', 'admin')", name="users_role_check"),
        sa.UniqueConstraint("username", name="users_username_key"),
        sa.PrimaryKeyConstraint("id", name="users_pkey"),
        sa.CheckConstraint("timezone <> ''", name="users_timezone_check"),
        sa.CheckConstraint("fetch_policy IN ('safe', 'stealth')", name="users_fetch_policy_known"),
        sa.CheckConstraint(
            "fetch_policy <> 'stealth' OR"
            " (fetch_policy_warning_version = 'stealth-fetch-v1'"
            " AND fetch_policy_acknowledged_at IS NOT NULL)",
            name="users_fetch_policy_ack_required",
        ),
        sa.CheckConstraint(
            "username ~ '^[a-z0-9_]{3,}$' AND username <> 'admin'", name="users_username_format"
        ),
    )

    op.create_table(
        "sessions",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("token_hash", name="sessions_token_hash_key"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="sessions_user_id_fkey", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="sessions_pkey"),
    )

    op.create_table(
        "auth_throttle",
        sa.Column("scope", sa.Text(), nullable=False, primary_key=True),
        sa.Column("key", sa.Text(), nullable=False, primary_key=True),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False, primary_key=True),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.PrimaryKeyConstraint("scope", "key", "window_start", name="auth_throttle_pkey"),
        sa.CheckConstraint("attempts >= 0", name="auth_throttle_attempts_nonneg"),
    )

    op.create_table(
        "appearance_prefs",
        sa.Column("user_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("time_preference", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "time_preference IN ('auto', 'day', 'night')", name="appearance_prefs_time_known"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="appearance_prefs_user_id_fkey", ondelete="CASCADE"
        ),
    )

    op.create_table(
        "weather_prefs",
        sa.Column("user_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("location_version", sa.Integer()),
        sa.Column("label", sa.Text()),
        sa.Column("latitude", sa.Numeric(5, 2)),
        sa.Column("longitude", sa.Numeric(5, 2)),
        sa.Column("unit", sa.Text(), nullable=False),
        sa.Column("mode", sa.Text(), server_default=sa.text("'manual'"), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="weather_prefs_user_id_fkey", ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "(location_version IS NULL AND label IS NULL AND latitude IS NULL AND longitude IS "
            "NULL) OR (location_version IS NOT NULL AND location_version = 1 AND label IS NOT "
            "NULL AND length(label) BETWEEN 1 AND 200 AND latitude IS NOT NULL AND latitude "
            "BETWEEN -90 AND 90 AND longitude IS NOT NULL AND longitude BETWEEN -180 AND 180)",
            name="weather_prefs_location_valid",
        ),
        sa.CheckConstraint("unit IN ('F', 'C')", name="weather_prefs_unit_known"),
        sa.CheckConstraint(
            "location_version IS NOT NULL OR mode = 'manual'", name="weather_prefs_mode_location"
        ),
        sa.CheckConstraint("mode IN ('manual', 'device')", name="weather_prefs_mode_known"),
    )

    op.create_table(
        "music_follows",
        sa.Column("user_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("schema_version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("artists", pgsql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="music_follows_user_id_fkey", ondelete="CASCADE"
        ),
        sa.CheckConstraint("schema_version = 1", name="music_follows_schema_one"),
        sa.CheckConstraint("jsonb_typeof(artists) = 'array'", name="music_follows_artists_array"),
    )

    op.create_table(
        "reader_prefs",
        sa.Column("user_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("pace", sa.Text(), server_default=sa.text("'paper'"), nullable=False),
        sa.Column("pages", sa.SmallInteger(), server_default=sa.text("2"), nullable=False),
        sa.Column("text_size_px", sa.Numeric(4, 1), server_default=sa.text("17.0"), nullable=False),
        sa.Column("turn", sa.Text(), server_default=sa.text("'slide'"), nullable=False),
        sa.Column("motion", sa.Text(), server_default=sa.text("'auto'"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("pages IN (1, 2)", name="reader_prefs_pages_one_or_two"),
        sa.CheckConstraint("motion IN ('auto', 'reduce')", name="reader_prefs_motion_known"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="reader_prefs_user_id_fkey", ondelete="CASCADE"
        ),
        sa.CheckConstraint("turn IN ('none', 'slide')", name="reader_prefs_turn_known"),
        sa.CheckConstraint("pace IN ('paper', 'magazine')", name="reader_prefs_pace_known"),
        sa.CheckConstraint(
            "text_size_px >= 14 AND text_size_px <= 26", name="reader_prefs_text_size_range"
        ),
    )

    op.create_table(
        "notebook_prefs",
        sa.Column("user_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("theme", sa.Text(), server_default=sa.text("'light'"), nullable=False),
        sa.Column("accent", sa.Text(), server_default=sa.text("'default'"), nullable=False),
        sa.Column("font", sa.Text(), server_default=sa.text("'serif'"), nullable=False),
        sa.Column("size", sa.Integer(), server_default=sa.text("19"), nullable=False),
        sa.Column("width", sa.Text(), server_default=sa.text("'focused'"), nullable=False),
        sa.Column("density", sa.Text(), server_default=sa.text("'comfortable'"), nullable=False),
        sa.Column("source_mode", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.CheckConstraint("size BETWEEN 15 AND 25", name="notebook_prefs_size_range"),
        sa.CheckConstraint(
            "accent IN ('default', 'blue', 'sage', 'plum')", name="notebook_prefs_accent_known"
        ),
        sa.CheckConstraint("width IN ('focused', 'full')", name="notebook_prefs_width_known"),
        sa.CheckConstraint("font IN ('serif', 'sans', 'mono')", name="notebook_prefs_font_known"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="notebook_prefs_user_id_fkey", ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "theme IN ('light', 'sepia', 'night')", name="notebook_prefs_theme_known"
        ),
        sa.CheckConstraint(
            "density IN ('comfortable', 'compact')", name="notebook_prefs_density_known"
        ),
    )

    op.create_table(
        "papers",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("schedule", pgsql.JSONB(), nullable=False),
        sa.Column("next_compose_at", sa.DateTime(timezone=True)),
        sa.Column(
            "schedule_schema",
            sa.Integer(),
            sa.Computed("((schedule ->> 'schema')::integer)", persisted=True),
            nullable=False,
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="papers_pkey"),
        sa.UniqueConstraint("id", "user_id", name="papers_id_user_id_key"),
        sa.CheckConstraint("jsonb_typeof(schedule) = 'object'", name="papers_schedule_check"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="papers_user_id_fkey", ondelete="RESTRICT"
        ),
    )

    op.create_table(
        "sources",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("plugin_id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("config", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("secrets_encrypted", sa.LargeBinary()),
        sa.Column(
            "tags", sa.ARRAY(sa.Text()), server_default=sa.text("'{}'::text[]"), nullable=False
        ),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True)),
        sa.Column("config_hash", sa.Text(), nullable=False),
        sa.Column("stated_name", sa.Text()),
        sa.Column("display_alias", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "stated_name IS NULL OR btrim(stated_name) <> ''", name="sources_stated_name_nonempty"
        ),
        sa.PrimaryKeyConstraint("id", name="sources_pkey"),
        sa.CheckConstraint(
            "display_alias IS NULL OR (btrim(display_alias) <> '' AND length(display_alias) <= 60)",
            name="sources_display_alias_len",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="sources_user_id_fkey", ondelete="RESTRICT"
        ),
        sa.CheckConstraint("name <> ''", name="sources_name_check"),
        sa.UniqueConstraint("id", "user_id", name="sources_id_user_id_key"),
        sa.CheckConstraint("jsonb_typeof(config) = 'object'", name="sources_config_check"),
    )

    op.create_table(
        "source_state",
        sa.Column("source_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("health", sa.Text(), server_default=sa.text("'unknown'"), nullable=False),
        sa.Column(
            "consecutive_failures", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column("next_fetch_at", sa.DateTime(timezone=True)),
        sa.Column("state", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "health IN ('unknown', 'ok', 'degraded', 'failed')", name="source_state_health_check"
        ),
        sa.ForeignKeyConstraint(
            ["source_id", "user_id"],
            ["sources.id", "sources.user_id"],
            name="source_state_source_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("consecutive_failures >= 0", name="source_state_failures_check"),
        sa.CheckConstraint("jsonb_typeof(state) = 'object'", name="source_state_state_check"),
    )

    op.create_table(
        "source_runs",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False, primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("error_code", sa.Text()),
        sa.Column("error_detail", sa.Text()),
        sa.Column("items_seen", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("items_new", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("items_invalid", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("duration_ms", sa.Integer()),
        sa.Column("fetch_policy", sa.Text(), server_default=sa.text("'safe'"), nullable=False),
        sa.Column("policy_reason", pgsql.JSONB()),
        sa.CheckConstraint(
            "fetch_policy IN ('safe', 'stealth')", name="source_runs_fetch_policy_known"
        ),
        sa.CheckConstraint(
            "policy_reason IS NULL OR jsonb_typeof(policy_reason) = 'object'",
            name="source_runs_policy_reason_object",
        ),
        sa.CheckConstraint(
            "(status = 'running') = (finished_at IS NULL)", name="source_runs_finished_check"
        ),
        sa.CheckConstraint(
            "items_seen >= 0 AND items_new >= 0 AND items_invalid >= 0",
            name="source_runs_counters_check",
        ),
        sa.CheckConstraint(
            "status IN ('running', 'ok', 'partial', 'failed')", name="source_runs_status_check"
        ),
        sa.ForeignKeyConstraint(
            ["source_id", "user_id"],
            ["sources.id", "sources.user_id"],
            name="source_runs_source_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("id", "user_id", name="source_runs_id_user_uq"),
        sa.CheckConstraint(
            "duration_ms IS NULL OR duration_ms >= 0", name="source_runs_duration_check"
        ),
    )

    op.create_table(
        "connections",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("external_account_id", sa.Text(), nullable=False),
        sa.Column("display_name", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column(
            "scopes", sa.ARRAY(sa.Text()), server_default=sa.text("'{}'::text[]"), nullable=False
        ),
        sa.Column("refresh_token_encrypted", sa.LargeBinary()),
        sa.Column("access_token_encrypted", sa.LargeBinary()),
        sa.Column("access_expires_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.Text(), server_default=sa.text("'connected'"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="connections_pkey"),
        sa.UniqueConstraint("id", "user_id", name="connections_id_user_id_key"),
        sa.CheckConstraint("provider = 'spotify'", name="connections_provider_known"),
        sa.UniqueConstraint(
            "user_id", "provider", "external_account_id", name="connections_account_key"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="connections_user_id_fkey", ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "status IN ('connected', 'needs_reconnect')", name="connections_status_known"
        ),
    )

    op.create_table(
        "connection_states",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("state_hash", sa.Text(), nullable=False),
        sa.Column("code_verifier_encrypted", sa.LargeBinary(), nullable=False),
        sa.Column("return_to", sa.Text(), server_default=sa.text("'/sources'"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("left(return_to, 1) = '/'", name="connection_states_return_to_local"),
        sa.PrimaryKeyConstraint("id", name="connection_states_pkey"),
        sa.UniqueConstraint("state_hash", name="connection_states_state_hash_key"),
        sa.CheckConstraint("provider = 'spotify'", name="connection_states_provider_known"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="connection_states_user_id_fkey", ondelete="CASCADE"
        ),
    )

    op.create_table(
        "recipes",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("recipe", pgsql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("jsonb_typeof(recipe) = 'object'", name="recipes_recipe_object"),
        sa.PrimaryKeyConstraint("id", name="recipes_pkey"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="recipes_user_id_fkey", ondelete="CASCADE"
        ),
        sa.CheckConstraint("name <> ''", name="recipes_name_present"),
        sa.UniqueConstraint("user_id", "name", name="recipes_user_id_name_key"),
    )

    op.create_table(
        "items",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("external_id", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("external_id <> ''", name="items_external_id_check"),
        sa.ForeignKeyConstraint(
            ["source_id", "user_id"],
            ["sources.id", "sources.user_id"],
            name="items_source_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("id", "user_id", name="items_id_user_id_key"),
        sa.UniqueConstraint("id", "source_id", "user_id", name="items_id_source_user_uq"),
        sa.PrimaryKeyConstraint("id", name="items_pkey"),
        sa.UniqueConstraint("source_id", "external_id", name="items_source_id_external_id_key"),
    )

    op.create_table(
        "item_versions",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text()),
        sa.Column("url", sa.Text()),
        sa.Column("canonical_url", sa.Text()),
        sa.Column("canonical_url_version", sa.SmallInteger()),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("payload", pgsql.JSONB(), nullable=False),
        sa.Column("content_hash", sa.LargeBinary(), nullable=False),
        sa.Column("content_hash_version", sa.SmallInteger(), nullable=False),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("revision", sa.BigInteger(), nullable=False),
        sa.Column("source_run_id", sa.BigInteger()),
        sa.CheckConstraint("jsonb_typeof(payload) = 'object'", name="item_versions_payload_check"),
        sa.CheckConstraint("schema_version >= 1", name="item_versions_schema_version_check"),
        sa.ForeignKeyConstraint(
            ["item_id", "user_id"],
            ["items.id", "items.user_id"],
            name="item_versions_item_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("content_hash_version >= 1", name="item_versions_hash_version_check"),
        sa.CheckConstraint(
            "octet_length(content_hash) = 32",
            name="item_versions_content_hash_length_check",
        ),
        sa.UniqueConstraint("id", "user_id", name="item_versions_id_user_id_key"),
        sa.UniqueConstraint("id", "item_id", "user_id", name="item_versions_id_item_user_uq"),
        sa.CheckConstraint(
            "(canonical_url IS NULL) = (canonical_url_version IS NULL)",
            name="item_versions_canonical_version_pairing",
        ),
        sa.CheckConstraint("revision >= 1", name="item_versions_revision_check"),
        sa.ForeignKeyConstraint(
            ["source_run_id", "user_id"],
            ["source_runs.id", "source_runs.user_id"],
            name="item_versions_source_run_id_user_fkey",
            ondelete="SET NULL (source_run_id)",
        ),
        sa.CheckConstraint("type <> ''", name="item_versions_type_check"),
        sa.UniqueConstraint("item_id", "revision", name="item_versions_item_revision_uq"),
        sa.PrimaryKeyConstraint("id", name="item_versions_pkey"),
    )

    op.create_table(
        "editions",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("paper_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("composed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("trigger", sa.Text(), nullable=False),
        sa.Column("scheduled_slot", sa.DateTime(timezone=True)),
        sa.Column("style_snapshot", pgsql.JSONB(), nullable=False),
        sa.Column("source_snapshot", pgsql.JSONB(), nullable=False),
        sa.Column("composition_plan", pgsql.JSONB(), nullable=False),
        sa.Column("composition_version", sa.Text(), nullable=False),
        sa.Column("plan_schema_version", sa.SmallInteger(), nullable=False),
        sa.Column("renderer_version", sa.Text(), nullable=False),
        sa.Column("artifact_manifest", pgsql.JSONB(), nullable=False),
        sa.Column("replay_recipe", pgsql.JSONB()),
        sa.Column("cut_window_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("cut_seen_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=False),
        sa.Column("notes", pgsql.JSONB()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(source_snapshot) = 'object'", name="editions_source_snapshot_check"
        ),
        sa.PrimaryKeyConstraint("id", name="editions_pkey"),
        sa.CheckConstraint(
            "jsonb_typeof(artifact_manifest) = 'object'", name="editions_artifact_manifest_check"
        ),
        sa.CheckConstraint(
            "replay_recipe IS NULL OR jsonb_typeof(replay_recipe) = 'object'",
            name="editions_replay_recipe_check",
        ),
        sa.CheckConstraint("cut_seen_count >= 0", name="editions_cut_seen_check"),
        sa.CheckConstraint(
            "trigger IN ('schedule', 'manual', 'catchup')", name="editions_trigger_check"
        ),
        sa.UniqueConstraint("paper_id", "number", name="editions_paper_id_number_key"),
        sa.CheckConstraint("page_count >= 1", name="editions_page_count_positive"),
        sa.UniqueConstraint("id", "user_id", name="editions_id_user_id_key"),
        sa.UniqueConstraint("id", "paper_id", "user_id", name="editions_id_paper_id_user_id_key"),
        sa.CheckConstraint(
            "jsonb_typeof(composition_plan) = 'object'", name="editions_composition_plan_check"
        ),
        sa.CheckConstraint("number >= 1", name="editions_number_check"),
        sa.CheckConstraint("cut_window_count >= 0", name="editions_cut_window_check"),
        sa.CheckConstraint(
            "jsonb_typeof(style_snapshot) = 'object'", name="editions_style_snapshot_check"
        ),
        sa.CheckConstraint("plan_schema_version >= 1", name="editions_plan_schema_version_check"),
        sa.ForeignKeyConstraint(
            ["paper_id", "user_id"],
            ["papers.id", "papers.user_id"],
            name="editions_paper_id_user_fkey",
            ondelete="RESTRICT",
        ),
    )

    op.create_table(
        "edition_items",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False, primary_key=True),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("rundown_group", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("item_version_id", sa.Uuid(), nullable=False),
        sa.Column("reasons", pgsql.JSONB(), nullable=False),
        sa.ForeignKeyConstraint(
            ["edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="edition_items_edition_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "edition_id", "item_version_id", name="edition_items_edition_id_item_version_id_key"
        ),
        sa.ForeignKeyConstraint(
            ["item_version_id", "user_id"],
            ["item_versions.id", "item_versions.user_id"],
            name="edition_items_item_version_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("position >= 0", name="edition_items_position_check"),
        sa.PrimaryKeyConstraint("id", name="edition_items_pkey"),
        sa.UniqueConstraint(
            "edition_id",
            "rundown_group",
            "position",
            name="edition_items_edition_id_rundown_group_position_key",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(reasons) = 'array' AND jsonb_array_length(reasons) > 0 AND NOT "
            "jsonb_path_exists(reasons, '$[*] ? ( !exists(@.kind) || !exists(@.code) || "
            '!exists(@.params) || @.kind.type() != "string" || @.code.type() != "string" '
            ")')",
            name="edition_items_reasons_check",
        ),
    )
