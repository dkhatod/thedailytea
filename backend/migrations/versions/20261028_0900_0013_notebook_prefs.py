"""Account notebook appearance, separate from device layout (ADR-0026)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "000000000013"
down_revision = "000000000012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "notebook_prefs",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("theme", sa.Text(), nullable=False, server_default="light"),
        sa.Column("accent", sa.Text(), nullable=False, server_default="default"),
        sa.Column("font", sa.Text(), nullable=False, server_default="serif"),
        sa.Column("size", sa.Integer(), nullable=False, server_default="19"),
        sa.Column("width", sa.Text(), nullable=False, server_default="focused"),
        sa.Column("density", sa.Text(), nullable=False, server_default="comfortable"),
        sa.Column("source_mode", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="notebook_prefs_user_id_fkey", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name="notebook_prefs_pkey"),
        sa.CheckConstraint(
            "theme IN ('light', 'sepia', 'night')", name="notebook_prefs_theme_known"
        ),
        sa.CheckConstraint(
            "accent IN ('default', 'blue', 'sage', 'plum')", name="notebook_prefs_accent_known"
        ),
        sa.CheckConstraint("font IN ('serif', 'sans', 'mono')", name="notebook_prefs_font_known"),
        sa.CheckConstraint("size BETWEEN 15 AND 25", name="notebook_prefs_size_range"),
        sa.CheckConstraint("width IN ('focused', 'full')", name="notebook_prefs_width_known"),
        sa.CheckConstraint(
            "density IN ('comfortable', 'compact')", name="notebook_prefs_density_known"
        ),
    )


def downgrade() -> None:
    op.drop_table("notebook_prefs")
