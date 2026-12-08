"""The curated engine's page plans, one row per frame (TASK-DK0377, ADR-0089).

Step 5 puts the curated engine in the product. Two additive changes:

- `profiles.composer` gains the value `curated`, so a paper can select the engine
  (ADR-0089 §1). The column default stays `legacy` and flips at the cut-over
  (step 9), because until step 6 a reader has no control to steer a curated paper.
- `edition_page_plans` — one page plan per frame of one edition (ADR-0089 §3). A
  plan is 16-139 kB measured on the seven mockup editions, so it does not belong on
  the editions row, and a second frame (the phone) is a new row rather than a
  migration. Rows are written once with the edition and never updated, as editions
  are; `(edition_id, frame_id)` is the primary key, so a second plan for one frame
  cannot exist.

Every read of the new table is scoped by `user_id` (`idx_edition_page_plans_user`),
and the row dies with its edition (`ON DELETE CASCADE`).

Nothing existing changes meaning: the CHECK only widens, every old row stays valid,
and an edition composed by the legacy engine still stores no page plan.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import constraint_exists, index_exists, table_exists

revision = "000000000026"
down_revision = "000000000025"
branch_labels = None
depends_on = None

_ENGINES_BEFORE = ("legacy", "intent")
_ENGINES_AFTER = ("legacy", "intent", "curated")
_CHECK = "profiles_composer_known"


def _composer_check(allows: tuple[str, ...]) -> str:
    values = ", ".join(f"'{engine}'" for engine in allows)
    return f"composer IN ({values})"


def upgrade() -> None:
    conn = op.get_bind()

    if constraint_exists(conn, _CHECK):
        op.drop_constraint(_CHECK, "profiles", type_="check")
    op.create_check_constraint(_CHECK, "profiles", _composer_check(_ENGINES_AFTER))

    if table_exists(conn, "edition_page_plans"):
        return
    op.create_table(
        "edition_page_plans",
        sa.Column("edition_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("frame_id", sa.Text(), nullable=False),
        sa.Column("schema_version", sa.SmallInteger(), nullable=False),
        sa.Column("page_plan", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["edition_id"],
            ["editions.id"],
            name="edition_page_plans_edition_id_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="edition_page_plans_user_id_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("edition_id", "frame_id", name="edition_page_plans_pkey"),
        sa.CheckConstraint("schema_version >= 1", name="edition_page_plans_schema_version_check"),
        sa.CheckConstraint(
            "jsonb_typeof(page_plan) = 'object'", name="edition_page_plans_page_plan_check"
        ),
    )
    if not index_exists(conn, "idx_edition_page_plans_user"):
        # Every read is user-scoped (AGENTS.md, repo scoping), so the index leads
        # with the scope column, not the key the primary key already answers.
        op.create_index(
            "idx_edition_page_plans_user",
            "edition_page_plans",
            ["user_id", "edition_id"],
        )


def downgrade() -> None:
    op.drop_table("edition_page_plans")
    # A paper still naming an engine this schema does not know would be
    # unreadable after the downgrade, so the narrow CHECK fails closed instead.
    op.drop_constraint(_CHECK, "profiles", type_="check")
    op.create_check_constraint(_CHECK, "profiles", _composer_check(_ENGINES_BEFORE))
