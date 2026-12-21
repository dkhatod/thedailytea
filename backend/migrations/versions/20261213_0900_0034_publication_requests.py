"""One publication act, recorded once: the request key that names it (slice C).

`publication_requests` binds a stable retry identity — worker jobs pass
``job:<id>``, stable across a crash-and-reap rerun of the same job — to the
edition that act produced. The row is inserted in the same transaction as
the edition, so a retry after commit finds the prior edition and writes
nothing; a distinct act (a new job) carries a new key and publishes
normally. This is the database half of "retry after commit is harmless"
(docs/postgres-implementation-brief.md §C); it replaces nothing and keeps
no compatibility shim: distinct manual publishes remain distinct acts.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from migrations._guards import table_exists

revision = "000000000034"
down_revision = "000000000033"
branch_labels = None
depends_on = None

_TABLE = "publication_requests"


def upgrade() -> None:
    if table_exists(op.get_bind(), _TABLE):
        return
    op.create_table(
        _TABLE,
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("request_key", sa.Text(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint(
            "user_id", "profile_id", "request_key", name="publication_requests_pkey"
        ),
        sa.UniqueConstraint("edition_id", name="publication_requests_edition_uq"),
        sa.ForeignKeyConstraint(
            ["profile_id", "user_id"],
            ["profiles.id", "profiles.user_id"],
            name="publication_requests_profile_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="publication_requests_edition_id_user_fkey",
            # An act record is meaningless without its edition: deleting the
            # edition (user sweep) takes the record with it.
            ondelete="CASCADE",
        ),
    )


def downgrade() -> None:
    op.drop_table(_TABLE)
