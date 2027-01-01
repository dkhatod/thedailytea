from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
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

item_reads = Table(
    "item_reads",
    Base,
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("edition_id", UUID(as_uuid=True), nullable=False),
    Column("item_id", UUID(as_uuid=True), nullable=False),
    Column("read_at", DateTime(timezone=True)),
    Column("seen_at", DateTime(timezone=True)),
    Column("passed_at", DateTime(timezone=True)),
    Column("depth_bp", SmallInteger, nullable=False, server_default=text("0")),
    Column("dismissed_at", DateTime(timezone=True)),
    PrimaryKeyConstraint("user_id", "edition_id", "item_id", name="item_reads_pkey"),
    ForeignKeyConstraint(
        ["edition_id", "user_id"],
        ["editions.id", "editions.user_id"],
        name="item_reads_edition_id_user_fkey",
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["item_id", "user_id"],
        ["items.id", "items.user_id"],
        name="item_reads_item_id_user_fkey",
        ondelete="CASCADE",
    ),
    CheckConstraint(
        "read_at IS NOT NULL OR seen_at IS NOT NULL OR passed_at IS NOT NULL "
        "OR dismissed_at IS NOT NULL",
        name="item_reads_act_check",
    ),
    CheckConstraint("depth_bp >= 0 AND depth_bp <= 10000", name="item_reads_depth_check"),
    CheckConstraint("depth_bp = 0 OR read_at IS NOT NULL", name="item_reads_depth_open"),
)

read_clearings = Table(
    "read_clearings",
    Base,
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("scope_key", Text, nullable=False),
    Column("generation", BigInteger(), nullable=False, server_default=text("0")),
    Column("cleared_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("user_id", "scope_key", name="read_clearings_pkey"),
    ForeignKeyConstraint(
        ["user_id"], ["users.id"], name="read_clearings_user_id_fkey", ondelete="CASCADE"
    ),
    CheckConstraint("generation >= 0", name="read_clearings_generation_nonnegative"),
)

item_highlights = Table(
    "item_highlights",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("item_version_id", UUID(as_uuid=True), nullable=False),
    Column("block_index", Integer, nullable=False),
    Column("start_offset", Integer, nullable=False),
    Column("end_offset", Integer, nullable=False),
    Column("quote", Text, nullable=False),
    Column("colour", Text, nullable=False, server_default=text("'amber'")),
    Column("note", Text),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("origin_edition_id", UUID(as_uuid=True)),
    Column("origin_title", Text),
    Column("origin_url", Text),
    Column("origin_source_name", Text),
    PrimaryKeyConstraint("id", name="item_highlights_pkey"),
    UniqueConstraint("id", "user_id", name="item_highlights_id_user_id_key"),
    UniqueConstraint(
        "user_id",
        "item_version_id",
        "block_index",
        "start_offset",
        "end_offset",
        name="item_highlights_once_uq",
    ),
    ForeignKeyConstraint(
        ["user_id"], ["users.id"], name="item_highlights_user_id_fkey", ondelete="CASCADE"
    ),
    ForeignKeyConstraint(
        ["item_version_id", "user_id"],
        ["item_versions.id", "item_versions.user_id"],
        name="item_highlights_item_version_id_user_fkey",
        ondelete="RESTRICT",
    ),
    ForeignKeyConstraint(
        ["origin_edition_id", "user_id"],
        ["editions.id", "editions.user_id"],
        name="item_highlights_origin_edition_id_user_fkey",
        ondelete="SET NULL (origin_edition_id)",
    ),
    CheckConstraint("block_index >= 0", name="item_highlights_block_non_negative"),
    CheckConstraint("start_offset >= 0", name="item_highlights_start_non_negative"),
    CheckConstraint("end_offset > start_offset", name="item_highlights_range_ordered"),
    CheckConstraint(
        "colour IN ('amber', 'sky', 'rose', 'sage')", name="item_highlights_colour_known"
    ),
)

notes = Table(
    "notes",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("title", Text, nullable=False),
    Column("body", Text, nullable=False, server_default=text("''")),
    Column("properties", JSONB, nullable=False, server_default=text("'[]'::jsonb")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("id", name="notes_pkey"),
    UniqueConstraint("id", "user_id", name="notes_id_user_id_key"),
    UniqueConstraint("user_id", "title", name="notes_user_id_title_key"),
    ForeignKeyConstraint(["user_id"], ["users.id"], name="notes_user_id_fkey", ondelete="CASCADE"),
    CheckConstraint("title <> ''", name="notes_title_present"),
    CheckConstraint("jsonb_typeof(properties) = 'array'", name="notes_properties_array"),
)

note_marks = Table(
    "note_marks",
    Base,
    Column("note_id", UUID(as_uuid=True), nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("highlight_id", UUID(as_uuid=True), nullable=False),
    Column("position", Integer, nullable=False, server_default=text("0")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("note_id", "highlight_id", name="note_marks_pkey"),
    ForeignKeyConstraint(
        ["note_id", "user_id"],
        ["notes.id", "notes.user_id"],
        name="note_marks_note_id_user_fkey",
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["highlight_id", "user_id"],
        ["item_highlights.id", "item_highlights.user_id"],
        name="note_marks_highlight_id_user_fkey",
        ondelete="CASCADE",
    ),
    CheckConstraint("position >= 0", name="note_marks_position_non_negative"),
)

note_sources = Table(
    "note_sources",
    Base,
    Column("note_id", UUID(as_uuid=True), nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("item_id", UUID(as_uuid=True), nullable=False),
    Column("item_version_id", UUID(as_uuid=True), nullable=False),
    Column("position", Integer, nullable=False, server_default=text("0")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("note_id", "item_id", name="note_sources_pkey"),
    ForeignKeyConstraint(
        ["note_id", "user_id"],
        ["notes.id", "notes.user_id"],
        name="note_sources_note_id_user_fkey",
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["item_id", "user_id"],
        ["items.id", "items.user_id"],
        name="note_sources_item_id_user_fkey",
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["item_version_id", "user_id"],
        ["item_versions.id", "item_versions.user_id"],
        name="note_sources_item_version_id_user_fkey",
        ondelete="RESTRICT",
    ),
    CheckConstraint("position >= 0", name="note_sources_position_non_negative"),
)

note_aside_marks = Table(
    "note_aside_marks",
    Base,
    Column("note_id", UUID(as_uuid=True), nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("highlight_id", UUID(as_uuid=True), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("note_id", "highlight_id", name="note_aside_marks_pkey"),
    ForeignKeyConstraint(
        ["note_id", "user_id"],
        ["notes.id", "notes.user_id"],
        name="note_aside_marks_note_id_user_fkey",
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["highlight_id", "user_id"],
        ["item_highlights.id", "item_highlights.user_id"],
        name="note_aside_marks_highlight_id_user_fkey",
        ondelete="CASCADE",
    ),
)


Index("item_reads_edition_idx", item_reads.c.user_id, item_reads.c.edition_id)
Index("item_reads_item_idx", item_reads.c.user_id, item_reads.c.item_id)
Index("item_reads_edition_rev_idx", item_reads.c.edition_id, item_reads.c.user_id)
Index("item_reads_item_rev_idx", item_reads.c.item_id, item_reads.c.user_id)
Index(
    "item_highlights_version_idx", item_highlights.c.item_version_id, item_highlights.c.block_index
)
Index(
    "item_highlights_origin_idx",
    item_highlights.c.origin_edition_id,
    item_highlights.c.user_id,
    postgresql_where=text("origin_edition_id IS NOT NULL"),
)
Index("note_marks_highlight_user_idx", note_marks.c.highlight_id, note_marks.c.user_id)
Index("note_sources_item_user_idx", note_sources.c.item_id, note_sources.c.user_id)
Index("note_sources_item_version_user_idx", note_sources.c.item_version_id, note_sources.c.user_id)
Index(
    "note_aside_marks_highlight_user_idx",
    note_aside_marks.c.highlight_id,
    note_aside_marks.c.user_id,
)
