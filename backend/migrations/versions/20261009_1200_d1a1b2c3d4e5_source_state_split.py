"""schema d1: split worker-owned fetch state out of `sources` (TASK-0005 review).

Revision ID: d1a1b2c3d4e5
Revises: c3d4e5f6a7b8
Create Date: 2026-10-09

External review, accepted (TASK-0005 §5A finding 1, §6 d1). Rationale:

`next_fetch_at` is written on every fetch. On a wide config row that
blocks HOT updates, so the whole row is rewritten by the worker. It also
makes `sources.updated_at` mean two different things (a user edit and a
worker write), which breaks cache/UI assumptions and any future
optimistic-concurrency check.

`source_state` is worker-owned, 1:1 with `sources`, and resettable. It
carries: health, consecutive_failures, next_fetch_at, and the plugin's
opaque `state` JSON.

Ownership rules (application-level, documented in docs/data-model.md):

- The state row is created in the same transaction as its source.
- `next_fetch_at` is NULL while the source is disabled or archived, so
  the due query touches only `source_state`.
- `consecutive_failures` is authoritative. `health` is derived from it and
  exists for display only.
- The `enabled` / `archived_at` predicate stays on `sources`, because it
  is user config. The fetch loop therefore joins:
      FROM sources s JOIN source_state st ON st.source_id = s.id
      WHERE s.enabled AND s.archived_at IS NULL AND st.next_fetch_at <= now()

Both live databases are empty of sources today, so the backfill in step 3
is a no-op in practice but is written anyway: it is the correct behaviour
for any database that does have rows.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pgsql

# revision identifiers, used by Alembic.
revision = "d1a1b2c3d4e5"
down_revision = "c3d4e5f6a7b8"
branch_labels = None
depends_on = None

_TABLE = "source_state"
_MOVED = ("health", "consecutive_failures", "next_fetch_at", "state")


def _table_exists(conn: sa.Connection, table: str) -> bool:
    row = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.tables"
            " WHERE table_schema = 'public' AND table_name = :t"
        ),
        {"t": table},
    ).first()
    return row is not None


def _column_exists(conn: sa.Connection, table: str, column: str) -> bool:
    row = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.columns"
            " WHERE table_schema = 'public' AND table_name = :t AND column_name = :c"
        ),
        {"t": table, "c": column},
    ).first()
    return row is not None


def _index_exists(conn: sa.Connection, name: str) -> bool:
    row = conn.execute(
        sa.text("SELECT 1 FROM pg_indexes WHERE schemaname = 'public' AND indexname = :n"),
        {"n": name},
    ).first()
    return row is not None


def upgrade() -> None:
    conn = op.get_bind()

    # --- 1. create source_state (needs sources for the FK) ----------------
    if not _table_exists(conn, _TABLE):
        op.create_table(
            _TABLE,
            sa.Column("source_id", sa.Uuid(), nullable=False),
            sa.Column("health", sa.Text(), server_default=sa.text("'unknown'"), nullable=False),
            sa.Column(
                "consecutive_failures", sa.Integer(), server_default=sa.text("0"), nullable=False
            ),
            sa.Column("next_fetch_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "state", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("source_id"),
            sa.ForeignKeyConstraint(
                ["source_id"],
                ["sources.id"],
                ondelete="CASCADE",
                name="source_state_source_id_fkey",
            ),
            sa.CheckConstraint(
                "health IN ('unknown', 'ok', 'degraded', 'failed')",
                name="source_state_health_check",
            ),
        )

    # --- 2. backfill from sources, in the same transaction ---------------
    # Only run while the columns still exist on `sources`.
    if all(_column_exists(conn, "sources", c) for c in _MOVED):
        op.execute(
            sa.text(
                "INSERT INTO source_state"
                " (source_id, health, consecutive_failures, next_fetch_at, state, updated_at)"
                " SELECT id, health, consecutive_failures, next_fetch_at, state, updated_at"
                " FROM sources"
                " ON CONFLICT (source_id) DO NOTHING"
            )
        )

    # --- 3. the due index moves to the narrow table ----------------------
    # No `enabled`/`archived_at` predicate here: those columns stay on
    # `sources`, which the fetch query joins. This index only needs to find
    # rows that are due at all.
    if not _index_exists(conn, "source_state_due_idx"):
        op.create_index(
            "source_state_due_idx",
            _TABLE,
            ["next_fetch_at"],
            postgresql_where="next_fetch_at IS NOT NULL",
        )

    # --- 4. drop the moved columns and the old due index -----------------
    if _index_exists(conn, "sources_due_idx"):
        op.drop_index("sources_due_idx", table_name="sources")
    for column in _MOVED:
        if _column_exists(conn, "sources", column):
            op.drop_column("sources", column)
    # `sources_health_check` was implied by `health`; drop it if the column
    # is already gone on a database that lost the column without the
    # constraint (defensive: the DDL above drops both together).
    if not _column_exists(conn, "sources", "health"):
        op.execute(sa.text("ALTER TABLE sources DROP CONSTRAINT IF EXISTS sources_health_check"))


def downgrade() -> None:
    conn = op.get_bind()

    # --- restore the columns on sources ----------------------------------
    if not _column_exists(conn, "sources", "health"):
        op.add_column(
            "sources",
            sa.Column("health", sa.Text(), server_default=sa.text("'unknown'"), nullable=False),
        )
    if not _column_exists(conn, "sources", "consecutive_failures"):
        op.add_column(
            "sources",
            sa.Column(
                "consecutive_failures", sa.Integer(), server_default=sa.text("0"), nullable=False
            ),
        )
    if not _column_exists(conn, "sources", "next_fetch_at"):
        op.add_column(
            "sources", sa.Column("next_fetch_at", sa.DateTime(timezone=True), nullable=True)
        )
    if not _column_exists(conn, "sources", "state"):
        op.add_column(
            "sources",
            sa.Column(
                "state", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False
            ),
        )

    # --- copy the state back ---------------------------------------------
    if _table_exists(conn, _TABLE):
        op.execute(
            sa.text(
                "UPDATE sources s SET"
                " health = st.health,"
                " consecutive_failures = st.consecutive_failures,"
                " next_fetch_at = st.next_fetch_at,"
                " state = st.state"
                " FROM source_state st WHERE st.source_id = s.id"
            )
        )

    if not _index_exists(conn, "sources_due_idx"):
        op.create_index(
            "sources_due_idx",
            "sources",
            ["next_fetch_at"],
            postgresql_where="enabled AND archived_at IS NULL AND next_fetch_at IS NOT NULL",
        )
    if _index_exists(conn, "source_state_due_idx"):
        op.drop_index("source_state_due_idx", table_name=_TABLE)
    if _table_exists(conn, _TABLE):
        op.drop_table(_TABLE)

    # Recreate the check constraint that travelled with `health`.
    conn.execute(sa.text("ALTER TABLE sources DROP CONSTRAINT IF EXISTS sources_health_check"))
    op.create_check_constraint(
        "sources_health_check",
        "sources",
        "health IN ('unknown', 'ok', 'degraded', 'failed')",
    )
