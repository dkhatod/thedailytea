"""The reader's per-section choices on a paper."""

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
from sqlalchemy.dialects.postgresql import UUID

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
)

Index("paper_sections_paper_user_idx", paper_sections.c.paper_id, paper_sections.c.user_id)
