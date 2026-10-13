"""editions_list_idx: composite index for the editions list query.

GET /v1/profiles/{id}/editions filters on (profile_id, user_id) and
paginates keyset-style on (composed_at DESC, id DESC). Before this index
every page was a seq scan + sort (docs/schema.md).

The DDL is copied from docs/schema.md, the contract file ("Migrations must
match").
"""

from __future__ import annotations

from alembic import op

revision = "000000000005"
down_revision = "000000000004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "editions_list_idx",
        "editions",
        ["profile_id", "user_id", "composed_at", "id"],
        postgresql_using="btree",
        postgresql_ops={"composed_at": "DESC", "id": "DESC"},
    )


def downgrade() -> None:
    op.drop_index("editions_list_idx", table_name="editions")
