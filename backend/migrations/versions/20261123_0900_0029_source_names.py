"""A source keeps the name it states, and the reader's alias for it (ADR-0095 §3, §7).

The owner's order is alias → stated name → literal domain → none. The first two
have nowhere to live today: the stated name is only a per-item
`payload.source_name`, which a payload rebuild loses (773 of 773 refetched
corpus versions carry none), and the reader's alias has no column at all.

- `sources.stated_name` is the publisher's own words, as of the last fetch. The
  host refreshes it from the run's first non-empty `payload.source_name`
  (`services/ingest.py`), and nothing derives it from `sources.name`.
- `sources.display_alias` is the reader's name for the source; `NULL` means not
  set. It is not `profile_sources.alias`, which stays a per-paper routing slug
  and never prints.
- The backfill lifts `stated_name` from the newest stored version of each source
  whose payload states one. A source that states nothing keeps `NULL` and prints
  its literal domain: no name is invented from the label.

Both columns ride `sources`, so both are user-scoped by construction. The
retention registry needs no entry: neither column references `item_versions`.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from migrations._guards import column_exists, constraint_exists

revision = "000000000029"
down_revision = "000000000028"
branch_labels = None
depends_on = None

_STATED_NAME_CHECK = "sources_stated_name_nonempty"
_DISPLAY_ALIAS_CHECK = "sources_display_alias_len"

#: The newest stored version of each source whose payload states a name.
#:
#: `DISTINCT ON` with `fetched_at DESC, id DESC` makes the choice deterministic
#: when two versions share a timestamp (one batch stamps one `fetched_at`).
#: `id` is only the tie-break: `item_versions` records no append order, so no
#: column can say which of two same-instant versions came first. Payloads are
#: `jsonb` objects (a CHECK on `item_versions`), so `->>` is safe; whitespace-only
#: values are skipped rather than stored as a name.
_BACKFILL = sa.text(
    "UPDATE sources s SET stated_name = newest.stated_name"
    " FROM ("
    "  SELECT DISTINCT ON (i.source_id) i.source_id, btrim(v.payload ->> 'source_name')"
    "   AS stated_name"
    "  FROM item_versions v"
    "  JOIN items i ON i.id = v.item_id AND i.user_id = v.user_id"
    "  WHERE btrim(coalesce(v.payload ->> 'source_name', '')) <> ''"
    "  ORDER BY i.source_id, v.fetched_at DESC, v.id DESC"
    " ) newest"
    " WHERE s.id = newest.source_id"
)


def upgrade() -> None:
    conn = op.get_bind()

    if not column_exists(conn, "sources", "stated_name"):
        op.add_column("sources", sa.Column("stated_name", sa.Text(), nullable=True))
    if not constraint_exists(conn, _STATED_NAME_CHECK):
        op.create_check_constraint(
            _STATED_NAME_CHECK,
            "sources",
            "stated_name IS NULL OR btrim(stated_name) <> ''",
        )

    if not column_exists(conn, "sources", "display_alias"):
        op.add_column("sources", sa.Column("display_alias", sa.Text(), nullable=True))
    if not constraint_exists(conn, _DISPLAY_ALIAS_CHECK):
        op.create_check_constraint(
            _DISPLAY_ALIAS_CHECK,
            "sources",
            "display_alias IS NULL OR (btrim(display_alias) <> '' AND length(display_alias) <= 60)",
        )

    op.execute(_BACKFILL)


def downgrade() -> None:
    conn = op.get_bind()
    if constraint_exists(conn, _DISPLAY_ALIAS_CHECK):
        op.drop_constraint(_DISPLAY_ALIAS_CHECK, "sources", type_="check")
    if constraint_exists(conn, _STATED_NAME_CHECK):
        op.drop_constraint(_STATED_NAME_CHECK, "sources", type_="check")
    if column_exists(conn, "sources", "display_alias"):
        op.drop_column("sources", "display_alias")
    if column_exists(conn, "sources", "stated_name"):
        op.drop_column("sources", "stated_name")
