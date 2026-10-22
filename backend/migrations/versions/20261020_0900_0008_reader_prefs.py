"""the reader's settings belong to the user (ADR-0014, docs/reader-rebuild-design.md (Persistence)).

The reader keeps its view in `localStorage` today, which means a reader
configures the paper again on every device. Settings are part of the reader's
own data, so they live in the instance's database where they are also
exportable.

One row per user, closed sets enforced by CHECKs, and a text size bounded by the
range the reader can actually render. Replacing the row is the whole update
path: five fields are a record, not a document.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import constraint_exists, table_exists

revision = "000000000008"
down_revision = "000000000007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    if table_exists(conn, "reader_prefs"):
        return

    op.create_table(
        "reader_prefs",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("pace", sa.Text(), nullable=False, server_default="paper"),
        sa.Column("pages", sa.SmallInteger(), nullable=False, server_default="2"),
        sa.Column("text_size_px", sa.Numeric(4, 1), nullable=False, server_default="17.0"),
        sa.Column("turn", sa.Text(), nullable=False, server_default="slide"),
        sa.Column("motion", sa.Text(), nullable=False, server_default="auto"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="reader_prefs_user_id_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name="reader_prefs_pkey"),
    )

    for name, expression in (
        ("reader_prefs_pace_known", "pace IN ('paper', 'magazine')"),
        ("reader_prefs_pages_one_or_two", "pages IN (1, 2)"),
        ("reader_prefs_text_size_range", "text_size_px BETWEEN 14 AND 26"),
        ("reader_prefs_turn_known", "turn IN ('none', 'slide')"),
        ("reader_prefs_motion_known", "motion IN ('auto', 'reduce')"),
    ):
        if not constraint_exists(conn, name):
            op.create_check_constraint(name, "reader_prefs", expression)


def downgrade() -> None:
    op.drop_table("reader_prefs")
