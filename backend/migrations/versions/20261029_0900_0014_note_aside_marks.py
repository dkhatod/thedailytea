"""A note remembers which comments the reader set aside (ADR-0030).

Set-aside is a per-note presentation judgment about a shared comment: sink it out
of this note's comment list, bring it back when asked. Until now it lived in the
browser only, so it did not survive a device or a cleared storage. This table
makes it a property of the note, beside the pins.

It is a link row, not a copy, exactly like `note_marks`: it names a highlight, it
does not duplicate its quote or comment. A mark can be set aside without being
pinned, so it earns its own table rather than a flag on `note_marks`.

**Composite foreign keys, not single ones.** `(note_id, user_id)` points at
`notes(id, user_id)` and `(highlight_id, user_id)` at `item_highlights(id,
user_id)`, so a cross-tenant link is a foreign-key violation rather than a bug a
test has to catch (docs/data-model.md §8). Both cascade: a deleted note or a
deleted mark must not leave a dangling aside row.

None of these tables references `item_versions`, so the retention registry
(`docs/extension-seams.md` §2 item 4) does not list it.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import index_exists, table_exists

revision = "000000000014"
down_revision = "000000000013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    if not table_exists(conn, "note_aside_marks"):
        op.create_table(
            "note_aside_marks",
            sa.Column("note_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("highlight_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
            sa.ForeignKeyConstraint(
                ["note_id", "user_id"],
                ["notes.id", "notes.user_id"],
                name="note_aside_marks_note_id_user_fkey",
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["highlight_id", "user_id"],
                ["item_highlights.id", "item_highlights.user_id"],
                name="note_aside_marks_highlight_id_user_fkey",
                ondelete="CASCADE",
            ),
            sa.PrimaryKeyConstraint("note_id", "highlight_id", name="note_aside_marks_pkey"),
        )

    if not index_exists(conn, "note_aside_marks_highlight_idx"):
        op.create_index("note_aside_marks_highlight_idx", "note_aside_marks", ["highlight_id"])


def downgrade() -> None:
    op.drop_index("note_aside_marks_highlight_idx", table_name="note_aside_marks")
    op.drop_table("note_aside_marks")
