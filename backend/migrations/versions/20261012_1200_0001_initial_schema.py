"""baseline: the complete schema, squashed from a1b2c3d4e5f6..d10d0e1f2a3b.

Revision ID: 000000000001
Revises: None
Create Date: 2026-10-12

This is the **only** migration. It replaces the 13-file chain
(`a1b2c3d4e5f6` .. `d10d0e1f2a3b`) with one revision that builds the final
schema on an empty database.

**Why a squash is safe here.** Every database in existence was empty when this
landed (0 rows in all 20 domain tables). The chain had accumulated fixups of an
earlier hand-built schema: `c3d4e5f6a7b8` mirrored a `pg_dump` of that schema,
`d9c9d0e1f2a3` reconciled drift, `d10d0e1f2a3b` fixed a bug the dump had copied
in. ADR-0003 and ADR-0004 hold the reasoning, so the archaeology has no value
that the ADRs do not. See `docs/adr/0005`.

**What changed from `d10`.** The squash folds in the long-term schema review
(`docs/adr/0005`, F1-F9). Each is marked in the code below. The DDL is the final
shape, not a superset of history: no existence guards, because the only
supported input is an empty database. The project rule from ADR-0004 still
holds — the cloud database is built only through Alembic.

Tables are created in foreign-key dependency order, and dropped in reverse.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pgsql

# revision identifiers, used by Alembic.
revision = "000000000001"
down_revision = None
branch_labels = None
depends_on = None

# --- Helper expressions ------------------------------------------------------

# Generated columns: a value derived from the JSON it lives beside cannot
# drift from it. `layout_schema` is the pattern (d8); `schedule_schema` (F5)
# follows it so `schedule` is versioned like `layout`.
LAYOUT_SCHEMA_EXPR = "((layout ->> 'schema')::integer)"
SCHEDULE_SCHEMA_EXPR = "((schedule ->> 'schema')::integer)"

# F8: the stored `reasons` array must hold `{kind, code, params}` objects, not
# just be a non-empty array. `exists()` is required for each key: a bare
# `@.code.type() != "string"` does not catch a *missing* key, because jsonpath
# treats a missing member as unknown and the predicate does not match. Verified
# against all malformed shapes (missing key, non-string value, mixed array,
# empty object) on PostgreSQL 17.
REASONS_SHAPE_CHECK = (
    "jsonb_typeof(reasons) = 'array' AND jsonb_array_length(reasons) > 0 "
    "AND NOT jsonb_path_exists(reasons, "
    "'$[*] ? ( !exists(@.kind) || !exists(@.code) || !exists(@.params) "
    '|| @.kind.type() != "string" || @.code.type() != "string" )\')'
)

# F6: one trigger function keeps `updated_at` honest. Without it the column is
# only as correct as every future repository's memory. The DDL is inlined at
# the call site as a literal because the dynamic-SQL lint flags any
# `op.execute(<expression>)` it cannot prove is a constant; a literal is
# unambiguous.
#
# The mutable, owned rows that carry `updated_at`: users, profiles, sources,
# source_state, jobs, instance_settings. Immutable tables (`editions`,
# `item_versions`) and append-only tables (`audit_log`, `sessions`) are
# deliberately absent.


def upgrade() -> None:
    # ------------------------------------------------------------------ 3.1
    # Identity: users, sessions, invites, instance_settings, audit_log,
    # worker_heartbeat.
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("username", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("timezone", sa.Text(), server_default=sa.text("'UTC'"), nullable=False),
        sa.Column("interests", sa.ARRAY(sa.Text()), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("role", sa.Text(), server_default=sa.text("'user'"), nullable=False),
        sa.Column("onboarded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username", name="users_username_key"),
        sa.CheckConstraint(
            "username ~ '^[a-z0-9_]{3,24}$' AND username <> 'admin'",
            name="users_username_format",
        ),
        sa.CheckConstraint("role IN ('user', 'admin')", name="users_role_check"),
        # Small guard: an empty timezone is not a timezone.
        sa.CheckConstraint("timezone <> ''", name="users_timezone_check"),
        # Small guard: an unbounded interests array is a payload problem.
        sa.CheckConstraint(
            "interests IS NULL OR cardinality(interests) <= 50",
            name="users_interests_check",
        ),
    )
    op.create_index(
        "users_email_lower_key",
        "users",
        [sa.text("lower(email)")],
        unique=True,
        postgresql_where=sa.text("email IS NOT NULL"),
    )

    op.create_table(
        "sessions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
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
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="sessions_token_hash_key"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="sessions_user_id_fkey", ondelete="CASCADE"
        ),
    )
    op.create_index("sessions_user_id_idx", "sessions", ["user_id"])
    op.create_index("sessions_expires_at_idx", "sessions", ["expires_at"])

    # F1: `created_by` and `used_by` are `ON DELETE SET NULL`, not `RESTRICT`.
    # With RESTRICT, no account could be deleted once it had created or
    # redeemed an invite, which contradicts the "one scoped DELETE per table"
    # account-deletion invariant. The pairing CHECK keeps `used_at` as the
    # durable "was used" signal and forbids the unreachable state: `used_by`
    # may only be NULL because the user was deleted, which leaves `used_at`
    # set. So the rule is one-directional (`used_by` set requires `used_at`),
    # not an equivalence.
    op.create_table(
        "invites",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_by", sa.Uuid(), nullable=True),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="invites_token_hash_key"),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="invites_created_by_fkey", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["used_by"], ["users.id"], name="invites_used_by_fkey", ondelete="SET NULL"
        ),
        sa.CheckConstraint("used_by IS NULL OR used_at IS NOT NULL", name="invites_used_pairing"),
    )

    op.create_table(
        "instance_settings",
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("value", pgsql.JSONB(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("key"),
    )

    op.create_table(
        "audit_log",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True, nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("target_type", sa.Text(), nullable=True),
        sa.Column("target_id", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name="audit_log_actor_id_fkey", ondelete="SET NULL"
        ),
    )
    op.create_index(
        "audit_log_actor_id_idx",
        "audit_log",
        ["actor_id"],
        postgresql_where=sa.text("actor_id IS NOT NULL"),
    )
    op.create_index("audit_log_created_at_idx", "audit_log", [sa.text("created_at DESC")])

    op.create_table(
        "worker_heartbeat",
        sa.Column("worker_id", sa.Text(), nullable=False),
        sa.Column(
            "last_beat_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("info", pgsql.JSONB(), server_default=sa.text("'{}'"), nullable=False),
        sa.PrimaryKeyConstraint("worker_id"),
    )

    # ------------------------------------------------------------------ 3.2
    # Papers: profiles, profile_sources, profile_item_seen (created later, once
    # editions and items exist).
    op.create_table(
        "profiles",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("schedule", pgsql.JSONB(), nullable=False),
        sa.Column("next_compose_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("layout", pgsql.JSONB(), nullable=False),
        sa.Column(
            "layout_schema",
            sa.Integer(),
            sa.Computed(LAYOUT_SCHEMA_EXPR, persisted=True),
            nullable=False,
        ),
        # F5: `schedule` is a persisted, user-owned contract. It gets the same
        # generated version column `layout` has, so a schedule written without
        # a `schema` key fails loudly instead of carrying an implicit format.
        sa.Column(
            "schedule_schema",
            sa.Integer(),
            sa.Computed(SCHEDULE_SCHEMA_EXPR, persisted=True),
            nullable=False,
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "user_id", name="profiles_id_user_id_key"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="profiles_user_id_fkey", ondelete="RESTRICT"
        ),
        sa.CheckConstraint("jsonb_typeof(schedule) = 'object'", name="profiles_schedule_check"),
        sa.CheckConstraint("jsonb_typeof(layout) = 'object'", name="profiles_layout_check"),
    )
    op.create_index("profiles_user_id_idx", "profiles", ["user_id"])
    op.create_index(
        "profiles_due_idx",
        "profiles",
        ["next_compose_at"],
        postgresql_where=sa.text("archived_at IS NULL AND next_compose_at IS NOT NULL"),
    )

    op.create_table(
        "sources",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("plugin_id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("config", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("secrets_encrypted", sa.LargeBinary(), nullable=True),
        sa.Column(
            "tags", sa.ARRAY(sa.Text()), server_default=sa.text("'{}'::text[]"), nullable=False
        ),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("schedule_override", pgsql.JSONB(), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("config_hash", sa.Text(), nullable=False),
        sa.Column(
            "allow_external_processing",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("catalog_ref", sa.Text(), nullable=True),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "user_id", name="sources_id_user_id_key"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="sources_user_id_fkey", ondelete="RESTRICT"
        ),
        sa.CheckConstraint("jsonb_typeof(config) = 'object'", name="sources_config_check"),
        sa.CheckConstraint("name <> ''", name="sources_name_check"),
    )
    op.create_index("sources_user_id_idx", "sources", ["user_id"])
    # F4: uniqueness is total over `(user_id, plugin_id, config_hash)`, with no
    # `archived_at IS NULL` predicate. The old partial index allowed two
    # archived rows to share a hash, so restore-on-refollow had no deterministic
    # row to restore. Unfollow is archive; refollow un-archives.
    op.create_index(
        "sources_config_hash_uq",
        "sources",
        ["user_id", "plugin_id", "config_hash"],
        unique=True,
    )

    # Worker-owned fetch bookkeeping, 1:1 with `sources` and separate so a poll
    # does not rewrite the wide config row. It carries no `user_id`: the worker
    # reaches it only through its source, and account deletion cascades from
    # `sources`. That is the documented exception to the tenancy rule (F9).
    op.create_table(
        "source_state",
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("health", sa.Text(), server_default=sa.text("'unknown'"), nullable=False),
        sa.Column(
            "consecutive_failures", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column("next_fetch_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("state", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("source_id"),
        sa.ForeignKeyConstraint(
            ["source_id"], ["sources.id"], name="source_state_source_id_fkey", ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "health IN ('unknown', 'ok', 'degraded', 'failed')",
            name="source_state_health_check",
        ),
        sa.CheckConstraint("consecutive_failures >= 0", name="source_state_failures_check"),
        sa.CheckConstraint("jsonb_typeof(state) = 'object'", name="source_state_state_check"),
    )
    op.create_index(
        "source_state_due_idx",
        "source_state",
        ["next_fetch_at"],
        postgresql_where=sa.text("next_fetch_at IS NOT NULL"),
    )

    op.create_table(
        "profile_sources",
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("alias", sa.Text(), nullable=False),
        sa.Column("priority", sa.SmallInteger(), server_default=sa.text("3"), nullable=False),
        sa.Column("muted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("profile_id", "source_id"),
        sa.UniqueConstraint("profile_id", "alias", name="profile_sources_profile_id_alias_key"),
        sa.ForeignKeyConstraint(
            ["profile_id", "user_id"],
            ["profiles.id", "profiles.user_id"],
            name="profile_sources_profile_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id", "user_id"],
            ["sources.id", "sources.user_id"],
            name="profile_sources_source_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "alias ~ '^[a-z0-9][a-z0-9-]{0,31}$'", name="profile_sources_alias_format"
        ),
        sa.CheckConstraint(
            "priority >= 1 AND priority <= 5", name="profile_sources_priority_check"
        ),
    )
    op.create_index("profile_sources_source_id_idx", "profile_sources", ["source_id"])
    op.create_index("profile_sources_user_id_idx", "profile_sources", ["user_id"])

    # ------------------------------------------------------------------ 3.3
    # Sources and the pool: items, item_versions, source_runs.
    op.create_table(
        "items",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("external_id", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "user_id", name="items_id_user_id_key"),
        sa.UniqueConstraint("source_id", "external_id", name="items_source_id_external_id_key"),
        sa.ForeignKeyConstraint(
            ["source_id", "user_id"],
            ["sources.id", "sources.user_id"],
            name="items_source_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("external_id <> ''", name="items_external_id_check"),
    )
    op.create_index("items_user_id_idx", "items", ["user_id"])

    op.create_table(
        "item_versions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("url", sa.Text(), nullable=True),
        # F5: `canonical_url` is derived from `url` by a versioned transform in
        # code. Storing the transform's version makes a normalization fix a
        # backfill with a known scope, not a guess. The pairing CHECK keeps the
        # two in step (`status_event` items have no URL).
        sa.Column("canonical_url", sa.Text(), nullable=True),
        sa.Column("canonical_url_version", sa.SmallInteger(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payload", pgsql.JSONB(), nullable=False),
        sa.Column("content_hash", sa.LargeBinary(), nullable=False),
        # F5: the hashed field set is plugin-declared and may change.
        sa.Column("content_hash_version", sa.SmallInteger(), nullable=False),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "user_id", name="item_versions_id_user_id_key"),
        sa.ForeignKeyConstraint(
            ["item_id", "user_id"],
            ["items.id", "items.user_id"],
            name="item_versions_item_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("schema_version >= 1", name="item_versions_schema_version_check"),
        sa.CheckConstraint("content_hash_version >= 1", name="item_versions_hash_version_check"),
        sa.CheckConstraint("type <> ''", name="item_versions_type_check"),
        sa.CheckConstraint("jsonb_typeof(payload) = 'object'", name="item_versions_payload_check"),
        sa.CheckConstraint(
            "(canonical_url IS NULL) = (canonical_url_version IS NULL)",
            name="item_versions_canonical_version_pairing",
        ),
    )
    op.create_index(
        "item_versions_item_fetched_idx",
        "item_versions",
        ["item_id", sa.text("fetched_at DESC")],
    )
    op.create_index("item_versions_user_id_idx", "item_versions", ["user_id"])
    op.create_index(
        "item_versions_uid_canonical_idx",
        "item_versions",
        ["user_id", "canonical_url"],
        postgresql_where=sa.text("canonical_url IS NOT NULL"),
    )

    op.create_table(
        "source_runs",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True, nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("items_seen", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("items_new", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("items_invalid", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["source_id", "user_id"],
            ["sources.id", "sources.user_id"],
            name="source_runs_source_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "status IN ('running', 'ok', 'partial', 'failed')", name="source_runs_status_check"
        ),
        sa.CheckConstraint(
            "status = 'running' OR finished_at IS NOT NULL", name="source_runs_finished_check"
        ),
        sa.CheckConstraint(
            "items_seen >= 0 AND items_new >= 0 AND items_invalid >= 0",
            name="source_runs_counters_check",
        ),
        sa.CheckConstraint(
            "duration_ms IS NULL OR duration_ms >= 0", name="source_runs_duration_check"
        ),
    )
    op.create_index(
        "source_runs_source_started_idx",
        "source_runs",
        ["source_id", sa.text("started_at DESC")],
    )
    op.create_index("source_runs_user_id_idx", "source_runs", ["user_id"])

    # ------------------------------------------------------------------ 3.4
    # Editions: an immutable snapshot plus its decision rows.
    op.create_table(
        "editions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("composed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("trigger", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("frozen_layout", pgsql.JSONB(), nullable=False),
        sa.Column("frozen_sources", pgsql.JSONB(), nullable=False),
        sa.Column("composer_version", sa.Text(), nullable=False),
        sa.Column("cut_window_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("cut_seen_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "user_id", name="editions_id_user_id_key"),
        sa.UniqueConstraint("profile_id", "number", name="editions_profile_id_number_key"),
        sa.ForeignKeyConstraint(
            ["profile_id", "user_id"],
            ["profiles.id", "profiles.user_id"],
            name="editions_profile_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("status IN ('ready', 'partial')", name="editions_status_check"),
        sa.CheckConstraint(
            "trigger IN ('schedule', 'manual', 'catchup')", name="editions_trigger_check"
        ),
        sa.CheckConstraint("number >= 1", name="editions_number_check"),
        sa.CheckConstraint("cut_window_count >= 0", name="editions_cut_window_check"),
        sa.CheckConstraint("cut_seen_count >= 0", name="editions_cut_seen_check"),
        sa.CheckConstraint(
            "jsonb_typeof(frozen_layout) = 'object'", name="editions_frozen_layout_check"
        ),
        sa.CheckConstraint(
            "jsonb_typeof(frozen_sources) = 'object'", name="editions_frozen_sources_check"
        ),
    )
    op.create_index(
        "editions_profile_date_idx", "editions", ["profile_id", sa.text("local_date DESC")]
    )
    op.create_index("editions_user_id_idx", "editions", ["user_id"])

    op.create_table(
        "edition_items",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True, nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("section_key", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("item_version_id", sa.Uuid(), nullable=False),
        sa.Column("display", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("reasons", pgsql.JSONB(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "edition_id",
            "section_key",
            "position",
            name="edition_items_edition_id_section_key_position_key",
        ),
        # F7: the composer guarantees an item appears at most once per edition
        # ("the first section in layout order wins"). This makes it a database
        # rule instead of a code promise.
        sa.UniqueConstraint(
            "edition_id",
            "item_version_id",
            name="edition_items_edition_id_item_version_id_key",
        ),
        sa.ForeignKeyConstraint(
            ["edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="edition_items_edition_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["item_version_id", "user_id"],
            ["item_versions.id", "item_versions.user_id"],
            name="edition_items_item_version_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("position >= 0", name="edition_items_position_check"),
        sa.CheckConstraint("jsonb_typeof(display) = 'object'", name="edition_items_display_check"),
        sa.CheckConstraint(REASONS_SHAPE_CHECK, name="edition_items_reasons_check"),
    )
    op.create_index("edition_items_item_version_idx", "edition_items", ["item_version_id"])
    op.create_index("edition_items_user_id_idx", "edition_items", ["user_id"])

    op.create_table(
        "edition_cuts",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True, nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("section_key", sa.Text(), nullable=False),
        sa.Column("item_version_id", sa.Uuid(), nullable=True),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("title_snapshot", sa.Text(), nullable=True),
        sa.Column("url_snapshot", sa.Text(), nullable=True),
        sa.Column("reasons", pgsql.JSONB(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="edition_cuts_edition_id_user_fkey",
            ondelete="RESTRICT",
        ),
        # F2: composite FK with a column-list SET NULL (PostgreSQL 15+). The
        # parent delete nulls only the pointer and preserves `user_id`, so the
        # retention exception is now tenant-safe instead of an asserted
        # invariant. ADR-0003's "Postgres cannot express this" is superseded.
        sa.ForeignKeyConstraint(
            ["item_version_id", "user_id"],
            ["item_versions.id", "item_versions.user_id"],
            name="edition_cuts_item_version_id_user_fkey",
            ondelete="SET NULL (item_version_id)",
        ),
        sa.ForeignKeyConstraint(
            ["source_id", "user_id"],
            ["sources.id", "sources.user_id"],
            name="edition_cuts_source_id_user_fkey",
            ondelete="SET NULL (source_id)",
        ),
        sa.CheckConstraint(REASONS_SHAPE_CHECK, name="edition_cuts_reasons_check"),
    )
    op.create_index("edition_cuts_edition_idx", "edition_cuts", ["edition_id"])
    op.create_index(
        "edition_cuts_item_version_idx",
        "edition_cuts",
        ["item_version_id"],
        postgresql_where=sa.text("item_version_id IS NOT NULL"),
    )
    op.create_index(
        "edition_cuts_source_id_idx",
        "edition_cuts",
        ["source_id"],
        postgresql_where=sa.text("source_id IS NOT NULL"),
    )
    op.create_index("edition_cuts_user_id_idx", "edition_cuts", ["user_id"])

    op.create_table(
        "profile_item_seen",
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("first_edition_id", sa.Uuid(), nullable=True),
        sa.Column(
            "first_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("canonical_url", sa.Text(), nullable=True),
        # F5: the copied URL is frozen on write, so it carries the transform
        # version that produced it.
        sa.Column("canonical_url_version", sa.SmallInteger(), nullable=True),
        sa.PrimaryKeyConstraint("profile_id", "item_id"),
        sa.ForeignKeyConstraint(
            ["profile_id", "user_id"],
            ["profiles.id", "profiles.user_id"],
            name="profile_item_seen_profile_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["item_id", "user_id"],
            ["items.id", "items.user_id"],
            name="profile_item_seen_item_id_user_fkey",
            ondelete="RESTRICT",
        ),
        # F2: composite, column-list SET NULL.
        sa.ForeignKeyConstraint(
            ["first_edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="profile_item_seen_first_edition_id_user_fkey",
            ondelete="SET NULL (first_edition_id)",
        ),
        sa.CheckConstraint(
            "(canonical_url IS NULL) = (canonical_url_version IS NULL)",
            name="profile_item_seen_canonical_version_pairing",
        ),
    )
    op.create_index(
        "profile_item_seen_first_edition_id_idx",
        "profile_item_seen",
        ["first_edition_id"],
        postgresql_where=sa.text("first_edition_id IS NOT NULL"),
    )
    op.create_index("profile_item_seen_item_id_idx", "profile_item_seen", ["item_id"])
    op.create_index(
        "profile_item_seen_url_idx",
        "profile_item_seen",
        ["profile_id", "canonical_url"],
        postgresql_where=sa.text("canonical_url IS NOT NULL"),
    )
    op.create_index("profile_item_seen_user_id_idx", "profile_item_seen", ["user_id"])

    # ------------------------------------------------------------------ 3.5
    # Instance-level: plugins, jobs.
    op.create_table(
        "plugins",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("version", sa.Text(), nullable=False),
        sa.Column("manifest", pgsql.JSONB(), nullable=False),
        sa.Column("loaded", sa.Boolean(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "scanned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("jsonb_typeof(manifest) = 'object'", name="plugins_manifest_check"),
    )

    op.create_table(
        "jobs",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True, nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("payload", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("state", sa.Text(), server_default=sa.text("'pending'"), nullable=False),
        sa.Column(
            "run_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default=sa.text("5"), nullable=False),
        sa.Column("locked_by", sa.Text(), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("dedupe_key", sa.Text(), nullable=True),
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
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("result", pgsql.JSONB(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "state IN ('pending', 'running', 'succeeded', 'failed', 'dead')",
            name="jobs_state_check",
        ),
        sa.CheckConstraint("kind <> ''", name="jobs_kind_check"),
        sa.CheckConstraint("attempts >= 0", name="jobs_attempts_check"),
        sa.CheckConstraint("max_attempts >= 1", name="jobs_max_attempts_check"),
        sa.CheckConstraint("jsonb_typeof(payload) = 'object'", name="jobs_payload_check"),
    )
    # The active dedupe guard. It includes `running`, so a crashed worker that
    # leaves a job `running` blocks a re-enqueue of the same key: the enqueue
    # must treat the unique violation as "already queued", and the stale-running
    # reaper below reclaims it.
    op.create_index(
        "jobs_dedupe_active_uq",
        "jobs",
        ["dedupe_key"],
        unique=True,
        postgresql_where=sa.text("state IN ('pending', 'running') AND dedupe_key IS NOT NULL"),
    )
    op.create_index(
        "jobs_pending_run_at_idx",
        "jobs",
        ["run_at", "id"],
        postgresql_where=sa.text("state = 'pending'"),
    )
    op.create_index(
        "jobs_user_id_idx",
        "jobs",
        ["user_id"],
        postgresql_where=sa.text("user_id IS NOT NULL"),
    )
    # Stale-running reclaim: a worker that died holding a job leaves it
    # `running` forever. The reaper scans `locked_at` through this index.
    op.create_index(
        "jobs_stale_running_idx",
        "jobs",
        ["locked_at"],
        postgresql_where=sa.text("state = 'running'"),
    )

    # ------------------------------------------------------------------ F6
    op.execute(
        "CREATE FUNCTION set_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$"
        " BEGIN NEW.updated_at = now(); RETURN NEW; END; $$"
    )
    op.execute(
        "CREATE TRIGGER users_set_updated_at BEFORE UPDATE ON users"
        " FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER profiles_set_updated_at BEFORE UPDATE ON profiles"
        " FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER sources_set_updated_at BEFORE UPDATE ON sources"
        " FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER source_state_set_updated_at BEFORE UPDATE ON source_state"
        " FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER jobs_set_updated_at BEFORE UPDATE ON jobs"
        " FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER instance_settings_set_updated_at BEFORE UPDATE ON instance_settings"
        " FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS users_set_updated_at ON users")
    op.execute("DROP TRIGGER IF EXISTS profiles_set_updated_at ON profiles")
    op.execute("DROP TRIGGER IF EXISTS sources_set_updated_at ON sources")
    op.execute("DROP TRIGGER IF EXISTS source_state_set_updated_at ON source_state")
    op.execute("DROP TRIGGER IF EXISTS jobs_set_updated_at ON jobs")
    op.execute("DROP TRIGGER IF EXISTS instance_settings_set_updated_at ON instance_settings")
    op.execute("DROP FUNCTION IF EXISTS set_updated_at()")

    for table in (
        "jobs",
        "plugins",
        "profile_item_seen",
        "edition_cuts",
        "edition_items",
        "editions",
        "source_runs",
        "item_versions",
        "items",
        "profile_sources",
        "source_state",
        "sources",
        "profiles",
        "worker_heartbeat",
        "audit_log",
        "instance_settings",
        "invites",
        "sessions",
        "users",
    ):
        op.drop_table(table)
