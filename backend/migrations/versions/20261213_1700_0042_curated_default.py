"""New papers default to the curated engine — at the database too (step 1b).

Step 1 (`377c208f`) flipped app creation: `ProfileRepository.create`
names `composer='curated'` explicitly and the `Profile` dataclass
defaults to curated. This migration closes the last gap the owner
named in ADR-0088 amendment 09: the column's server default still
said `legacy` (migration 0025), so any writer that omits `composer` —
raw SQL in tests, a future script, a console insert — silently
created a legacy paper. Two changes, both on `profiles` only:

- `composer` server default: `legacy` -> `curated`. The CHECK already
  allows `curated` (migration 0026), so no constraint widens.
- Existing rows: `UPDATE profiles SET composer = 'curated' WHERE
  composer = 'legacy'`. A forward migration may make existing
  profiles use the curated engine (amendment 09 decision 6); editions
  and item versions are append-only and are not touched — historical
  records stay exactly as written, readable or not.

Rollback boundary (lossy): the downgrade restores only the server
default to `legacy`. It cannot flip rows back — after the upgrade a
flipped row is indistinguishable from a row that was always curated,
so pretending otherwise would corrupt curated papers. Data flipped
by the upgrade stays curated across a downgrade; only raw inserts
that omit `composer` after the downgrade inherit `legacy` again.
Re-upgrading flips those rows cleanly. Rolling back the *engine*
choice for a paper is a per-paper edit, not this migration's job.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "000000000042"
down_revision = "000000000041"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("profiles", "composer", existing_type=sa.Text(), server_default="curated")
    op.execute("UPDATE profiles SET composer = 'curated' WHERE composer = 'legacy'")


def downgrade() -> None:
    # Lossy by design (see docstring): default only, never the data.
    op.alter_column("profiles", "composer", existing_type=sa.Text(), server_default="legacy")
