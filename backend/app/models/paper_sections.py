"""Paper-owned sections, source routes and routing graphs (docs/paper-sections.md).

Kept beside the papers and paper_sources tables so the section model stays one module:
paper_sections holds style-desk choices and paper-owned custom sections, paper_source_routes
holds Also/Never relations (Home is paper_sources.section_key), and paper_section_graphs
holds one optional routing graph per paper. Every row is pinned to its paper and user.
"""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKeyConstraint,
    Index,
    PrimaryKeyConstraint,
    SmallInteger,
    Table,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.models import Base

paper_sections = Table(
    "paper_sections",
    Base,
    Column("paper_id", UUID(as_uuid=True), nullable=False),
    Column("section_key", Text, nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("room", Text, nullable=False, server_default=text("'usual'")),
    Column("hidden", Boolean, nullable=False, server_default=text("false")),
    Column("position", SmallInteger),
    Column("name", Text),
    Column("parent_section_key", Text),
    Column("cloth", Text),
    Column("custom", Boolean, nullable=False, server_default=text("false")),
    Column("intent", JSONB),
    Column("capabilities", JSONB),
    Column("required_capabilities", JSONB),
    Column("priority", SmallInteger),
    Column("cap", SmallInteger),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("paper_id", "section_key", name="paper_sections_pkey"),
    ForeignKeyConstraint(
        ["paper_id", "user_id"],
        ["papers.id", "papers.user_id"],
        name="paper_sections_paper_id_user_fkey",
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["paper_id", "parent_section_key"],
        ["paper_sections.paper_id", "paper_sections.section_key"],
        name="paper_sections_parent_fkey",
        ondelete="SET NULL (parent_section_key)",
        deferrable=True,
        initially="DEFERRED",
    ),
    CheckConstraint("room IN ('less', 'usual', 'more')", name="paper_sections_room_known"),
    CheckConstraint("position IS NULL OR position >= 0", name="paper_sections_position_ok"),
    CheckConstraint("cap IS NULL OR cap >= 1", name="paper_sections_cap_ok"),
    CheckConstraint("priority BETWEEN 0 AND 99", name="paper_sections_priority_ok"),
    CheckConstraint(
        "parent_section_key IS NULL OR parent_section_key <> section_key",
        name="paper_sections_parent_not_self",
    ),
    CheckConstraint("custom = false OR name IS NOT NULL", name="paper_sections_custom_named"),
)

paper_source_routes = Table(
    "paper_source_routes",
    Base,
    Column("paper_id", UUID(as_uuid=True), nullable=False),
    Column("source_id", UUID(as_uuid=True), nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("section_key", Text, nullable=False),
    Column("relation", Text, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("paper_id", "source_id", "section_key", name="paper_source_routes_pkey"),
    ForeignKeyConstraint(
        ["paper_id", "user_id"],
        ["papers.id", "papers.user_id"],
        name="paper_source_routes_paper_id_user_fkey",
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["paper_id", "source_id"],
        ["paper_sources.paper_id", "paper_sources.source_id"],
        name="paper_source_routes_paper_id_source_id_fkey",
        ondelete="CASCADE",
    ),
    CheckConstraint("relation IN ('also', 'never')", name="paper_source_routes_relation_known"),
)

paper_section_graphs = Table(
    "paper_section_graphs",
    Base,
    Column("paper_id", UUID(as_uuid=True), nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("graph", JSONB, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("paper_id", name="paper_section_graphs_pkey"),
    ForeignKeyConstraint(
        ["paper_id", "user_id"],
        ["papers.id", "papers.user_id"],
        name="paper_section_graphs_paper_id_user_fkey",
        ondelete="CASCADE",
    ),
    CheckConstraint("jsonb_typeof(graph) = 'object'", name="paper_section_graphs_graph_check"),
)

Index("paper_sections_paper_user_idx", paper_sections.c.paper_id, paper_sections.c.user_id)
Index(
    "paper_source_routes_paper_user_idx",
    paper_source_routes.c.paper_id,
    paper_source_routes.c.user_id,
)
