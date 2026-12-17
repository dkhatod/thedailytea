"""Precompressed reader page-plan slices, stored once with the edition (ADR-0196).

The reader wire is the projected plan (`app.services.reader_plan`), one page at a
time, with gzip-9 bytes and a strong ETag computed once at publish instead of per
request (measured: gzip-9 5.9 ms on a 587 kB plan; brotli-11 328 ms). A slice row
is `page_n = 0` for the whole frame and `page_n = n` for page `n`.

The stored plan row (`edition_page_plans.page_plan`) stays the judge/critic view
and is never rewritten; this table is written in the same transaction in
`edition_writer.write_edition`. Rows die with their edition and are scoped by the
reader in every read (`idx_edition_plan_wire_user`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import index_exists, table_exists

revision = "000000000043"
down_revision = "000000000042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    if table_exists(conn, "edition_plan_wire"):
        return
    op.create_table(
        "edition_plan_wire",
        sa.Column("edition_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("frame_id", sa.Text(), nullable=False),
        sa.Column("page_n", sa.SmallInteger(), nullable=False),
        sa.Column("gzip", sa.LargeBinary(), nullable=False),
        sa.Column("etag", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["edition_id"],
            ["editions.id"],
            name="edition_plan_wire_edition_id_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="edition_plan_wire_user_id_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "edition_id", "frame_id", "page_n", name="edition_plan_wire_pkey"
        ),
        sa.CheckConstraint("page_n >= 0", name="edition_plan_wire_page_n_check"),
        sa.CheckConstraint("octet_length(gzip) > 0", name="edition_plan_wire_gzip_check"),
        sa.CheckConstraint("etag <> ''", name="edition_plan_wire_etag_check"),
    )
    if not index_exists(conn, "idx_edition_plan_wire_user"):
        op.create_index(
            "idx_edition_plan_wire_user",
            "edition_plan_wire",
            ["user_id", "edition_id"],
        )


def downgrade() -> None:
    op.drop_table("edition_plan_wire")
