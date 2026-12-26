from __future__ import annotations

import sqlalchemy as sa
from alembic import op


def upgrade() -> None:
    op.create_table(
        "paper_sections",
        sa.Column("paper_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("section_key", sa.Text(), nullable=False, primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("room", sa.Text(), server_default=sa.text("'usual'"), nullable=False),
        sa.Column("hidden", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("position", sa.SmallInteger()),
        sa.Column("name", sa.Text()),
        sa.Column("parent_section_key", sa.Text()),
        sa.Column("cloth", sa.Text()),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("paper_id", "section_key", name="paper_sections_pkey"),
        sa.CheckConstraint("position IS NULL OR position >= 0", name="paper_sections_position_ok"),
        sa.CheckConstraint("room IN ('less', 'usual', 'more')", name="paper_sections_room_known"),
        sa.ForeignKeyConstraint(
            ["paper_id", "user_id"],
            ["papers.id", "papers.user_id"],
            name="paper_sections_paper_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["paper_id", "parent_section_key"],
            ["paper_sections.paper_id", "paper_sections.section_key"],
            name="paper_sections_parent_fkey",
            ondelete="SET NULL (parent_section_key)",
            deferrable=True,
            initially="DEFERRED",
        ),
    )
