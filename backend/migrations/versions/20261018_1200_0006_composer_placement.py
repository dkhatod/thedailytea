"""composer placement: the edition row is the page (ADR-0013, TASK-DK0016).

Schema 3 moves pagination into the composer. Before this migration an edition
stored *what* was included and the browser decided *where* it sat, so the same
frozen edition could lay out two ways on two screens. After it, the edition
stores the placement itself and the renderer only draws.

Columns on `editions`:

- `page_count` — pages in the paper, frozen at compose time.
- `geometry` — page size and margins the fit was computed against.
- `type_spec` — family, size, leading and column width the fit was computed at.
- `layout_schema` — the schema number of `frozen_layout`, as a **generated**
  column, the same way `profiles.layout_schema` is derived from `layout`. A
  derived column cannot disagree with the JSON it describes, so there is no
  second source of truth to keep in step.

Columns on `edition_items`: the grid cell (`page`, `row`, `col` and the spans),
the block that placed it, its role, its part of a split, the jump pointers in
both directions, and the measured line count.

**Everything is nullable on purpose.** Editions composed before schema 3 have no
placement and must keep rendering the way they always did; a `NOT NULL` here
would either fail the migration or force fabricated coordinates onto history.
The completeness rule is a CHECK: either every placement field is present or
none is. The writer takes care of the rest, and a test holds it.

The DDL is copied from docs/schema.md, the contract file ("Migrations must
match"), which is regenerated from a database at head.
"""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import column_exists, constraint_exists

revision = "000000000006"
down_revision = "000000000005"
branch_labels = None
depends_on = None

_PAGE = r"^[A-Z]{1,2}[0-9]{1,3}$"

_EDITION_COLUMNS: tuple[sa.Column[Any], ...] = (
    sa.Column("page_count", sa.Integer(), nullable=True),
    sa.Column("geometry", postgresql.JSONB(), nullable=True),
    sa.Column("type_spec", postgresql.JSONB(), nullable=True),
    sa.Column(
        "layout_schema",
        sa.Integer(),
        sa.Computed("((frozen_layout ->> 'schema'::text))::integer", persisted=True),
        nullable=True,
    ),
)

_ITEM_COLUMNS: tuple[sa.Column[Any], ...] = (
    sa.Column("page", sa.Text(), nullable=True),
    sa.Column("row", sa.SmallInteger(), nullable=True),
    sa.Column("col", sa.SmallInteger(), nullable=True),
    sa.Column("col_span", sa.SmallInteger(), nullable=True),
    sa.Column("row_span", sa.SmallInteger(), nullable=True),
    sa.Column("block_key", sa.Text(), nullable=True),
    sa.Column("role", sa.Text(), nullable=True),
    sa.Column("part", sa.SmallInteger(), nullable=True),
    sa.Column("parts", sa.SmallInteger(), nullable=True),
    sa.Column("continues_on_page", sa.Text(), nullable=True),
    sa.Column("continued_from_page", sa.Text(), nullable=True),
    sa.Column("lines", sa.Integer(), nullable=True),
)

_CHECKS: tuple[tuple[str, str, str], ...] = (
    (
        "editions",
        "editions_page_count_positive",
        "page_count IS NULL OR page_count >= 1",
    ),
    (
        "editions",
        "editions_geometry_object",
        "geometry IS NULL OR jsonb_typeof(geometry) = 'object'",
    ),
    (
        "editions",
        "editions_type_spec_object",
        "type_spec IS NULL OR jsonb_typeof(type_spec) = 'object'",
    ),
    (
        "edition_items",
        "edition_items_page_format",
        f"page IS NULL OR page ~ '{_PAGE}'",
    ),
    (
        "edition_items",
        "edition_items_page_ref_format",
        f"(continues_on_page IS NULL OR continues_on_page ~ '{_PAGE}')"
        f" AND (continued_from_page IS NULL OR continued_from_page ~ '{_PAGE}')",
    ),
    (
        "edition_items",
        "edition_items_role_known",
        "role IS NULL OR role = ANY (ARRAY['main', 'filler', 'pull_quote'])",
    ),
    (
        "edition_items",
        "edition_items_placement_complete",
        "page IS NULL OR (row IS NOT NULL AND col IS NOT NULL"
        " AND col_span IS NOT NULL AND row_span IS NOT NULL"
        " AND block_key IS NOT NULL AND role IS NOT NULL)",
    ),
    (
        "edition_items",
        "edition_items_grid_bounds",
        "(row IS NULL OR row >= 0) AND (col IS NULL OR col >= 0)"
        " AND (col_span IS NULL OR col_span >= 1)"
        " AND (row_span IS NULL OR row_span >= 1)",
    ),
    (
        "edition_items",
        "edition_items_part_range",
        "part IS NULL OR parts IS NULL"
        " OR (part >= 1 AND parts >= 1 AND part <= parts)",
    ),
    (
        "edition_items",
        "edition_items_lines_non_negative",
        "lines IS NULL OR lines >= 0",
    ),
)


def upgrade() -> None:
    conn = op.get_bind()
    for table, columns in (
        ("editions", _EDITION_COLUMNS),
        ("edition_items", _ITEM_COLUMNS),
    ):
        for column in columns:
            name = column.name
            if name is not None and column_exists(conn, table, name):
                continue
            op.add_column(table, column)
    for table, name, condition in _CHECKS:
        if constraint_exists(conn, name):
            continue
        op.create_check_constraint(name, table, condition)


def downgrade() -> None:
    conn = op.get_bind()
    for table, name, _condition in reversed(_CHECKS):
        if constraint_exists(conn, name):
            op.drop_constraint(name, table, type_="check")
    for table, columns in (
        ("edition_items", _ITEM_COLUMNS),
        ("editions", _EDITION_COLUMNS),
    ):
        for column in reversed(columns):
            name = column.name
            if name is not None and column_exists(conn, table, name):
                op.drop_column(table, name)
