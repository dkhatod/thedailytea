"""schema d3: `canonical_url` for cross-source duplicate detection.

Revision ID: d3c3d4e5f6a7
Revises: d2b2c3d4e5f6
Create Date: 2026-10-09

External review, accepted (TASK-0005 §5A finding 3, §6 d3).

The composer must spot the same article arriving from two sources (a site's
own feed and an aggregator). URL identity is the join key, so it is computed
once at ingest and stored, rather than re-derived at compose time.

Three corrections from the review, all applied here:

1. **Nullable.** `status_event` items ("package arrives today") have no URL,
   so `NOT NULL` would break a whole item kind. The indexes are partial on
   `IS NOT NULL` for the same reason: an unURLed item is never a duplicate.
2. **Copied onto `profile_item_seen` at write time.** The seen check then
   matches on `(profile_id, canonical_url)` without joining through
   `item_versions`, which matters because versions are pruned. It also means
   the record survives a later URL change on the source's side.
3. **The dedupe rule lives in code, not here.** The stored column is what
   makes it possible; the composer skips the check for `repeat: true`
   sections and emits a `duplicate_of` cut naming the first-seen source
   (TASK-0006 code rule (a)).

Refollow note: unfollowing a source archives it and re-following used to mint
a new `sources` row and new `items`, so the whole feed looked unseen. The
restore-by-`config_hash` fix is applied in d6 (the partial unique index);
the copied `canonical_url` is the second line of defence.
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
revision = "d3c3d4e5f6a7"
down_revision = "d2b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    # --- item_versions.canonical_url --------------------------------------
    # Nullable: not every item kind has a URL.
    if not _column_exists(conn, "item_versions", "canonical_url"):
        op.add_column("item_versions", sa.Column("canonical_url", sa.Text(), nullable=True))
    if not _index_exists(conn, "item_versions_uid_canonical_idx"):
        op.create_index(
            "item_versions_uid_canonical_idx",
            "item_versions",
            ["user_id", "canonical_url"],
            postgresql_where=sa.text("canonical_url IS NOT NULL"),
        )

    # --- profile_item_seen.canonical_url (copied at write time) -----------
    if not _column_exists(conn, "profile_item_seen", "canonical_url"):
        op.add_column("profile_item_seen", sa.Column("canonical_url", sa.Text(), nullable=True))
    if not _index_exists(conn, "profile_item_seen_url_idx"):
        op.create_index(
            "profile_item_seen_url_idx",
            "profile_item_seen",
            ["profile_id", "canonical_url"],
            postgresql_where=sa.text("canonical_url IS NOT NULL"),
        )

    # --- backfill from the existing url column ---------------------------
    # The normalization transform is versioned in code and unit-tested; this
    # is the conservative first pass (strip fragment, lowercase host is left
    # to the code path because SQL cannot do it portably). Existing rows are
    # none today, so this mostly establishes the invariant.
    op.execute(
        sa.text(
            "UPDATE item_versions"
            " SET canonical_url = split_part(url, '#', 1)"
            " WHERE canonical_url IS NULL AND url IS NOT NULL AND url <> ''"
        )
    )


def downgrade() -> None:
    conn = op.get_bind()

    if _index_exists(conn, "profile_item_seen_url_idx"):
        op.drop_index("profile_item_seen_url_idx", table_name="profile_item_seen")
    if _column_exists(conn, "profile_item_seen", "canonical_url"):
        op.drop_column("profile_item_seen", "canonical_url")

    if _index_exists(conn, "item_versions_uid_canonical_idx"):
        op.drop_index("item_versions_uid_canonical_idx", table_name="item_versions")
    if _column_exists(conn, "item_versions", "canonical_url"):
        op.drop_column("item_versions", "canonical_url")
