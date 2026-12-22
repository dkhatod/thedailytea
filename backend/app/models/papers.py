from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Computed,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    PrimaryKeyConstraint,
    SmallInteger,
    Table,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.models import Base

papers = Table(
    "papers",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("name", Text, nullable=False),
    Column("schedule", JSONB, nullable=False),
    Column("next_compose_at", DateTime(timezone=True)),
    Column(
        "schedule_schema",
        Integer,
        Computed("((schedule ->> 'schema')::integer)", persisted=True),
        nullable=False,
    ),
    Column("archived_at", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("id", name="papers_pkey"),
    UniqueConstraint("id", "user_id", name="papers_id_user_id_key"),
    ForeignKeyConstraint(
        ["user_id"], ["users.id"], name="papers_user_id_fkey", ondelete="RESTRICT"
    ),
    CheckConstraint("jsonb_typeof(schedule) = 'object'", name="papers_schedule_check"),
)

paper_sources = Table(
    "paper_sources",
    Base,
    Column("paper_id", UUID(as_uuid=True), nullable=False),
    Column("source_id", UUID(as_uuid=True), nullable=False),
    Column("alias", Text, nullable=False),
    Column("priority", SmallInteger, nullable=False, server_default=text("3")),
    Column("muted", Boolean, nullable=False, server_default=text("false")),
    Column("section_key", Text),
    Column("treatment", Text),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    PrimaryKeyConstraint("paper_id", "source_id", name="paper_sources_pkey"),
    UniqueConstraint("paper_id", "alias", name="paper_sources_paper_id_alias_key"),
    ForeignKeyConstraint(
        ["paper_id", "user_id"],
        ["papers.id", "papers.user_id"],
        name="paper_sources_paper_id_user_fkey",
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["source_id", "user_id"],
        ["sources.id", "sources.user_id"],
        name="paper_sources_source_id_user_fkey",
        ondelete="RESTRICT",
    ),
    CheckConstraint("alias ~ '^[a-z0-9][a-z0-9-]{0,31}$'", name="paper_sources_alias_format"),
    CheckConstraint("priority BETWEEN 1 AND 5", name="paper_sources_priority_check"),
    CheckConstraint(
        "treatment IS NULL OR treatment IN ('always_feature', 'list_only')",
        name="paper_sources_treatment_check",
    ),
)

paper_sections = Table(
    "paper_sections",
    Base,
    Column("paper_id", UUID(as_uuid=True), nullable=False),
    Column("section_key", Text, nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("room", Text, nullable=False, server_default=text("'usual'")),
    Column("hidden", Boolean, nullable=False, server_default=text("false")),
    Column("position", SmallInteger),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("paper_id", "section_key", name="paper_sections_pkey"),
    ForeignKeyConstraint(
        ["paper_id", "user_id"],
        ["papers.id", "papers.user_id"],
        name="paper_sections_paper_id_user_fkey",
        ondelete="CASCADE",
    ),
    CheckConstraint("room IN ('less', 'usual', 'more')", name="paper_sections_room_known"),
    CheckConstraint("position IS NULL OR position >= 0", name="paper_sections_position_ok"),
)


Index("papers_user_id_idx", papers.c.user_id)
Index(
    "papers_due_idx",
    papers.c.next_compose_at,
    postgresql_where=text("archived_at IS NULL AND next_compose_at IS NOT NULL"),
)
Index("paper_sources_paper_user_idx", paper_sources.c.paper_id, paper_sources.c.user_id)
Index("paper_sources_source_user_idx", paper_sources.c.source_id, paper_sources.c.user_id)
Index("paper_sections_paper_user_idx", paper_sections.c.paper_id, paper_sections.c.user_id)
