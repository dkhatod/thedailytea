"""schema d9: reconcile two indexes the hand-built cloud diverged on.

Revision ID: d9c9d0e1f2a3
Revises: d8b8c9d0e1f2
Create Date: 2026-10-09

Found by diffing the cloud schema against the migrated schema after applying
d1-d8. Both differences are **pre-existing** (they predate this task) and both
are real:

1. **`sessions_expires_at_idx` is missing on the cloud.** The first migration
   (`a1b2c3d4e5f6`) creates it, but that migration is existence-guarded for
   hand-built databases, and the cloud `sessions` table was created by hand
   without it. The index is what the session-pruning job scans, so its absence
   is a performance bug on the cloud, not just cosmetic drift.

2. **`jobs_dedupe_active_key` is a redundant duplicate on the cloud.** The
   hand-built `jobs` table already carried a unique index on the same
   expression that `d4` then created as `jobs_dedupe_active_uq`. The two are
   logically identical (same columns, same predicate; only the `AND` order in
   the rendered text differs), so one is pure write-overhead.

Direction of the fix matters. The rule from TASK-0005 finding M is that the
cloud is built **only** through Alembic, so the hand-built artefact is the one
that goes: `jobs_dedupe_active_key` is dropped and the migration's own
`sessions_expires_at_idx` is created.

Both steps are guarded, so this migration is a no-op on a database that
already agrees with the migrations (the local one).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from migrations._guards import (
    index_exists as _index_exists,
)

# revision identifiers, used by Alembic.
revision = "d9c9d0e1f2a3"
down_revision = "d8b8c9d0e1f2"
branch_labels = None
depends_on = None

# A hand-built artefact, superseded by the migration's own unique index.
_REDUNDANT_ON_CLOUD = "jobs_dedupe_active_key"
# Declared by the first migration; absent wherever `sessions` was hand-built.
_MISSING_ON_CLOUD = "sessions_expires_at_idx"


def upgrade() -> None:
    conn = op.get_bind()

    # --- 1. restore an index the migrations declare ----------------------
    # The session-pruning job scans this; without it, pruning seq-scans.
    if not _index_exists(conn, _MISSING_ON_CLOUD):
        op.create_index(_MISSING_ON_CLOUD, "sessions", ["expires_at"])

    # --- 2. drop the hand-built duplicate --------------------------------
    # Only when the migration's equivalent is actually present, so this can
    # never leave `jobs` without a dedupe guard.
    if _index_exists(conn, _REDUNDANT_ON_CLOUD) and _index_exists(conn, "jobs_dedupe_active_uq"):
        op.drop_index(_REDUNDANT_ON_CLOUD, table_name="jobs")


def downgrade() -> None:
    conn = op.get_bind()

    # Recreate the artefact shape on the cloud so a downgrade returns the
    # database to the state it was actually found in.
    if not _index_exists(conn, _REDUNDANT_ON_CLOUD):
        op.create_index(
            _REDUNDANT_ON_CLOUD,
            "jobs",
            ["dedupe_key"],
            unique=True,
            postgresql_where=sa.text("dedupe_key IS NOT NULL AND state IN ('pending', 'running')"),
        )

    if _index_exists(conn, _MISSING_ON_CLOUD):
        op.drop_index(_MISSING_ON_CLOUD, table_name="sessions")
