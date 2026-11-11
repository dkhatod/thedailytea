"""Which engine composed the paper, and the plan it kept (TASK-DK0323, ADR-0082).

Rung 2 of the cutover (`docs/adr/0072-…`, option C — build alongside) puts the
intent engine behind a per-paper flag. Three columns, all additive:

- `profiles.composer` — the paper's choice: `legacy` (the composer that has
  always printed this paper) or `intent` (the new engine). Defaulted, checked,
  and read once per compose. A paper that never touches it composes exactly as
  it did before the column existed.
- `editions.composer_plan` — the new engine's plan, stored **beside** the layout
  the reader draws. Nullable: an edition composed by the legacy engine has no
  plan, and a null plan is what makes `composer_version` checkable instead of a
  claim (see `services/edition_writer.write_edition`).
- `editions.composer_reasons` — why that engine composed it, including a
  `composer` / `fell-back` reason when the new engine refused and the legacy
  path printed the paper. A fallback that cannot say why is a silent omission
  (`docs/composition.md`).

No existing row changes meaning: every column is nullable or defaulted, and no
column is rewritten. Editions stay append-only.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import column_exists, constraint_exists

revision = "000000000019"
down_revision = "000000000018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    if not column_exists(conn, "profiles", "composer"):
        op.add_column(
            "profiles",
            sa.Column("composer", sa.Text(), nullable=False, server_default="legacy"),
        )
    if not constraint_exists(conn, "profiles_composer_known"):
        op.create_check_constraint(
            "profiles_composer_known",
            "profiles",
            "composer IN ('legacy', 'intent')",
        )

    if not column_exists(conn, "editions", "composer_plan"):
        op.add_column("editions", sa.Column("composer_plan", postgresql.JSONB(), nullable=True))
    if not column_exists(conn, "editions", "composer_reasons"):
        op.add_column(
            "editions", sa.Column("composer_reasons", postgresql.JSONB(), nullable=True)
        )


def downgrade() -> None:
    op.drop_column("editions", "composer_reasons")
    op.drop_column("editions", "composer_plan")
    op.drop_constraint("profiles_composer_known", "profiles", type_="check")
    op.drop_column("profiles", "composer")
