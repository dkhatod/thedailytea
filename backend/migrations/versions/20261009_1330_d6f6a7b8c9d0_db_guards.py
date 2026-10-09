"""schema d6: cheap database-level guards from the review.

Revision ID: d6f6a7b8c9d0
Revises: d5e5f6a7b8c9
Create Date: 2026-10-09

External review, accepted (TASK-0005 §5A findings F, J, K, 5, §6 d6). Each of
these moves a rule that was application-only into the database, where it
cannot be forgotten by a new code path:

1. **reasons non-empty (F).** Principle 2 says every inclusion and exclusion
   carries a structured reason. That was an app rule, so a bug could store an
   item with no explanation. A CHECK makes "why am I here?" a property of the
   row. The shape check is `jsonb_typeof = 'array'` (never an object); the
   length check makes it non-empty. The `{kind, code, params}` shape itself
   stays a code concern (documented in docs/composition.md).
2. **Canonical-URL cut volume (finding 5).** Out-of-window and already-seen
   items are *counted*, not itemised: with a 7-day window and a daily edition,
   itemising them records the whole pool roughly six times as "seen". The
   counters live on `editions`; `edition_cuts` keeps the interesting
   exclusions (`cut_cap`, `cut_claimed_by_section`, `duplicate_of`).
3. **`config_hash` becomes load-bearing (J).** A partial unique index on
   `(user_id, plugin_id, config_hash) WHERE archived_at IS NULL` enforces
   US-6 ("adding the same source twice is rejected") and powers
   restore-on-refollow: re-adding an archived source restores the row instead
   of minting a new one and making the whole feed look unseen.
4. **Account and alias hygiene (K).** `lower(email)` uniqueness (the column is
   optional, so the index is partial); a slug CHECK on the layout alias,
   because a typo there silently renders an empty section; a pairing CHECK so
   an invite cannot be marked used without recording who.
5. **`source_runs` states (K).** `finished_at` is nullable, but the status
   set had no `running` state, so a row mid-run had no valid status. Adding
   `running` plus a consistency CHECK makes "finished means finished" true.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from migrations._guards import (
    column_exists as _column_exists,
)
from migrations._guards import (
    constraint_exists as _constraint_exists,
)
from migrations._guards import (
    index_exists as _index_exists,
)

# revision identifiers, used by Alembic.
revision = "d6f6a7b8c9d0"
down_revision = "d5e5f6a7b8c9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    # --- 1. reasons must be a non-empty array (principle 2) --------------
    for table in ("edition_items", "edition_cuts"):
        name = f"{table}_reasons_check"
        if not _constraint_exists(conn, name):
            op.create_check_constraint(
                name,
                table,
                "jsonb_typeof(reasons) = 'array' AND jsonb_array_length(reasons) > 0",
            )

    # --- 2. cut counters on editions (bounded cut volume) ----------------
    for column in ("cut_window_count", "cut_seen_count"):
        if not _column_exists(conn, "editions", column):
            op.add_column(
                "editions",
                sa.Column(column, sa.Integer(), server_default=sa.text("0"), nullable=False),
            )

    # --- 3. config_hash partial unique (US-6 + restore-on-refollow) ------
    if not _index_exists(conn, "sources_config_hash_active_uq"):
        op.create_index(
            "sources_config_hash_active_uq",
            "sources",
            ["user_id", "plugin_id", "config_hash"],
            unique=True,
            postgresql_where=sa.text("archived_at IS NULL"),
        )

    # --- 4a. case-insensitive email uniqueness ---------------------------
    # Replace the case-sensitive partial index with a lower(email) one.
    if _index_exists(conn, "users_email_key"):
        op.drop_index("users_email_key", table_name="users")
    if not _index_exists(conn, "users_email_lower_key"):
        op.create_index(
            "users_email_lower_key",
            "users",
            [sa.text("lower(email)")],
            unique=True,
            postgresql_where=sa.text("email IS NOT NULL"),
        )

    # --- 4b. alias slug format -------------------------------------------
    if not _constraint_exists(conn, "profile_sources_alias_format"):
        op.create_check_constraint(
            "profile_sources_alias_format",
            "profile_sources",
            "alias ~ '^[a-z0-9][a-z0-9-]{0,31}$'",
        )

    # --- 4c. invite used_by / used_at are set together -------------------
    if not _constraint_exists(conn, "invites_used_pairing"):
        op.create_check_constraint(
            "invites_used_pairing",
            "invites",
            "(used_by IS NULL) = (used_at IS NULL)",
        )

    # --- 5. source_runs 'running' + finished consistency -----------------
    if _constraint_exists(conn, "source_runs_status_check"):
        op.drop_constraint("source_runs_status_check", "source_runs", type_="check")
    op.create_check_constraint(
        "source_runs_status_check",
        "source_runs",
        "status IN ('running', 'ok', 'partial', 'failed')",
    )
    if not _constraint_exists(conn, "source_runs_finished_check"):
        op.create_check_constraint(
            "source_runs_finished_check",
            "source_runs",
            "status = 'running' OR finished_at IS NOT NULL",
        )


def downgrade() -> None:
    conn = op.get_bind()

    if _constraint_exists(conn, "source_runs_finished_check"):
        op.drop_constraint("source_runs_finished_check", "source_runs", type_="check")
    if _constraint_exists(conn, "source_runs_status_check"):
        op.drop_constraint("source_runs_status_check", "source_runs", type_="check")
    op.create_check_constraint(
        "source_runs_status_check",
        "source_runs",
        "status IN ('ok', 'partial', 'failed')",
    )

    if _constraint_exists(conn, "invites_used_pairing"):
        op.drop_constraint("invites_used_pairing", "invites", type_="check")
    if _constraint_exists(conn, "profile_sources_alias_format"):
        op.drop_constraint("profile_sources_alias_format", "profile_sources", type_="check")

    if _index_exists(conn, "users_email_lower_key"):
        op.drop_index("users_email_lower_key", table_name="users")
    if not _index_exists(conn, "users_email_key"):
        op.create_index(
            "users_email_key",
            "users",
            ["email"],
            unique=True,
            postgresql_where=sa.text("email IS NOT NULL"),
        )

    if _index_exists(conn, "sources_config_hash_active_uq"):
        op.drop_index("sources_config_hash_active_uq", table_name="sources")

    for column in ("cut_seen_count", "cut_window_count"):
        if _column_exists(conn, "editions", column):
            op.drop_column("editions", column)

    for table in ("edition_cuts", "edition_items"):
        name = f"{table}_reasons_check"
        if _constraint_exists(conn, name):
            op.drop_constraint(name, table, type_="check")
