"""Remove the unused partial edition status without rewriting editions."""

from __future__ import annotations

from alembic import op
from sqlalchemy import text

revision = "000000000017"
down_revision = "000000000016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    # Fail rather than stall production indefinitely if another transaction
    # holds a conflicting lock. Prevent concurrent writers from adding partial
    # editions between the preflight and the replacement constraint.
    conn.execute(text("SET LOCAL lock_timeout = '5s'"))
    conn.execute(text("LOCK TABLE editions IN SHARE ROW EXCLUSIVE MODE"))
    has_partial = conn.execute(
        text("SELECT EXISTS (SELECT 1 FROM editions WHERE status = 'partial')")
    ).scalar_one()
    if has_partial:
        raise RuntimeError("Cannot remove partial edition status: partial editions exist")
    op.drop_constraint("editions_status_check", "editions", type_="check")
    op.create_check_constraint("editions_status_check", "editions", "status = 'ready'")


def downgrade() -> None:
    op.drop_constraint("editions_status_check", "editions", type_="check")
    op.create_check_constraint(
        "editions_status_check", "editions", "status IN ('ready', 'partial')"
    )
