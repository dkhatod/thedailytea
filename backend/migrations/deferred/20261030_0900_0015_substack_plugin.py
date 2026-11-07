"""Substack sources move from the `rss` plugin to the `substack` plugin (ADR-0043).

A Substack used to be an `rss` source tagged `substack` (ADR-0009). It now has
its own plugin, which can skip paid posts. This moves every tagged source to
it. Data only, no schema change:

- `sources.plugin_id` has no foreign key, and no `substack` rows exist before
  this revision, so the `(user_id, plugin_id, config_hash)` unique index
  cannot collide.
- `config` and `config_hash` are kept: both plugins key a feed by `url`, so a
  source keeps its identity, settings and item history. A missing
  `include_paid` reads as `false`: paid posts are skipped from the next fetch.
- `items` / `item_versions` are not touched (append-only).

Downgrade moves them back, except where a plain `rss` source with the same
identity now exists (it would collide; that source already covers the feed).
"""

from __future__ import annotations

from alembic import op

revision = "000000000015"
down_revision = "000000000014"
branch_labels = None
depends_on = None


# Module constants so tests/test_migration_substack.py runs the exact SQL.
UPGRADE_SQL = (
    "UPDATE sources SET plugin_id = 'substack', updated_at = now()"
    " WHERE plugin_id = 'rss' AND 'substack' = ANY(tags)"
)
DOWNGRADE_SQL = (
    "UPDATE sources s SET plugin_id = 'rss', updated_at = now()"
    " WHERE s.plugin_id = 'substack' AND NOT EXISTS ("
    "   SELECT 1 FROM sources r WHERE r.user_id = s.user_id"
    "   AND r.plugin_id = 'rss' AND r.config_hash = s.config_hash"
    " )"
)


def upgrade() -> None:
    op.execute(UPGRADE_SQL)


def downgrade() -> None:
    op.execute(DOWNGRADE_SQL)
