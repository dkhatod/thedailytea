"""A reader's choice per section: room, whether it prints, and its place (ADR-0138).

One row per paper and style desk. A missing row means the style's own defaults, so every existing
paper is unchanged and a new style desk needs no migration. `desk_id` is not a foreign key: the
style is data, and the service validates it against the style when a choice is written.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from migrations._guards import table_exists

revision = "000000000033"
down_revision = "000000000032"
branch_labels = None
depends_on = None

_TABLE = "profile_desks"


def upgrade() -> None:
    if table_exists(op.get_bind(), _TABLE):
        return
    op.create_table(
        _TABLE,
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("desk_id", sa.Text(), nullable=False),
        sa.Column("room", sa.Text(), server_default="usual", nullable=False),
        sa.Column("hidden", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("profile_id", "desk_id", name="profile_desks_pkey"),
        sa.ForeignKeyConstraint(
            ["profile_id", "user_id"],
            ["profiles.id", "profiles.user_id"],
            name="profile_desks_profile_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("room IN ('less', 'usual', 'more')", name="profile_desks_room_known"),
        sa.CheckConstraint("position IS NULL OR position >= 0", name="profile_desks_position_ok"),
    )


def downgrade() -> None:
    op.drop_table(_TABLE)
