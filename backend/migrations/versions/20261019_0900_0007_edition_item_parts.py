"""a split story is several rows (ADR-0013, TASK-DK0019).

`UNIQUE (edition_id, item_version_id)` said one row per item, which is the same
thing as saying a story can never continue. The design says the row is the
placement, so a story that runs onto a second page is two rows, and the key has
to include the part number.

This migration also gives each row its own text range. A part that cannot say
which blocks it prints is a row the renderer cannot draw, and re-splitting at
render time would un-freeze the edition.

Everything stays nullable: editions composed before this migration are whole
placements, and a check that demanded a block range from them would fail the
upgrade on somebody's instance.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from migrations._guards import column_exists, constraint_exists, index_exists

revision = "000000000007"
down_revision = "000000000006"
branch_labels = None
depends_on = None

_OLD_UNIQUE = "edition_items_edition_id_item_version_id_key"
_UNPLACED_ONCE = "edition_items_unplaced_once_idx"
_PART_ONCE = "edition_items_part_once_idx"


def upgrade() -> None:
    conn = op.get_bind()

    for name, column in (
        ("block_start", sa.SmallInteger()),
        ("block_end", sa.SmallInteger()),
    ):
        if not column_exists(conn, "edition_items", name):
            op.add_column("edition_items", sa.Column(name, column, nullable=True))

    # Both ends of the range, or neither. An inclusive `block_end` keeps the
    # stored range readable in a `SELECT` without arithmetic.
    if not constraint_exists(conn, "edition_items_block_range"):
        op.create_check_constraint(
            "edition_items_block_range",
            "edition_items",
            "block_start IS NULL OR block_end IS NULL"
            " OR (block_start >= 0 AND block_end >= block_start)",
        )

    # A story in more than one part must name the text of each part. A whole
    # placement may leave it out, because before this migration none had it.
    if not constraint_exists(conn, "edition_items_split_has_range"):
        op.create_check_constraint(
            "edition_items_split_has_range",
            "edition_items",
            "parts IS NULL OR parts = 1 OR (block_start IS NOT NULL AND block_end IS NOT NULL)",
        )

    # Two partial unique indexes rather than one wider key. A row with no part
    # is a whole placement, and it must still appear once per edition; a row
    # with a part is one piece of a story, and it must appear once per part.
    # A single nullable key would let the unplaced rows repeat, because SQL
    # treats NULLs as distinct.
    if constraint_exists(conn, _OLD_UNIQUE):
        op.drop_constraint(_OLD_UNIQUE, "edition_items", type_="unique")
    if not index_exists(conn, _UNPLACED_ONCE):
        op.create_index(
            _UNPLACED_ONCE,
            "edition_items",
            ["edition_id", "item_version_id"],
            unique=True,
            postgresql_where=sa.text("part IS NULL"),
        )
    if not index_exists(conn, _PART_ONCE):
        op.create_index(
            _PART_ONCE,
            "edition_items",
            ["edition_id", "item_version_id", "part"],
            unique=True,
            postgresql_where=sa.text("part IS NOT NULL"),
        )


def downgrade() -> None:
    conn = op.get_bind()
    for index in (_PART_ONCE, _UNPLACED_ONCE):
        if index_exists(conn, index):
            op.drop_index(index, table_name="edition_items")
    if not constraint_exists(conn, _OLD_UNIQUE):
        op.create_unique_constraint(_OLD_UNIQUE, "edition_items", ["edition_id", "item_version_id"])
    for name in ("edition_items_split_has_range", "edition_items_block_range"):
        if constraint_exists(conn, name):
            op.drop_constraint(name, "edition_items", type_="check")
    for name in ("block_end", "block_start"):
        if column_exists(conn, "edition_items", name):
            op.drop_column("edition_items", name)
