"""schema d10: drop `sessions.absolute_expires_at` (it blocks session inserts).

Revision ID: d10d0e1f2a3b
Revises: d9c9d0e1f2a3
Create Date: 2026-10-09

**A pre-existing bug, not a review item.** Found while verifying the cloud
apply for TASK-0006. It is independent of d1-d9.

The baseline migration (`c3d4e5f6a7b8`) mirrored the hand-built cloud shape and
created `sessions.absolute_expires_at` as `NOT NULL`. Nothing in the
application ever writes it: `app/core/auth/sessions.py` derives the absolute
maximum as `created_at + ABSOLUTE_TTL`, deliberately, "so it cannot be extended
by a bug", and the purge query recomputes it in SQL
(`created_at + :absolute <= :now`).

So on every database built by the migrations, **every insert into `sessions`
raises `NotNullViolation`, and no session can be created.** Reproduced in
`backend/tests/test_auth_db_sessions.py`.

The column is dropped rather than made nullable or defaulted:

- **Not nullable in place:** it would fix the insert while leaving a dead
  column that no code reads and no doc describes.
- **Not defaulted:** a default would create a *second source of truth* for a
  fact the app derives. The stored value could then disagree with the computed
  clamp — the same drift class this task removed elsewhere (`layout_schema`
  became a generated column in d8 for exactly this reason).
- **Dropped:** the schema matches the behaviour the application implements.

Verified pre-existing (not caused by d1-d9): a database migrated only to
`c3d4e5f6a7b8` already has the column `NOT NULL`.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from migrations._guards import (
    column_exists as _column_exists,
)

# revision identifiers, used by Alembic.
revision = "d10d0e1f2a3b"
down_revision = "d9c9d0e1f2a3"
branch_labels = None
depends_on = None

_COLUMN = "absolute_expires_at"


def upgrade() -> None:
    conn = op.get_bind()

    if _column_exists(conn, "sessions", _COLUMN):
        op.drop_column("sessions", _COLUMN)


def downgrade() -> None:
    conn = op.get_bind()

    # Restore the column in the shape it was found, so a downgrade returns the
    # database to its previous state. It stays NOT NULL, because that is what
    # the baseline migration created — including the bug it caused, which is
    # the honest meaning of a downgrade here.
    if not _column_exists(conn, "sessions", _COLUMN):
        op.add_column(
            "sessions",
            sa.Column(
                _COLUMN,
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
        )
        # Match the original: NOT NULL with no default, so a downgraded
        # database behaves exactly as it did before this migration.
        op.execute(
            sa.text("UPDATE sessions SET absolute_expires_at = created_at + interval '30 days'")
        )
        op.alter_column("sessions", _COLUMN, server_default=None)
