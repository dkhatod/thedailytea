"""schema d4: queue dedupe enforced + job result/ownership columns.

Revision ID: d4d4e5f6a7b8
Revises: d3c3d4e5f6a7
Create Date: 2026-10-09

External review, accepted (TASK-0005 §5A findings 4 and G, §6 d4).

Four changes:

1. **Active dedupe is now a database rule.** `dedupe_key` existed but nothing
   enforced it, so two enqueues for the same (source, slot) could both run.
   The partial unique index covers only active rows (`pending`, `running`):
   a finished job must not block a later identical one.
2. **`result jsonb`.** A finished job needs to point at what it produced
   (e.g. `{"edition_id": "..."}`), so the API can answer "which edition did
   this job make?" without guessing.
3. **`jobs.user_id` index.** The column exists from d2 (nullable, FK-less);
   without an index, the "202 + job id" polling endpoint's scoped lookup
   seq-scans.
4. **Deterministic claim order.** `jobs_pending_run_at_idx` is tightened to
   `(run_at, id)`, so two workers claiming due jobs agree on order; ties on
   `run_at` were previously resolved arbitrarily.

State semantics (documented, not encoded): `failed` is retryable while
`attempts < max_attempts`; `dead` is terminal. The existing
`jobs_state_check` already allows both, so no CHECK change is needed.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from migrations._guards import (
    column_exists as _column_exists,
)
from migrations._guards import (
    index_exists as _index_exists,
)

# revision identifiers, used by Alembic.
revision = "d4d4e5f6a7b8"
down_revision = "d3c3d4e5f6a7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    # --- 1. result column -------------------------------------------------
    if not _column_exists(conn, "jobs", "result"):
        op.add_column("jobs", sa.Column("result", sa.JSON(), nullable=True))

    # --- 2. jobs.user_id looked up by the polling endpoint ----------------
    if not _index_exists(conn, "jobs_user_id_idx"):
        op.create_index(
            "jobs_user_id_idx",
            "jobs",
            ["user_id"],
            postgresql_where=sa.text("user_id IS NOT NULL"),
        )

    # --- 3. active dedupe becomes a database rule -------------------------
    if not _index_exists(conn, "jobs_dedupe_active_uq"):
        op.create_index(
            "jobs_dedupe_active_uq",
            "jobs",
            ["dedupe_key"],
            unique=True,
            postgresql_where=sa.text("state IN ('pending', 'running') AND dedupe_key IS NOT NULL"),
        )

    # --- 4. deterministic claim order -------------------------------------
    # Replace (run_at) with (run_at, id). Dropping and recreating is safe:
    # the index holds no data, and it is rebuilt within the migration's
    # transaction.
    if _index_exists(conn, "jobs_pending_run_at_idx"):
        op.drop_index("jobs_pending_run_at_idx", table_name="jobs")
    op.create_index(
        "jobs_pending_run_at_idx",
        "jobs",
        ["run_at", "id"],
        postgresql_where=sa.text("state = 'pending'"),
    )


def downgrade() -> None:
    conn = op.get_bind()

    if _index_exists(conn, "jobs_pending_run_at_idx"):
        op.drop_index("jobs_pending_run_at_idx", table_name="jobs")
    op.create_index(
        "jobs_pending_run_at_idx",
        "jobs",
        ["run_at"],
        postgresql_where=sa.text("state = 'pending'"),
    )

    if _index_exists(conn, "jobs_dedupe_active_uq"):
        op.drop_index("jobs_dedupe_active_uq", table_name="jobs")
    if _index_exists(conn, "jobs_user_id_idx"):
        op.drop_index("jobs_user_id_idx", table_name="jobs")
    if _column_exists(conn, "jobs", "result"):
        op.drop_column("jobs", "result")
