"""SQLAlchemy Core table definitions for edition composition.

**Source of truth is `docs/schema.md` + the Alembic migrations.** These mirror
the columns the app reads and writes; constraints, indexes and defaults live in
the migrations. `alembic/env.py` imports `Base` so `revision --autogenerate`
diffs against this metadata. Only the tables the edition engine and its API
touch are defined: the rest stay in `text()` SQL until they need expressions.
"""

from __future__ import annotations

from sqlalchemy import (
    UUID,
    BigInteger,
    Column,
    Date,
    DateTime,
    Integer,
    MetaData,
    SmallInteger,
    Table,
    Text,
)
from sqlalchemy import (
    text as sa_text,
)
from sqlalchemy.dialects.postgresql import JSONB

# A single metadata object: `Base.metadata` is what alembic/env.py imports.
Base = MetaData()

users = Table(
    "users",
    Base,
    Column("id", UUID(), primary_key=True),
    Column("username", Text),
    Column("timezone", Text),
    Column("role", Text),
    Column("password_hash", Text),
    Column("onboarded_at", DateTime(timezone=True)),
    Column("reads_generation", BigInteger(), nullable=False),
)

editions = Table(
    "editions",
    Base,
    Column("id", UUID(), primary_key=True, server_default=sa_text("gen_random_uuid()")),
    Column("profile_id", UUID(), nullable=False),
    Column("number", Integer(), nullable=False),
    Column("local_date", Date(), nullable=False),
    Column("composed_at", DateTime(timezone=True), nullable=False),
    Column("trigger", Text(), nullable=False),
    Column("status", Text(), nullable=False),
    Column("frozen_layout", JSONB(), nullable=False),
    Column("frozen_sources", JSONB(), nullable=False),
    Column("composer_version", Text(), nullable=False),
    Column("cut_window_count", Integer(), nullable=False),
    Column("cut_seen_count", Integer(), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("user_id", UUID(), nullable=False),
    # Schema 3 (ADR-0013): the page the edition was composed onto. Nullable
    # because editions composed before schema 3 have no placement.
    Column("page_count", Integer()),
    Column("geometry", JSONB()),
    Column("type_spec", JSONB()),
    Column("layout_schema", SmallInteger(), nullable=False),
    # The quiet sections' one-line notes, with the page and row the composer
    # charged (ADR-0047). Nullable: an edition composed before the column has
    # none, and a paper whose sections all printed has none either.
    Column("notes", JSONB()),
    Column("composer_plan", JSONB()),  # the intent plan beside the layout (ADR-0082)
    Column("composer_reasons", JSONB()),  # why that engine composed it
)

edition_items = Table(
    "edition_items",
    Base,
    Column("id", BigInteger(), primary_key=True),
    Column("edition_id", UUID(), nullable=False),
    Column("section_key", Text(), nullable=False),
    Column("position", Integer(), nullable=False),
    Column("item_version_id", UUID(), nullable=False),
    Column("display", JSONB(), nullable=False),
    Column("reasons", JSONB(), nullable=False),
    Column("user_id", UUID(), nullable=False),
    # Schema 3 placement: the cell in the page grid, the block that placed it,
    # its role, its part of a split, and the jump pointers in both directions.
    # All nullable so pre-schema-3 rows stay valid; a CHECK makes them
    # all-or-nothing.
    Column("page", Text()),
    Column("row", SmallInteger()),
    Column("col", SmallInteger()),
    Column("col_span", SmallInteger()),
    Column("row_span", SmallInteger()),
    Column("block_key", Text()),
    Column("role", Text()),
    Column("part", SmallInteger()),
    Column("parts", SmallInteger()),
    # The body blocks this row prints: a split story is one row per part, and
    # each row names its own text range (inclusive). Nullable, like the rest of
    # the placement, for rows composed before splitting existed.
    Column("block_start", SmallInteger()),
    Column("block_end", SmallInteger()),
    Column("continues_on_page", Text()),
    Column("continued_from_page", Text()),
    Column("lines", Integer()),
)

edition_cuts = Table(
    "edition_cuts",
    Base,
    Column("id", BigInteger(), primary_key=True),
    Column("edition_id", UUID(), nullable=False),
    Column("section_key", Text(), nullable=False),
    Column("item_version_id", UUID()),
    Column("source_id", UUID()),
    Column("title_snapshot", Text()),
    Column("url_snapshot", Text()),
    Column("reasons", JSONB(), nullable=False),
    Column("user_id", UUID(), nullable=False),
)

profile_item_seen = Table(
    "profile_item_seen",
    Base,
    Column("profile_id", UUID(), primary_key=True),
    Column("item_id", UUID(), primary_key=True),
    Column("first_edition_id", UUID()),
    Column("first_seen_at", DateTime(timezone=True), nullable=False),
    Column("user_id", UUID(), nullable=False),
    Column("canonical_url", Text()),
    Column("canonical_url_version", SmallInteger()),
)
