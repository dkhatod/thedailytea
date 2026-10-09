"""schema d8: `profiles.layout_schema` becomes a generated column.

Revision ID: d8b8c9d0e1f2
Revises: d7a7b8c9d0e1
Create Date: 2026-10-09

External review, accepted (TASK-0005 §5A finding 4, §6 d8).

`layout_schema` mirrors `layout->>'schema'`, but as two independently written
values they can disagree: a layout saved with schema 2 but stored alongside
`layout_schema = 1` would render with the wrong rules, and nothing would catch
it. A `GENERATED ALWAYS AS ... STORED` column removes the second writer
entirely: the value is derived by the database on write and cannot drift.

`STORED` rather than virtual because the column is meant to be indexed and
read on its own; Postgres virtual generated columns are read-time expressions.

The migration drops and re-adds the column, so any pre-existing value is
recomputed from `layout`. Both live databases are empty; for a database with
rows the recomputation is the correct behaviour, and a row whose layout has no
`schema` key would fail loudly rather than silently carrying a stale number.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from migrations._guards import (
    column_exists as _column_exists,
)

# revision identifiers, used by Alembic.
revision = "d8b8c9d0e1f2"
down_revision = "d7a7b8c9d0e1"
branch_labels = None
depends_on = None

_EXPR = "((layout ->> 'schema')::integer)"


def upgrade() -> None:
    conn = op.get_bind()

    if _column_exists(conn, "profiles", "layout_schema"):
        op.drop_column("profiles", "layout_schema")
    op.add_column(
        "profiles",
        sa.Column(
            "layout_schema",
            sa.Integer(),
            sa.Computed(_EXPR, persisted=True),
            nullable=False,
        ),
    )


def downgrade() -> None:
    conn = op.get_bind()

    if _column_exists(conn, "profiles", "layout_schema"):
        op.drop_column("profiles", "layout_schema")
    # Restore the plain column with the values derived from the layouts.
    op.add_column(
        "profiles",
        sa.Column("layout_schema", sa.Integer(), nullable=True),
    )
    op.execute(sa.text("UPDATE profiles SET layout_schema = (layout ->> 'schema')::integer"))
    op.alter_column("profiles", "layout_schema", nullable=False)
