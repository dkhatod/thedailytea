"""A clearing generation for read state (slice D forget fence).

`users.reads_generation` starts at 0 and increments in the same
transaction as every forget (reader-wide and per-paper). Edition detail
carries the current value; act writes may present the generation they
were issued under, and a stale one is dropped without recreating cleared
evidence — an in-flight write from before a forget cannot resurrect what
was just cleared, while a fresh open after the forget (new generation)
records normally. Writes presenting no generation are accepted as before
(they are simply outside the fence's protection).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "000000000039"
down_revision = "000000000038"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "reads_generation",
            sa.BigInteger(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "reads_generation")
