"""schema d2: tenant-scope `user_id` with composite FKs (TASK-0005 review).

Revision ID: d2b2c3d4e5f6
Revises: d1a1b2c3d4e5
Create Date: 2026-10-09

External review, accepted (TASK-0005 §5A finding 2, §6 d2). The reason is
**tenant safety, not performance** (PK joins are cheap at self-host scale):

- A cross-tenant link becomes *impossible*, not merely "asserted by tests".
  Nothing today stops linking user A's paper to user B's source, which would
  pull B's private feed into A's edition. `profile_sources` is the important
  one; the same argument covers `edition_items -> item_versions` and
  `profile_item_seen -> items`.
- Account deletion becomes `DELETE ... WHERE user_id = $1` per table, with a
  one-query "zero rows left" post-condition, instead of a graph walk.
- It is RLS-ready: a policy can key off one local column.

The mechanism is a composite FK: each child carries `user_id`, and the FK
goes to `(parent_id, user_id)`. The parent therefore needs `UNIQUE (id,
user_id)`. A mismatch is then a foreign-key violation, not a code bug.

Three edges deliberately keep a plain single-column FK, because the column is
nullable with `ON DELETE SET NULL`:

- `edition_cuts.item_version_id`  (retention nulls it)
- `edition_cuts.source_id`        (retention nulls it)
- `profile_item_seen.first_edition_id` (retention nulls it)

Postgres cannot express a composite `ON DELETE SET NULL` that nulls only the
parent id while preserving `user_id`: `SET NULL` applies to every column of
the FK. Cross-tenant links on these edges are impossible by construction (the
pool is tenant-scoped) and are asserted by the scoping tests. This asymmetry
is recorded in docs/adr/0003.

`jobs.user_id` is added nullable and **without** an FK: it scopes the
"202 Accepted + job id" polling endpoint (finding G). A job is a
cross-cutting queue row, not tenant-owned data, and a stale job id must not
block account deletion.

Backfill order follows the ownership chain, because each child derives its
`user_id` from its already-backfilled parent. Both live databases are empty
today, so the backfills are no-ops in practice but are written anyway.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "d2b2c3d4e5f6"
down_revision = "d1a1b2c3d4e5"
branch_labels = None
depends_on = None

# Child table -> (parent table, child fk column, ondelete). Order matters:
# a child is only backfilled after its parent has a user_id.
_CHAIN: tuple[tuple[str, str, str, str], ...] = (
    ("items", "sources", "source_id", "RESTRICT"),
    ("item_versions", "items", "item_id", "RESTRICT"),
    ("editions", "profiles", "profile_id", "RESTRICT"),
    ("edition_items", "editions", "edition_id", "RESTRICT"),
    ("edition_items", "item_versions", "item_version_id", "RESTRICT"),
    ("profile_sources", "profiles", "profile_id", "CASCADE"),
    ("profile_sources", "sources", "source_id", "RESTRICT"),
    ("profile_item_seen", "profiles", "profile_id", "CASCADE"),
    ("profile_item_seen", "items", "item_id", "RESTRICT"),
    ("source_runs", "sources", "source_id", "CASCADE"),
    ("edition_cuts", "editions", "edition_id", "RESTRICT"),
)

# Tables that receive a plain (non-composite) user_id column.
_PLAIN: tuple[str, ...] = ("jobs",)

# Parents that need UNIQUE (id, user_id) so composite FKs can point at them.
_PARENTS: tuple[str, ...] = (
    "profiles",
    "sources",
    "items",
    "item_versions",
    "editions",
)

# Single-column FKs superseded by a composite one. Dropped after the
# composite constraint exists, so there is never a moment without a guard.
_SUPERSEDED: tuple[tuple[str, str], ...] = (
    ("items", "items_source_id_fkey"),
    ("item_versions", "item_versions_item_id_fkey"),
    ("editions", "editions_profile_id_fkey"),
    ("edition_items", "edition_items_edition_id_fkey"),
    ("edition_items", "edition_items_item_version_id_fkey"),
    ("profile_sources", "profile_sources_profile_id_fkey"),
    ("profile_sources", "profile_sources_source_id_fkey"),
    ("profile_item_seen", "profile_item_seen_profile_id_fkey"),
    ("profile_item_seen", "profile_item_seen_item_id_fkey"),
    ("source_runs", "source_runs_source_id_fkey"),
    ("edition_cuts", "edition_cuts_edition_id_fkey"),
)


# Every identifier interpolated into the backfill UPDATE. Interpolation is
# unavoidable (a table/column name cannot be a bind parameter), so it is
# constrained to this allowlist instead: any name not listed raises before a
# statement is built. `_ident()` is the only way an identifier reaches SQL.
_IDENTIFIERS: frozenset[str] = frozenset(
    {t for edge in _CHAIN for t in (edge[0], edge[1], edge[2])}
    | set(_PLAIN)
    | set(_PARENTS)
    | {"id", "user_id"}
)


def _ident(name: str) -> str:
    """Return a known identifier, or raise. Guards the backfill interpolation."""
    if name not in _IDENTIFIERS:
        raise ValueError(f"refusing to interpolate unknown identifier: {name!r}")
    return name


def _backfill_sql(child: str, parent: str, col: str) -> sa.UpdateBase:
    """Build the backfill UPDATE with identifiers validated and dialect-quoted.

        A table or column name cannot be a bind parameter, so it must be quoted
        into the statement. `sa.table()`/`sa.column()` do that through the
    dialect, and `_ident()` rejects anything outside the module's own schema
        constants first. No value is ever interpolated.
    """
    child_t = sa.table(_ident(child), sa.column(_ident(col)), sa.column("user_id"))
    parent_t = sa.table(_ident(parent), sa.column("id"), sa.column("user_id"))
    picked = (
        sa.select(parent_t.c.user_id)
        .where(parent_t.c.id == child_t.c[_ident(col)])
        .correlate(child_t)
        .scalar_subquery()
    )
    return sa.update(child_t).values(user_id=picked).where(child_t.c.user_id.is_(None))


def _column_exists(conn: sa.Connection, table: str, column: str) -> bool:
    return (
        conn.execute(
            sa.text(
                "SELECT 1 FROM information_schema.columns"
                " WHERE table_schema='public' AND table_name=:t AND column_name=:c"
            ),
            {"t": table, "c": column},
        ).first()
        is not None
    )


def _constraint_exists(conn: sa.Connection, name: str) -> bool:
    return (
        conn.execute(sa.text("SELECT 1 FROM pg_constraint WHERE conname=:n"), {"n": name}).first()
        is not None
    )


def _index_exists(conn: sa.Connection, name: str) -> bool:
    return (
        conn.execute(
            sa.text("SELECT 1 FROM pg_indexes WHERE schemaname='public' AND indexname=:n"),
            {"n": name},
        ).first()
        is not None
    )


def upgrade() -> None:
    conn = op.get_bind()

    # --- 1. add user_id to every tenant-owned child ----------------------
    # Before the parent uniques: `items`, `item_versions` and `editions` get
    # their user_id here, and `UNIQUE (id, user_id)` needs the column to
    # exist. `profiles` and `sources` already have theirs.
    for child, _parent, _col, _od in _CHAIN:
        if not _column_exists(conn, child, "user_id"):
            # Nullable first: existing rows need a backfill before NOT NULL.
            op.add_column(child, sa.Column("user_id", sa.Uuid(), nullable=True))
    for table in _PLAIN:
        if not _column_exists(conn, table, "user_id"):
            op.add_column(table, sa.Column("user_id", sa.Uuid(), nullable=True))

    # --- 2. parent uniques (id, user_id) ---------------------------------
    for table in _PARENTS:
        name = f"{table}_id_user_id_key"
        if not _constraint_exists(conn, name):
            op.create_unique_constraint(name, table, ["id", "user_id"])

    # --- 3. backfill along the ownership chain ---------------------------
    # Each child takes its parent's user_id. Ordered so a parent is always
    # populated before its children.
    for child, parent, col, _od in _CHAIN:
        op.execute(_backfill_sql(child, parent, col))

    # --- 4. enforce NOT NULL ---------------------------------------------
    # Only now that every row carries an owner. A row with no parent (an
    # orphan) would block this step, which is intentional: it is a data bug.
    for child, _parent, _col, _od in _CHAIN:
        op.alter_column(child, "user_id", nullable=False)

    # --- 5. composite FKs: mismatch is now impossible --------------------
    # Named after the child + column, so the constraint name says what it
    # guards. ON DELETE mirrors the single-column FK it replaces.
    for child, parent, col, ondelete in _CHAIN:
        name = f"{child}_{col}_user_fkey"
        if not _constraint_exists(conn, name):
            op.create_foreign_key(
                name,
                child,
                parent,
                [col, "user_id"],
                ["id", "user_id"],
                ondelete=ondelete,
            )

    # --- 6. drop the superseded single-column FKs ------------------------
    for table, name in _SUPERSEDED:
        if _constraint_exists(conn, name):
            op.drop_constraint(name, table, type_="foreignkey")

    # --- 7. indexes on user_id -------------------------------------------
    # Account deletion filters on user_id in every table; without these the
    # deletes and the FK checks seq-scan.
    for child, _parent, _col, _od in _CHAIN:
        name = f"{child}_user_id_idx"
        if not _index_exists(conn, name):
            op.create_index(name, child, ["user_id"])


def downgrade() -> None:
    conn = op.get_bind()

    # Recreate the single-column FKs first, so the tables stay guarded while
    # the composite constraints are removed.
    for child, parent, col, ondelete in _CHAIN:
        name = f"{_SUPERSEDED_NAMES.get((child, col), child + '_' + col + '_fkey')}"
        if not _constraint_exists(conn, name):
            op.create_foreign_key(name, child, parent, [col], ["id"], ondelete=ondelete)

    for child, _parent, col, _od in _CHAIN:
        name = f"{child}_{col}_user_fkey"
        if _constraint_exists(conn, name):
            op.drop_constraint(name, child, type_="foreignkey")

    for child, _parent, _col, _od in _CHAIN:
        name = f"{child}_user_id_idx"
        if _index_exists(conn, name):
            op.drop_index(name, table_name=child)

    for child, _parent, _col, _od in _CHAIN:
        if _column_exists(conn, child, "user_id"):
            op.drop_column(child, "user_id")
    for table in _PLAIN:
        if _column_exists(conn, table, "user_id"):
            op.drop_column(table, "user_id")

    for table in _PARENTS:
        name = f"{table}_id_user_id_key"
        if _constraint_exists(conn, name):
            op.drop_constraint(name, table, type_="unique")


# The single-column FK's original name, so downgrade restores it exactly.
_SUPERSEDED_NAMES: dict[tuple[str, str], str] = {
    ("items", "source_id"): "items_source_id_fkey",
    ("item_versions", "item_id"): "item_versions_item_id_fkey",
    ("editions", "profile_id"): "editions_profile_id_fkey",
    ("edition_items", "edition_id"): "edition_items_edition_id_fkey",
    ("edition_items", "item_version_id"): "edition_items_item_version_id_fkey",
    ("profile_sources", "profile_id"): "profile_sources_profile_id_fkey",
    ("profile_sources", "source_id"): "profile_sources_source_id_fkey",
    ("profile_item_seen", "profile_id"): "profile_item_seen_profile_id_fkey",
    ("profile_item_seen", "item_id"): "profile_item_seen_item_id_fkey",
    ("source_runs", "source_id"): "source_runs_source_id_fkey",
    ("edition_cuts", "edition_id"): "edition_cuts_edition_id_fkey",
}
