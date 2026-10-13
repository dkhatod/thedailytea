"""jobs: the worker work queue (docs/schema.md §3.5; TASK-DK0003).

The DDL is copied from docs/schema.md, the contract file ("Migrations must
match"). `jobs` is instance-level, but every row that carries work for one
user is scoped by `user_id` (docs/data-model.md invariants).

The partial unique index `jobs_dedupe_active_uq` is what makes enqueue
idempotent: at most one *active* (pending or running) job per dedupe key. A
finished job frees the key for the next run.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "000000000003"
down_revision = "000000000002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The table may pre-exist in databases seeded before this migration
    # landed (the compose tests' baseline schema); creating it twice would
    # fail the whole upgrade, so guard it.
    if sa.inspect(op.get_bind()).has_table("jobs"):
        return
    op.create_table(
        "jobs",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("payload", sa.JSON(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("state", sa.Text(), server_default=sa.text("'pending'"), nullable=False),
        sa.Column(
            "run_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default=sa.text("5"), nullable=False),
        sa.Column("locked_by", sa.Text()),
        sa.Column("locked_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.Text()),
        sa.Column("dedupe_key", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.UUID()),
        sa.Column("result", sa.JSON()),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("attempts >= 0", name="jobs_attempts_check"),
        sa.CheckConstraint("kind <> ''", name="jobs_kind_check"),
        sa.CheckConstraint("max_attempts >= 1", name="jobs_max_attempts_check"),
        sa.CheckConstraint("jsonb_typeof(payload) = 'object'", name="jobs_payload_object_check"),
        sa.CheckConstraint(
            "state IN ('pending', 'running', 'succeeded', 'failed', 'dead')",
            name="jobs_state_check",
        ),
    )
    op.create_index(
        "jobs_dedupe_active_uq",
        "jobs",
        ["dedupe_key"],
        unique=True,
        postgresql_where=sa.text("state IN ('pending', 'running') AND dedupe_key IS NOT NULL"),
    )
    op.create_index(
        "jobs_pending_run_at_idx",
        "jobs",
        ["run_at", "id"],
        postgresql_where=sa.text("state = 'pending'"),
    )
    op.create_index(
        "jobs_stale_running_idx",
        "jobs",
        ["locked_at"],
        postgresql_where=sa.text("state = 'running'"),
    )
    op.create_index(
        "jobs_user_id_idx", "jobs", ["user_id"], postgresql_where=sa.text("user_id IS NOT NULL")
    )
    # F6: `updated_at` is maintained by the trigger, not by convention.
    op.execute(
        "CREATE TRIGGER jobs_updated_at BEFORE UPDATE ON jobs"
        " FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )


def downgrade() -> None:
    if not sa.inspect(op.get_bind()).has_table("jobs"):
        return
    op.execute("DROP TRIGGER IF EXISTS jobs_updated_at ON jobs")
    op.drop_index(
        "jobs_user_id_idx", table_name="jobs", postgresql_where=sa.text("user_id IS NOT NULL")
    )
    op.drop_index(
        "jobs_stale_running_idx", table_name="jobs", postgresql_where=sa.text("state = 'running'")
    )
    op.drop_index(
        "jobs_pending_run_at_idx",
        table_name="jobs",
        postgresql_where=sa.text("state = 'pending'"),
    )
    op.drop_index(
        "jobs_dedupe_active_uq",
        table_name="jobs",
        postgresql_where=sa.text("state IN ('pending', 'running') AND dedupe_key IS NOT NULL"),
    )
    op.drop_table("jobs")
