"""The two lines of history meet: weather and appearance join the curated engine.

`main` and the integration branch each grew migrations from `000000000018`, and each
numbered its new revisions from `19`. Landing `main` into integration therefore left two
branches of the graph and two revisions claiming `000000000019`-`000000000022`:

- `main` (shipped, never edited here): weather preferences, the weather location mode,
  appearance preferences, and connected accounts — `000000000019`-`000000000022`.
- integration (renumbered in this same merge): the composer engine, curated page plans, the
  source desk and its treatment, source names and the reader depth — `000000000025`-
  `000000000030`. Those four ids were renumbered from `19`-`24` because `main` shipped the
  others first; the new numbers start at 25 to leave `23` and `24` free for `main`'s next
  pair.

This revision is a **merge point only**: no DDL, no data. A database on either side upgrades
here without redoing anything, and `alembic heads` answers once. Neither line's behaviour
depends on the other: the curated engine's tables and the weather, appearance and
connected-account tables touch no row in common.
"""

from __future__ import annotations

revision = "000000000031"
down_revision = ("000000000022", "000000000030")
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Nothing to do: both lines are already applied."""


def downgrade() -> None:
    """Nothing to undo: the branch point is the graph, not the schema."""
