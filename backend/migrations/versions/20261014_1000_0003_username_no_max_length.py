"""users_username_format: drop the 24-character maximum.

Revision ID: 000000000003
Revises: 000000000002
Create Date: 2026-10-14

A username is still lowercase letters, digits and underscores, at least 3
long, and never `admin`. Only the upper bound goes. The column is `text`, so
no type change is needed.
"""

from __future__ import annotations

from alembic import op

revision = "000000000003"
down_revision = "000000000002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("users_username_format", "users", type_="check")
    op.create_check_constraint(
        "users_username_format",
        "users",
        "username ~ '^[a-z0-9_]{3,}$' AND username <> 'admin'",
    )


def downgrade() -> None:
    # Fails if a username longer than 24 characters exists. That is intended.
    op.drop_constraint("users_username_format", "users", type_="check")
    op.create_check_constraint(
        "users_username_format",
        "users",
        "username ~ '^[a-z0-9_]{3,24}$' AND username <> 'admin'",
    )
