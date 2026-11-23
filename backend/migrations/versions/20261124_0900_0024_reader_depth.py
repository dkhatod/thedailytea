"""What the reader did with one printed piece: the widened `item_reads` (ADR-0096 amendment 1 §3).

`item_reads` already keys the right thing — one reader, one edition, one item — so the memory
widens the row that exists instead of adding a table (rule 4: one fact, one home). Four facts join
it, and `read_at` becomes nullable because a page the reader *saw but did not open* now writes a
row: `read_at` keeps its meaning (the reader opened this piece of this edition) and stops being the
only reason a row exists.

The three CHECKs are the invariants the repository would otherwise have to trust:

- `item_reads_act_check`  — no row without an act;
- `item_reads_depth_check` — depth is a share of the piece in basis points;
- `item_reads_depth_open`  — no depth without an open (a finish is derived from depth, and the
  owner's rule needs the open it belongs to).

`item_reads` references items and editions, never `item_versions`, so it stays out of
`RETENTION_REGISTRY`: it dies with the edition rather than pinning text, and depth adds 2 bytes to
a row that already exists. `(user_id, item_id)` is the index the editor's one read walks items by.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from migrations._guards import column_exists, constraint_exists, index_exists

revision = "000000000024"
down_revision = "000000000023"
branch_labels = None
depends_on = None

_ACT_CHECK = "item_reads_act_check"
_DEPTH_CHECK = "item_reads_depth_check"
_DEPTH_OPEN_CHECK = "item_reads_depth_open"
_ITEM_INDEX = "item_reads_item_idx"


def upgrade() -> None:
    conn = op.get_bind()
    # An existing row keeps its meaning: it has `read_at`, no pass, no dismiss, depth 0. The old
    # server default would write a row with no stated act, so it goes with the NOT NULL.
    op.alter_column(
        "item_reads", "read_at", server_default=None, existing_type=sa.DateTime(timezone=True)
    )
    op.alter_column(
        "item_reads", "read_at", nullable=True, existing_type=sa.DateTime(timezone=True)
    )
    if not column_exists(conn, "item_reads", "seen_at"):
        op.add_column("item_reads", sa.Column("seen_at", sa.DateTime(timezone=True), nullable=True))
    if not column_exists(conn, "item_reads", "passed_at"):
        op.add_column(
            "item_reads", sa.Column("passed_at", sa.DateTime(timezone=True), nullable=True)
        )
    if not column_exists(conn, "item_reads", "depth_bp"):
        op.add_column(
            "item_reads",
            sa.Column("depth_bp", sa.SmallInteger(), nullable=False, server_default=sa.text("0")),
        )
    if not column_exists(conn, "item_reads", "dismissed_at"):
        op.add_column(
            "item_reads", sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True)
        )
    if not constraint_exists(conn, _ACT_CHECK):
        op.create_check_constraint(
            _ACT_CHECK,
            "item_reads",
            "read_at IS NOT NULL OR seen_at IS NOT NULL"
            " OR passed_at IS NOT NULL OR dismissed_at IS NOT NULL",
        )
    if not constraint_exists(conn, _DEPTH_CHECK):
        op.create_check_constraint(_DEPTH_CHECK, "item_reads", "depth_bp BETWEEN 0 AND 10000")
    if not constraint_exists(conn, _DEPTH_OPEN_CHECK):
        op.create_check_constraint(
            _DEPTH_OPEN_CHECK, "item_reads", "depth_bp = 0 OR read_at IS NOT NULL"
        )
    if not index_exists(conn, _ITEM_INDEX):
        op.create_index(_ITEM_INDEX, "item_reads", ["user_id", "item_id"])


def downgrade() -> None:
    conn = op.get_bind()
    if index_exists(conn, _ITEM_INDEX):
        op.drop_index(_ITEM_INDEX, table_name="item_reads")
    if constraint_exists(conn, _DEPTH_OPEN_CHECK):
        op.drop_constraint(_DEPTH_OPEN_CHECK, "item_reads", type_="check")
    if constraint_exists(conn, _DEPTH_CHECK):
        op.drop_constraint(_DEPTH_CHECK, "item_reads", type_="check")
    if constraint_exists(conn, _ACT_CHECK):
        op.drop_constraint(_ACT_CHECK, "item_reads", type_="check")
    # A page that was seen but never opened has no `read_at` to restore, and restoring one would
    # invent an open. Such rows go; the ones with an open keep theirs.
    op.execute("DELETE FROM item_reads WHERE read_at IS NULL")
    for column in ("dismissed_at", "depth_bp", "passed_at", "seen_at"):
        if column_exists(conn, "item_reads", column):
            op.drop_column("item_reads", column)
    op.alter_column(
        "item_reads", "read_at", nullable=False, existing_type=sa.DateTime(timezone=True)
    )
    op.alter_column(
        "item_reads",
        "read_at",
        server_default=sa.text("now()"),
        existing_type=sa.DateTime(timezone=True),
    )
