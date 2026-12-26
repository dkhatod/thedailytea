"""Baseline tables for paper sections, source routes and routing graphs."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pgsql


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
        sa.Column("custom", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("intent", pgsql.JSONB()),
        sa.Column("capabilities", pgsql.JSONB()),
        sa.Column("required_capabilities", pgsql.JSONB()),
        sa.Column("priority", sa.SmallInteger()),
        sa.Column("cap", sa.SmallInteger()),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("paper_id", "section_key", name="paper_sections_pkey"),
        sa.CheckConstraint("position IS NULL OR position >= 0", name="paper_sections_position_ok"),
        sa.CheckConstraint("room IN ('less', 'usual', 'more')", name="paper_sections_room_known"),
        sa.CheckConstraint("cap IS NULL OR cap >= 1", name="paper_sections_cap_ok"),
        sa.CheckConstraint("priority BETWEEN 0 AND 99", name="paper_sections_priority_ok"),
        sa.CheckConstraint(
            "parent_section_key IS NULL OR parent_section_key <> section_key",
            name="paper_sections_parent_not_self",
        ),
        sa.CheckConstraint(
            "custom = false OR name IS NOT NULL", name="paper_sections_custom_named"
        ),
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
    op.create_table(
        "paper_source_routes",
        sa.Column("paper_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("source_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("section_key", sa.Text(), nullable=False, primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("relation", sa.Text(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint(
            "paper_id", "source_id", "section_key", name="paper_source_routes_pkey"
        ),
        sa.ForeignKeyConstraint(
            ["paper_id", "user_id"],
            ["papers.id", "papers.user_id"],
            name="paper_source_routes_paper_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["paper_id", "source_id"],
            ["paper_sources.paper_id", "paper_sources.source_id"],
            name="paper_source_routes_paper_id_source_id_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "relation IN ('also', 'never')", name="paper_source_routes_relation_known"
        ),
    )
    op.create_table(
        "paper_section_graphs",
        sa.Column("paper_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("graph", pgsql.JSONB(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("paper_id", name="paper_section_graphs_pkey"),
        sa.ForeignKeyConstraint(
            ["paper_id", "user_id"],
            ["papers.id", "papers.user_id"],
            name="paper_section_graphs_paper_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(graph) = 'object'", name="paper_section_graphs_graph_check"
        ),
    )
