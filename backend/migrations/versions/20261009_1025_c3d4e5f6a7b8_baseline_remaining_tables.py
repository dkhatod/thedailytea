"""baseline: the remaining 15 tables from docs/schema.md + cloud drift.

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-10-09

Bootstrap note: the first two migrations only ever created `users`,
`sessions` and `worker_heartbeat`. The other tables from §3 of
docs/schema.md existed only because the shared cloud database (Supabase)
was built by hand. This migration makes `scripts/migrate.py` able to
produce the full schema on a brand-new database, and closes the drift
found between the hand-built cloud shape and the migrated shape:

- `sessions` gains `absolute_expires_at`, `revoked_at`, and the partial
  index `sessions_active_idx`.
- `users` gains `updated_at`.

Every step is existence-guarded, in the style of the first migration, so
the same revision is a no-op on a fully hand-built database. DDL is
mirrored from a verified dump of the cloud database (pg_class,
pg_constraint, pg_index), creation order follows FK dependencies.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pgsql

# revision identifiers, used by Alembic.
revision = "c3d4e5f6a7b8"
down_revision = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None


def _column_exists(conn: sa.Connection, table: str, column: str) -> bool:
    row = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.columns"
            " WHERE table_schema = 'public' AND table_name = :t AND column_name = :c"
        ),
        {"t": table, "c": column},
    ).first()
    return row is not None


def _constraint_exists(conn: sa.Connection, name: str) -> bool:
    row = conn.execute(
        sa.text("SELECT 1 FROM pg_constraint WHERE conname = :n"), {"n": name}
    ).first()
    return row is not None


def _index_exists(conn: sa.Connection, name: str) -> bool:
    row = conn.execute(
        sa.text("SELECT 1 FROM pg_indexes WHERE schemaname = 'public' AND indexname = :n"),
        {"n": name},
    ).first()
    return row is not None


def _table_exists(conn: sa.Connection, table: str) -> bool:
    row = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.tables"
            " WHERE table_schema = 'public' AND table_name = :t"
        ),
        {"t": table},
    ).first()
    return row is not None


def upgrade() -> None:
    conn = op.get_bind()

    # --- profiles (-> users) ----------------------------------------------
    if not _table_exists(conn, "profiles"):
        op.create_table(
            "profiles",
            sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
            sa.Column("user_id", sa.Uuid(), nullable=False),
            sa.Column("name", sa.Text(), nullable=False),
            sa.Column("schedule", pgsql.JSONB(), nullable=False),
            sa.Column("next_compose_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("layout", pgsql.JSONB(), nullable=False),
            sa.Column("layout_schema", sa.Integer(), nullable=False),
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
            sa.ForeignKeyConstraint(
                ["user_id"], ["users.id"], ondelete="RESTRICT", name="profiles_user_id_fkey"
            ),
        )
        op.create_index("profiles_user_id_idx", "profiles", ["user_id"])
        op.create_index(
            "profiles_due_idx",
            "profiles",
            ["next_compose_at"],
            postgresql_where="archived_at IS NULL AND next_compose_at IS NOT NULL",
        )

    # --- sources (-> users) ------------------------------------------------
    if not _table_exists(conn, "sources"):
        op.create_table(
            "sources",
            sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
            sa.Column("user_id", sa.Uuid(), nullable=False),
            sa.Column("plugin_id", sa.Text(), nullable=False),
            sa.Column("name", sa.Text(), nullable=False),
            sa.Column(
                "config", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False
            ),
            sa.Column("secrets_encrypted", sa.LargeBinary(), nullable=True),
            sa.Column(
                "tags", sa.ARRAY(sa.Text()), server_default=sa.text("'{}'::text[]"), nullable=False
            ),
            sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("schedule_override", pgsql.JSONB(), nullable=True),
            sa.Column(
                "state", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False
            ),
            sa.Column("health", sa.Text(), server_default=sa.text("'unknown'"), nullable=False),
            sa.Column(
                "consecutive_failures", sa.Integer(), server_default=sa.text("0"), nullable=False
            ),
            sa.Column("next_fetch_at", sa.DateTime(timezone=True), nullable=True),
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
            sa.ForeignKeyConstraint(
                ["user_id"], ["users.id"], ondelete="RESTRICT", name="sources_user_id_fkey"
            ),
            sa.CheckConstraint(
                "health IN ('unknown', 'ok', 'degraded', 'failed')", name="sources_health_check"
            ),
        )
        op.create_index("sources_user_id_idx", "sources", ["user_id"])
        op.create_index(
            "sources_due_idx",
            "sources",
            ["next_fetch_at"],
            postgresql_where="enabled AND archived_at IS NULL AND next_fetch_at IS NOT NULL",
        )

    # --- items (-> sources) ------------------------------------------------
    if not _table_exists(conn, "items"):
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
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("source_id", "external_id", name="items_source_id_external_id_key"),
            sa.ForeignKeyConstraint(
                ["source_id"], ["sources.id"], ondelete="RESTRICT", name="items_source_id_fkey"
            ),
        )

    # --- item_versions (-> items) ------------------------------------------
    if not _table_exists(conn, "item_versions"):
        op.create_table(
            "item_versions",
            sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
            sa.Column("item_id", sa.Uuid(), nullable=False),
            sa.Column("type", sa.Text(), nullable=False),
            sa.Column("schema_version", sa.Integer(), nullable=False),
            sa.Column("title", sa.Text(), nullable=True),
            sa.Column("url", sa.Text(), nullable=True),
            sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("payload", pgsql.JSONB(), nullable=False),
            sa.Column("content_hash", sa.LargeBinary(), nullable=False),
            sa.Column(
                "fetched_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "item_id", "content_hash", name="item_versions_item_id_content_hash_key"
            ),
            sa.ForeignKeyConstraint(
                ["item_id"], ["items.id"], ondelete="RESTRICT", name="item_versions_item_id_fkey"
            ),
        )
        op.create_index(
            "item_versions_item_fetched_idx",
            "item_versions",
            ["item_id", sa.text("fetched_at DESC")],
        )

    # --- editions (-> profiles) --------------------------------------------
    if not _table_exists(conn, "editions"):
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
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("profile_id", "number", name="editions_profile_id_number_key"),
            sa.ForeignKeyConstraint(
                ["profile_id"],
                ["profiles.id"],
                ondelete="RESTRICT",
                name="editions_profile_id_fkey",
            ),
            sa.CheckConstraint(
                "trigger IN ('schedule', 'manual', 'catchup')", name="editions_trigger_check"
            ),
            sa.CheckConstraint("status IN ('ready', 'partial')", name="editions_status_check"),
        )
        op.create_index(
            "editions_profile_date_idx", "editions", ["profile_id", sa.text("local_date DESC")]
        )

    # --- edition_items (-> editions, item_versions) ------------------------
    if not _table_exists(conn, "edition_items"):
        op.create_table(
            "edition_items",
            sa.Column(
                "id",
                sa.BigInteger(),
                sa.Identity(),
                primary_key=True,
                nullable=False,
            ),
            sa.Column("edition_id", sa.Uuid(), nullable=False),
            sa.Column("section_key", sa.Text(), nullable=False),
            sa.Column("position", sa.Integer(), nullable=False),
            sa.Column("item_version_id", sa.Uuid(), nullable=False),
            sa.Column(
                "display", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False
            ),
            sa.Column("reasons", pgsql.JSONB(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "edition_id",
                "section_key",
                "position",
                name="edition_items_edition_id_section_key_position_key",
            ),
            sa.ForeignKeyConstraint(
                ["edition_id"],
                ["editions.id"],
                ondelete="RESTRICT",
                name="edition_items_edition_id_fkey",
            ),
            sa.ForeignKeyConstraint(
                ["item_version_id"],
                ["item_versions.id"],
                ondelete="RESTRICT",
                name="edition_items_item_version_id_fkey",
            ),
        )
        op.create_index("edition_items_edition_idx", "edition_items", ["edition_id"])
        op.create_index("edition_items_item_version_idx", "edition_items", ["item_version_id"])

    # --- edition_cuts (-> editions, item_versions, sources) ----------------
    if not _table_exists(conn, "edition_cuts"):
        op.create_table(
            "edition_cuts",
            sa.Column(
                "id",
                sa.BigInteger(),
                sa.Identity(),
                primary_key=True,
                nullable=False,
            ),
            sa.Column("edition_id", sa.Uuid(), nullable=False),
            sa.Column("section_key", sa.Text(), nullable=False),
            sa.Column("item_version_id", sa.Uuid(), nullable=True),
            sa.Column("source_id", sa.Uuid(), nullable=True),
            sa.Column("title_snapshot", sa.Text(), nullable=True),
            sa.Column("url_snapshot", sa.Text(), nullable=True),
            sa.Column("reasons", pgsql.JSONB(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.ForeignKeyConstraint(
                ["edition_id"],
                ["editions.id"],
                ondelete="RESTRICT",
                name="edition_cuts_edition_id_fkey",
            ),
            sa.ForeignKeyConstraint(
                ["item_version_id"],
                ["item_versions.id"],
                ondelete="SET NULL",
                name="edition_cuts_item_version_id_fkey",
            ),
            sa.ForeignKeyConstraint(
                ["source_id"],
                ["sources.id"],
                ondelete="SET NULL",
                name="edition_cuts_source_id_fkey",
            ),
        )
        op.create_index("edition_cuts_edition_idx", "edition_cuts", ["edition_id"])
        op.create_index("edition_cuts_item_version_idx", "edition_cuts", ["item_version_id"])

    # --- profile_sources (-> profiles, sources) ----------------------------
    if not _table_exists(conn, "profile_sources"):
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
            sa.PrimaryKeyConstraint("profile_id", "source_id"),
            sa.UniqueConstraint("profile_id", "alias", name="profile_sources_profile_id_alias_key"),
            sa.ForeignKeyConstraint(
                ["profile_id"],
                ["profiles.id"],
                ondelete="CASCADE",
                name="profile_sources_profile_id_fkey",
            ),
            sa.ForeignKeyConstraint(
                ["source_id"],
                ["sources.id"],
                ondelete="RESTRICT",
                name="profile_sources_source_id_fkey",
            ),
            sa.CheckConstraint(
                "priority >= 1 AND priority <= 5", name="profile_sources_priority_check"
            ),
        )

    # --- profile_item_seen (-> profiles, items, editions) ------------------
    if not _table_exists(conn, "profile_item_seen"):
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
            sa.PrimaryKeyConstraint("profile_id", "item_id"),
            sa.ForeignKeyConstraint(
                ["profile_id"],
                ["profiles.id"],
                ondelete="CASCADE",
                name="profile_item_seen_profile_id_fkey",
            ),
            sa.ForeignKeyConstraint(
                ["item_id"],
                ["items.id"],
                ondelete="RESTRICT",
                name="profile_item_seen_item_id_fkey",
            ),
            sa.ForeignKeyConstraint(
                ["first_edition_id"],
                ["editions.id"],
                ondelete="SET NULL",
                name="profile_item_seen_first_edition_id_fkey",
            ),
        )

    # --- invites (-> users) -------------------------------------------------
    if not _table_exists(conn, "invites"):
        op.create_table(
            "invites",
            sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
            sa.Column("token_hash", sa.LargeBinary(), nullable=False),
            sa.Column("created_by", sa.Uuid(), nullable=False),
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
                ["created_by"], ["users.id"], ondelete="RESTRICT", name="invites_created_by_fkey"
            ),
            sa.ForeignKeyConstraint(
                ["used_by"], ["users.id"], ondelete="RESTRICT", name="invites_used_by_fkey"
            ),
        )

    # --- plugins ------------------------------------------------------------
    if not _table_exists(conn, "plugins"):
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
        )

    # --- audit_log (-> users) -----------------------------------------------
    if not _table_exists(conn, "audit_log"):
        op.create_table(
            "audit_log",
            sa.Column(
                "id",
                sa.BigInteger(),
                sa.Identity(),
                primary_key=True,
                nullable=False,
            ),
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
            sa.PrimaryKeyConstraint("id"),
            sa.ForeignKeyConstraint(
                ["actor_id"], ["users.id"], ondelete="SET NULL", name="audit_log_actor_id_fkey"
            ),
        )
        op.create_index("audit_log_created_at_idx", "audit_log", [sa.text("created_at DESC")])

    # --- instance_settings ---------------------------------------------------
    if not _table_exists(conn, "instance_settings"):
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

    # --- jobs -----------------------------------------------------------------
    if not _table_exists(conn, "jobs"):
        op.create_table(
            "jobs",
            sa.Column(
                "id",
                sa.BigInteger(),
                sa.Identity(),
                primary_key=True,
                nullable=False,
            ),
            sa.Column("kind", sa.Text(), nullable=False),
            sa.Column(
                "payload", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False
            ),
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
            sa.PrimaryKeyConstraint("id"),
            sa.CheckConstraint(
                "state IN ('pending', 'running', 'succeeded', 'failed', 'dead')",
                name="jobs_state_check",
            ),
        )
        op.create_index(
            "jobs_pending_run_at_idx", "jobs", ["run_at"], postgresql_where="state = 'pending'"
        )

    # --- source_runs (-> sources) ---------------------------------------------
    if not _table_exists(conn, "source_runs"):
        op.create_table(
            "source_runs",
            sa.Column(
                "id",
                sa.BigInteger(),
                sa.Identity(),
                primary_key=True,
                nullable=False,
            ),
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
            sa.PrimaryKeyConstraint("id"),
            sa.ForeignKeyConstraint(
                ["source_id"], ["sources.id"], ondelete="CASCADE", name="source_runs_source_id_fkey"
            ),
            sa.CheckConstraint(
                "status IN ('ok', 'partial', 'failed')", name="source_runs_status_check"
            ),
        )
        op.create_index(
            "source_runs_source_started_idx",
            "source_runs",
            ["source_id", sa.text("started_at DESC")],
        )

    # --- drift: sessions --------------------------------------------------------
    # `absolute_expires_at` is NOT NULL on the cloud shape. Adding it on a
    # database with existing rows requires a temporary default, then strip it
    # so the final shape matches the cloud (NOT NULL, no default).
    if not _column_exists(conn, "sessions", "absolute_expires_at"):
        op.add_column(
            "sessions",
            sa.Column(
                "absolute_expires_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )
        op.alter_column("sessions", "absolute_expires_at", server_default=None)
    if not _column_exists(conn, "sessions", "revoked_at"):
        op.add_column(
            "sessions", sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True)
        )
    if not _index_exists(conn, "sessions_active_idx"):
        op.create_index(
            "sessions_active_idx",
            "sessions",
            ["expires_at"],
            postgresql_where="revoked_at IS NULL",
        )

    # --- drift: users -------------------------------------------------------------
    if not _column_exists(conn, "users", "updated_at"):
        op.add_column(
            "users",
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )


def downgrade() -> None:
    conn = op.get_bind()

    if _column_exists(conn, "users", "updated_at"):
        op.drop_column("users", "updated_at")
    if _index_exists(conn, "sessions_active_idx"):
        op.drop_index("sessions_active_idx", table_name="sessions")
    if _column_exists(conn, "sessions", "revoked_at"):
        op.drop_column("sessions", "revoked_at")
    if _column_exists(conn, "sessions", "absolute_expires_at"):
        op.drop_column("sessions", "absolute_expires_at")

    for table, indexes in (
        ("source_runs", ["source_runs_source_started_idx"]),
        ("jobs", ["jobs_pending_run_at_idx"]),
        ("instance_settings", []),
        ("audit_log", ["audit_log_created_at_idx"]),
        ("plugins", []),
        ("invites", []),
        ("profile_item_seen", []),
        ("profile_sources", []),
        ("edition_cuts", ["edition_cuts_edition_idx", "edition_cuts_item_version_idx"]),
        ("edition_items", ["edition_items_edition_idx", "edition_items_item_version_idx"]),
        ("editions", ["editions_profile_date_idx"]),
        ("item_versions", ["item_versions_item_fetched_idx"]),
        ("items", []),
        ("sources", ["sources_user_id_idx", "sources_due_idx"]),
        ("profiles", ["profiles_user_id_idx", "profiles_due_idx"]),
    ):
        for index in indexes:
            if _index_exists(conn, index):
                op.drop_index(index, table_name=table)
        if _table_exists(conn, table):
            op.drop_table(table)
