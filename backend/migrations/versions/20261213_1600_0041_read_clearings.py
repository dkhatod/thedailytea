"""Per-scope clearing generations for read state (slice D refinement).

Replaces the single `users.reads_generation` counter (0039) with
`read_clearings(user_id, scope_key, generation)`: scope `user` bumps on
reader-wide forget, scope `paper:<profile_id>` on a per-paper forget.
Act writes present the generations they were issued under (edition
detail carries both); a stale presentation fences the write. A paper
forget therefore no longer fences other papers' in-flight acts — the
0039 user-wide bump over-dropped those (QA D4). Backfill carries the
existing counter into the `user` scope, then the column is dropped.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "000000000041"
down_revision = "000000000040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "read_clearings",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("scope_key", sa.Text(), nullable=False),
        sa.Column("generation", sa.BigInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "cleared_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("user_id", "scope_key", name="read_clearings_pkey"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="read_clearings_user_id_fkey", ondelete="CASCADE"
        ),
        sa.CheckConstraint("generation >= 0", name="read_clearings_generation_nonnegative"),
    )
    op.execute(
        "INSERT INTO read_clearings (user_id, scope_key, generation)"
        " SELECT id, 'user', reads_generation FROM users WHERE reads_generation <> 0"
    )
    op.drop_column("users", "reads_generation")


def downgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "reads_generation",
            sa.BigInteger(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.execute(
        "UPDATE users u SET reads_generation = c.generation"
        " FROM read_clearings c WHERE c.user_id = u.id AND c.scope_key = 'user'"
    )
    op.drop_table("read_clearings")
