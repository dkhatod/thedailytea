"""Repair databases stamped by either of the two former 0015 revisions.

One 0015 added editions.notes; the other changed Substack sources. A database
stamped 0015 can have either history. Preserve source data and ensure that the
column expected by the canonical 0015 exists.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import column_exists

revision = "000000000016"
down_revision = "000000000015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if not column_exists(op.get_bind(), "editions", "notes"):
        op.add_column("editions", sa.Column("notes", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    # 0015 owns the column. It may have existed before this repair, so a
    # downgrade of 0016 must not destroy any edition notes.
    pass
