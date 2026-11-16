"""Store a source's desk per paper (ADR-0092 amendment)."""

import sqlalchemy as sa
from alembic import op

revision = "000000000021"
down_revision = "000000000020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("profile_sources", sa.Column("desk", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("profile_sources", "desk")
