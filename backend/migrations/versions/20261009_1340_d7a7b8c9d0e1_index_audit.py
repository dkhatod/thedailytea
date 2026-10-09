"""schema d7: index audit from the review.

Revision ID: d7a7b8c9d0e1
Revises: d6f6a7b8c9d0
Create Date: 2026-10-09

External review, accepted (TASK-0005 §5A finding 7, §6 d7).

Drops (redundant — a unique index already has the column as its prefix):

- `edition_items_edition_idx`: `UNIQUE (edition_id, section_key, position)`
  already covers lookups by `edition_id`.
- `sessions_active_idx`: token lookups go through the unique index. Note
  `sessions_expires_at_idx` is deliberately kept — the partial index excludes
  revoked rows, so it is what pruning scans.

Kept (the review said "only if you look editions up by date"; the history page
is a date-ordered lookup, so it stays):

- `editions_profile_date_idx`.

Adds (Postgres does not index FK columns, so RESTRICT / SET NULL checks and
account deletion seq-scan without these):

- `profile_sources (source_id)`
- `profile_item_seen (item_id)`
- `profile_item_seen (first_edition_id) WHERE NOT NULL`
- `edition_cuts (source_id) WHERE NOT NULL`
- `audit_log (actor_id) WHERE NOT NULL`

Tightens:

- `edition_cuts_item_version_idx` -> `WHERE item_version_id IS NOT NULL`
  (smaller index; rows nulled by retention are not interesting).
- `jobs_pending_run_at_idx` already became `(run_at, id)` in d4; d4 is
  idempotent for it, and this migration does not touch it again.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from migrations._guards import (
    index_exists as _index_exists,
)

# revision identifiers, used by Alembic.
revision = "d7a7b8c9d0e1"
down_revision = "d6f6a7b8c9d0"
branch_labels = None
depends_on = None

# (index name, table, columns, partial predicate or None)
_ADD: tuple[tuple[str, str, tuple[str, ...], str | None], ...] = (
    ("profile_sources_source_id_idx", "profile_sources", ("source_id",), None),
    ("profile_item_seen_item_id_idx", "profile_item_seen", ("item_id",), None),
    (
        "profile_item_seen_first_edition_id_idx",
        "profile_item_seen",
        ("first_edition_id",),
        "first_edition_id IS NOT NULL",
    ),
    (
        "edition_cuts_source_id_idx",
        "edition_cuts",
        ("source_id",),
        "source_id IS NOT NULL",
    ),
    (
        "audit_log_actor_id_idx",
        "audit_log",
        ("actor_id",),
        "actor_id IS NOT NULL",
    ),
)

# Redundant indexes removed by this migration.
_DROP: tuple[tuple[str, str], ...] = (
    ("edition_items_edition_idx", "edition_items"),
    ("sessions_active_idx", "sessions"),
)


def upgrade() -> None:
    conn = op.get_bind()

    for name, table in _DROP:
        if _index_exists(conn, name):
            op.drop_index(name, table_name=table)

    for name, table, columns, predicate in _ADD:
        if not _index_exists(conn, name):
            op.create_index(
                name,
                table,
                list(columns),
                postgresql_where=sa.text(predicate) if predicate else None,
            )

    # Tighten edition_cuts_item_version_idx: drop and recreate with the
    # partial predicate. The index holds no data of its own.
    if _index_exists(conn, "edition_cuts_item_version_idx"):
        op.drop_index("edition_cuts_item_version_idx", table_name="edition_cuts")
    op.create_index(
        "edition_cuts_item_version_idx",
        "edition_cuts",
        ["item_version_id"],
        postgresql_where=sa.text("item_version_id IS NOT NULL"),
    )


def downgrade() -> None:
    conn = op.get_bind()

    if _index_exists(conn, "edition_cuts_item_version_idx"):
        op.drop_index("edition_cuts_item_version_idx", table_name="edition_cuts")
    op.create_index("edition_cuts_item_version_idx", "edition_cuts", ["item_version_id"])

    for name, table, _columns, _predicate in _ADD:
        if _index_exists(conn, name):
            op.drop_index(name, table_name=table)

    # Restore the two dropped indexes in their original shape.
    if not _index_exists(conn, "edition_items_edition_idx"):
        op.create_index("edition_items_edition_idx", "edition_items", ["edition_id"])
    if not _index_exists(conn, "sessions_active_idx"):
        op.create_index(
            "sessions_active_idx",
            "sessions",
            ["expires_at"],
            postgresql_where=sa.text("revoked_at IS NULL"),
        )
