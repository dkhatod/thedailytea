"""Drop the superseded fetched-at index on item_versions.

Every latest-version read orders by `revision` since 0035; nothing in the
app orders versions by `fetched_at` any more, so
`item_versions_item_fetched_idx` only taxed writes. The (item_id,
revision) unique index serves the same lookups in the new order.
"""

from __future__ import annotations

from alembic import op

revision = "000000000040"
down_revision = "000000000039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("item_versions_item_fetched_idx", table_name="item_versions")


def downgrade() -> None:
    op.create_index(
        "item_versions_item_fetched_idx",
        "item_versions",
        ["item_id", "fetched_at"],
        postgresql_ops={"fetched_at": "DESC"},
    )
