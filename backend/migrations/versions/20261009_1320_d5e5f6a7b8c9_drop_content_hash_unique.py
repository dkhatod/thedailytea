"""schema d5: drop the item_versions content-hash unique (finding B).

Revision ID: d5e5f6a7b8c9
Revises: d4d4e5f6a7b8
Create Date: 2026-10-09

External review, accepted (TASK-0005 §5A finding B, §6 d5).

`UNIQUE (item_id, content_hash)` looks like correct dedupe but breaks on a
real content history. If a feed serves A, then B, then A again:

1. fetch 1 inserts hash(A).
2. fetch 2 inserts hash(B) — a new version, correct.
3. fetch 3 wants to insert hash(A) again, but the pair (item_id, hash(A)) is
   already present from fetch 1. The insert is rejected, so the *latest*
   version stays B while the feed actually says A.

The unique also interacts badly with volatile payload fields (comment counts,
tracking query parameters): a feed that only changes a comment count looks
like new content every poll and writes a version per fetch.

The fix is in two parts, and only the first is schema:

- **Schema (here):** drop the constraint. A hash is not an identity; it is a
  change-detector, and "has this changed since the last time I looked?" is a
  comparison against the latest version, not a set membership test.
- **Code (TASK-0006 rule (f)):** insert a version only when the hash differs
  from the *latest* version of that item, and compute the hash over
  plugin-declared stable fields so volatile payload does not create churn.

The `(item_id, fetched_at DESC)` index remains and is what "latest version"
reads through, so the change-check stays an index lookup.
"""

from __future__ import annotations

from alembic import op

from migrations._guards import (
    constraint_exists as _constraint_exists,
)
from migrations._guards import (
    index_exists as _index_exists,
)

# revision identifiers, used by Alembic.
revision = "d5e5f6a7b8c9"
down_revision = "d4d4e5f6a7b8"
branch_labels = None
depends_on = None

_CONSTRAINT = "item_versions_item_id_content_hash_key"


def upgrade() -> None:
    conn = op.get_bind()

    # `IF EXISTS` semantics via the guard: the constraint may already be gone
    # on a database that was migrated ahead, or may be an index-only artefact.
    if _constraint_exists(conn, _CONSTRAINT):
        op.drop_constraint(_CONSTRAINT, "item_versions", type_="unique")
    elif _index_exists(conn, _CONSTRAINT):
        # A hand-built database may carry it as a plain unique index instead.
        op.drop_index(_CONSTRAINT, table_name="item_versions")


def downgrade() -> None:
    conn = op.get_bind()

    if not _constraint_exists(conn, _CONSTRAINT):
        op.create_unique_constraint(_CONSTRAINT, "item_versions", ["item_id", "content_hash"])
