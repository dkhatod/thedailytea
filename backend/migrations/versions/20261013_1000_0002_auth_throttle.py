"""auth_throttle: fixed-window attempt counters for signup (and later login).

Revision ID: 000000000002
Revises: 000000000001
Create Date: 2026-10-13

docs/auth-and-api.md §1 puts throttle counters in Postgres. One row per
(scope, key, window). `key` is a SHA-256 of the client address, so the table
holds no raw IP. Rows are not user-owned: a signup has no user yet.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "000000000002"
down_revision = "000000000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_throttle",
        sa.Column("scope", sa.Text(), nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.PrimaryKeyConstraint("scope", "key", "window_start"),
        sa.CheckConstraint("attempts >= 0", name="auth_throttle_attempts_nonneg"),
    )
    op.create_index("auth_throttle_window_start_idx", "auth_throttle", ["window_start"])


def downgrade() -> None:
    op.drop_table("auth_throttle")
