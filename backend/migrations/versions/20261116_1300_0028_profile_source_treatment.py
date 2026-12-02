"""A paper's treatment for one source, and the Library's indexes (plan §8.0).

The owner chose the reader's words in settings v3: a source is `Always feature`,
`Paper decides` (the default) or `List only`. As with a source's desk
(ADR-0092 amendment, revision 0021) the choice belongs to the *paper*: the same
source can be featured in one paper and listed in another, and deleting the
paper's link deletes the choice with it.

- `profile_sources.treatment` is nullable text with a CHECK over the two stated
  values; `NULL` is `Paper decides` and is the state of every existing row, so
  the column is additive and nothing reads differently after this revision.
- `sources_user_name_idx` orders the Library page (`lower(name), id` per reader)
  so a keyset page is an index scan, not a sort of every source.
- `items_source_created_idx` answers "did this source produce anything in the
  last 90 days" (`quiet`) and "when did it last produce" in one index probe.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from migrations._guards import column_exists, constraint_exists, index_exists

revision = "000000000028"
down_revision = "000000000027"
branch_labels = None
depends_on = None

_TREATMENT_CHECK = "profile_sources_treatment_check"


def upgrade() -> None:
    conn = op.get_bind()

    if not column_exists(conn, "profile_sources", "treatment"):
        op.add_column("profile_sources", sa.Column("treatment", sa.Text(), nullable=True))
    if not constraint_exists(conn, _TREATMENT_CHECK):
        op.create_check_constraint(
            _TREATMENT_CHECK,
            "profile_sources",
            "treatment IS NULL OR treatment IN ('always_feature', 'list_only')",
        )

    if not index_exists(conn, "sources_user_name_idx"):
        op.create_index(
            "sources_user_name_idx",
            "sources",
            ["user_id", sa.text("lower(name)"), "id"],
        )
    if not index_exists(conn, "items_source_created_idx"):
        op.create_index(
            "items_source_created_idx",
            "items",
            ["source_id", sa.text("created_at DESC")],
        )


def downgrade() -> None:
    conn = op.get_bind()
    if index_exists(conn, "items_source_created_idx"):
        op.drop_index("items_source_created_idx", table_name="items")
    if index_exists(conn, "sources_user_name_idx"):
        op.drop_index("sources_user_name_idx", table_name="sources")
    if constraint_exists(conn, _TREATMENT_CHECK):
        op.drop_constraint(_TREATMENT_CHECK, "profile_sources", type_="check")
    if column_exists(conn, "profile_sources", "treatment"):
        op.drop_column("profile_sources", "treatment")
