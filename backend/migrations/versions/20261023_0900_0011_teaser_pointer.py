"""a front-page teaser points at the page its story prints on (ADR-0020).

`UNIQUE (edition_id, item_version_id, part)` said an item is one unit, so a
front-page brief and the full story it points at could not both exist. They are
two placements: the brief is part 1 of the `rail` block, the story is part 1 of
the `latest` block. The key therefore includes the block.

Nothing else changes: a story's own parts still cannot repeat, because they
share the block and differ only by `part`.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from migrations._guards import index_exists

revision = "000000000011"
down_revision = "000000000010"
branch_labels = None
depends_on = None

_PART_ONCE = "edition_items_part_once_idx"


def upgrade() -> None:
    conn = op.get_bind()
    if index_exists(conn, _PART_ONCE):
        op.drop_index(_PART_ONCE, table_name="edition_items")
    op.create_index(
        _PART_ONCE,
        "edition_items",
        ["edition_id", "item_version_id", "block_key", "part"],
        unique=True,
        postgresql_where=sa.text("part IS NOT NULL"),
    )


def downgrade() -> None:
    conn = op.get_bind()
    if index_exists(conn, _PART_ONCE):
        op.drop_index(_PART_ONCE, table_name="edition_items")
    op.create_index(
        _PART_ONCE,
        "edition_items",
        ["edition_id", "item_version_id", "part"],
        unique=True,
        postgresql_where=sa.text("part IS NOT NULL"),
    )
