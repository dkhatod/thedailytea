from __future__ import annotations

from migrations import (
    baseline_edition_pictures,
    baseline_indexes,
    baseline_tables_a,
    baseline_tables_b,
    baseline_tables_c,
)

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    baseline_tables_a.upgrade()
    baseline_tables_b.upgrade()
    baseline_tables_c.upgrade()
    baseline_edition_pictures.upgrade()
    baseline_indexes.upgrade()


def downgrade() -> None:
    raise NotImplementedError("baseline downgrade is unsupported")
