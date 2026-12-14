"""Exact origins: where a clipping came from, and which version a keep cites (slice E).

`item_highlights` gains the edition its mark was made in (verified against
actual inclusion at capture; NULL stays honestly unattributed) plus a
snapshot of title/url/source-name at capture, so a kept excerpt still
names its origin after the underlying version is gone.

`note_sources` gains the exact `item_version_id` it cited at keep time,
backfilled to the latest version by revision (the version the old read
would have shown). A later fetch appends a new version; the keep keeps
citing the one it cited. `note_sources` joins the retention registry
because it now references `item_versions` (see core/retention.py).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "000000000037"
down_revision = "000000000036"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("item_highlights", sa.Column("origin_edition_id", sa.Uuid(), nullable=True))
    op.add_column("item_highlights", sa.Column("origin_title", sa.Text(), nullable=True))
    op.add_column("item_highlights", sa.Column("origin_url", sa.Text(), nullable=True))
    op.add_column("item_highlights", sa.Column("origin_source_name", sa.Text(), nullable=True))
    # Single-column FK deliberately: a composite (origin_edition_id, user_id)
    # ON DELETE SET NULL would also null the NOT NULL user_id. The pair is
    # proven at capture by the writer's inclusion query instead.
    op.create_foreign_key(
        "item_highlights_origin_edition_id_fkey",
        "item_highlights",
        "editions",
        ["origin_edition_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.add_column("note_sources", sa.Column("item_version_id", sa.Uuid(), nullable=True))
    op.execute(
        "UPDATE note_sources s SET item_version_id = v.id FROM ("
        " SELECT DISTINCT ON (item_id, user_id) item_id, user_id, id FROM item_versions"
        " ORDER BY item_id, user_id, revision DESC"
        ") v WHERE v.item_id = s.item_id AND v.user_id = s.user_id"
    )
    op.create_foreign_key(
        "note_sources_item_version_id_user_fkey",
        "note_sources",
        "item_versions",
        ["item_version_id", "user_id"],
        ["id", "user_id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint("note_sources_item_version_id_user_fkey", "note_sources", type_="foreignkey")
    op.drop_column("note_sources", "item_version_id")
    op.drop_constraint(
        "item_highlights_origin_edition_id_fkey", "item_highlights", type_="foreignkey"
    )
    op.drop_column("item_highlights", "origin_source_name")
    op.drop_column("item_highlights", "origin_url")
    op.drop_column("item_highlights", "origin_title")
    op.drop_column("item_highlights", "origin_edition_id")
