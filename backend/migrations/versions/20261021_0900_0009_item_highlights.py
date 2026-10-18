"""a mark in the margin is the reader's, not the instance's (ADR-0014).

A highlight is anchored to one body block and a character range inside it, so a
split story cannot shift it, and it carries the quoted text so a re-render cannot
lose it.

`ON DELETE RESTRICT` on `item_versions` is deliberate: the table is in the
retention registry, so a marked version is never pruned. That is the whole point
of a mark — it is the reader's, and the registry's two tests fail loudly if a
future table like this one is added without saying so.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import constraint_exists, index_exists, table_exists

revision = "000000000009"
down_revision = "000000000008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    if table_exists(conn, "item_highlights"):
        return

    op.create_table(
        "item_highlights",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("item_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("block_index", sa.Integer(), nullable=False),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column("colour", sa.Text(), nullable=False, server_default="amber"),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="item_highlights_user_id_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["item_version_id"],
            ["item_versions.id"],
            name="item_highlights_item_version_id_fkey",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="item_highlights_pkey"),
    )

    if not index_exists(conn, "item_highlights_once_idx"):
        op.create_index(
            "item_highlights_once_idx",
            "item_highlights",
            ["user_id", "item_version_id", "block_index", "start_offset", "end_offset"],
            unique=True,
        )
    if not index_exists(conn, "item_highlights_version_idx"):
        op.create_index(
            "item_highlights_version_idx",
            "item_highlights",
            ["item_version_id", "block_index"],
        )

    for name, expression in (
        ("item_highlights_range_ordered", "end_offset > start_offset"),
        ("item_highlights_block_non_negative", "block_index >= 0"),
        ("item_highlights_start_non_negative", "start_offset >= 0"),
        ("item_highlights_colour_known", "colour IN ('amber', 'sky', 'rose', 'sage')"),
    ):
        if not constraint_exists(conn, name):
            op.create_check_constraint(name, "item_highlights", expression)


def downgrade() -> None:
    op.drop_table("item_highlights")
