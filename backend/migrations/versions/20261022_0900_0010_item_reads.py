"""what of today's paper the reader has read (ADR-0014, reader-rebuild-design.md Persistence).

Read state is about *this paper*: keyed by (user, edition, item). It references
items and editions, never `item_versions`, so it is deliberately absent from the
retention registry — it must not stop retention from pruning text, and it dies
with the edition.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import index_exists, table_exists

revision = "000000000010"
down_revision = "000000000009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    if table_exists(conn, "item_reads"):
        return

    op.create_table(
        "item_reads",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("edition_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "read_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="item_reads_user_id_fkey", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["edition_id"],
            ["editions.id"],
            name="item_reads_edition_id_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"], ["items.id"], name="item_reads_item_id_fkey", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "edition_id", "item_id", name="item_reads_pkey"),
    )

    if not index_exists(conn, "item_reads_edition_idx"):
        op.create_index("item_reads_edition_idx", "item_reads", ["user_id", "edition_id"])


def downgrade() -> None:
    op.drop_table("item_reads")
