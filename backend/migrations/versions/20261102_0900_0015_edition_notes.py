"""An edition remembers the sections that printed nothing (docs/composition-engine.md).

A quiet section charges no band and no page: the composer advances to the next
section, which is why a paper never spends ink on a section that had nothing.
That made quiet indistinguishable from broken, so the composer now charges one
row for a line that says so — "Books · Nothing new today." — and the reader sees
it in the paper, not only on the edition page.

The row's position has to live with the edition. `frozen_layout` is the input the
reader's paper was composed from, `edition_items` is one row per printed item,
and a note has no item; nothing else on `editions` can hold it. So the notes
become a nullable JSONB column: `[{section_key, title, text, page, row}, ...]`.

Nullable, and null rather than `[]`, so an edition composed before this change
reads the same way as a paper whose sections all printed: neither has anything
to add. Editions stay append-only; this column is written once, in the same
insert as the rest of the edition.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import column_exists

revision = "000000000015"
down_revision = "000000000014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    if not column_exists(conn, "editions", "notes"):
        op.add_column("editions", sa.Column("notes", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    conn = op.get_bind()
    if column_exists(conn, "editions", "notes"):
        op.drop_column("editions", "notes")
