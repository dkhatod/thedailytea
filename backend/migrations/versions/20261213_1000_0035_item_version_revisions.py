"""Observation order for item versions: revision + delivering run (slice B).

`item_versions` gains `revision` (1..n per item, assigned under the item-row
lock at store time) and `source_run_id` (the run that delivered the version,
NULL for rows written before this migration by paths that carry no run).

"Latest version" was derived by `fetched_at DESC, id DESC` — a timestamp
that ties within a batch and a random uuid as tie-break. Revision is the
explicit order every latest-read now uses. Backfill preserves the old
derivation exactly: ROW_NUMBER over the same ordering. No compatibility
view or dual-read is kept (this repository has no legacy installs to carry).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "000000000035"
down_revision = "000000000034"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("item_versions", sa.Column("revision", sa.BigInteger(), nullable=True))
    op.add_column("item_versions", sa.Column("source_run_id", sa.BigInteger(), nullable=True))
    op.execute(
        "UPDATE item_versions v SET revision = sub.rn FROM ("
        " SELECT id, ROW_NUMBER() OVER (PARTITION BY item_id ORDER BY fetched_at, id) AS rn"
        " FROM item_versions"
        ") sub WHERE sub.id = v.id"
    )
    op.alter_column("item_versions", "revision", nullable=False)
    op.create_unique_constraint(
        "item_versions_item_revision_uq", "item_versions", ["item_id", "revision"]
    )
    op.create_index("source_runs_id_user_uq", "source_runs", ["id", "user_id"], unique=True)
    op.create_foreign_key(
        "item_versions_source_run_id_user_fkey",
        "item_versions",
        "source_runs",
        ["source_run_id", "user_id"],
        ["id", "user_id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("item_versions_source_run_id_user_fkey", "item_versions", type_="foreignkey")
    op.drop_index("source_runs_id_user_uq", table_name="source_runs")
    op.drop_constraint("item_versions_item_revision_uq", "item_versions", type_="unique")
    op.drop_column("item_versions", "source_run_id")
    op.drop_column("item_versions", "revision")
