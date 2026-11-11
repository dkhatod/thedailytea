"""Store account appearance preferences independently of weather."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import table_exists

revision = "000000000021"
down_revision = "000000000020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if table_exists(op.get_bind(), "appearance_prefs"):
        return
    op.create_table(
        "appearance_prefs",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("time_preference", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
        sa.CheckConstraint(
            "time_preference IN ('auto', 'day', 'night')", name="appearance_prefs_time_known"
        ),
    )


def downgrade() -> None:
    op.drop_table("appearance_prefs")
