"""Follow episodes: membership history the deletable link cannot prove (slice B2).

`profile_sources` is a current link, hard-deleted on unlink, so "was this
paper following S on day D?" is unanswerable today — which is why the Atlas
draws a source from its first printing instead of its follow date. A
`follow_episode` row opens when a link is inserted and closes when it is
removed, in the same transaction as the link change. Rows are historical:
the FKs cascade only when the paper or source row itself is deleted (user
sweep), never on unlink. Backfill opens one episode per current link at its
`created_at` — the earliest supportable fact; deleted-link history stays
unknown rather than invented.

Archive (account disablement) is not unlinking: it closes no episode.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "000000000036"
down_revision = "000000000035"
branch_labels = None
depends_on = None

_TABLE = "follow_episodes"


def upgrade() -> None:
    op.create_table(
        _TABLE,
        sa.Column("id", sa.Uuid(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column(
            "opened_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="follow_episodes_pkey"),
        sa.ForeignKeyConstraint(
            ["profile_id", "user_id"],
            ["profiles.id", "profiles.user_id"],
            name="follow_episodes_profile_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id", "user_id"],
            ["sources.id", "sources.user_id"],
            name="follow_episodes_source_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "closed_at IS NULL OR closed_at >= opened_at", name="follow_episodes_interval_ok"
        ),
    )
    # At most one open episode per (user, paper, source).
    op.create_index(
        "follow_episodes_open_uq",
        _TABLE,
        ["user_id", "profile_id", "source_id"],
        unique=True,
        postgresql_where=sa.text("closed_at IS NULL"),
    )
    op.execute(
        "INSERT INTO follow_episodes (user_id, profile_id, source_id, opened_at)"
        " SELECT user_id, profile_id, source_id, created_at FROM profile_sources"
    )


def downgrade() -> None:
    op.drop_table(_TABLE)
