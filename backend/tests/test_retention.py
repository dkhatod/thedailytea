"""Retention registry guard (docs/extension-seams.md §2 item 4).

"Every new table that references `item_versions` must be added to the retention
registry. A test enforces this." (docs/schema.md §5)

Retention prunes `item_versions` that no edition references. A table that
points at an item version pins it, so if such a table is missing from the
registry, retention would delete data a feature still needs.

Two sensors, deliberately:

- **Fast (always runs).** The registry must match the foreign keys the Alembic
  migrations declare. Bites at the `verify-fast` task gate.
- **Slow (real Postgres).** The registry must match the foreign keys the live
  schema actually has. Bites in `verify-full`/CI, where a migration and the
  registry could disagree.

`item_versions` landed in the baseline migration (c3d4e5f6a7b8), so the slow
sensor now runs against a real table instead of short-circuiting. It must see
**composite** foreign keys too: `d2` rewrote these to `(item_version_id,
user_id)`, and matching only on the local column name would miss them.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.retention import RETENTION_REGISTRY

MIGRATIONS = Path(__file__).resolve().parents[2] / "backend" / "migrations" / "versions"
ITEM_VERSIONS = "item_versions"


def _dotted_call_name(node: ast.Call) -> str:
    """`op.create_table(...)` -> `"op.create_table"`, else `""`."""
    func = node.func
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        return f"{func.value.id}.{func.attr}"
    return ""


def _first_positional_str(node: ast.Call) -> str | None:
    if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
        return node.args[0].value
    return None


def _string_literals(node: ast.AST) -> list[str]:
    return [
        n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)
    ]


def _tables_referencing_item_versions() -> set[str]:
    """Table names whose migration declares a foreign key to `item_versions`.

    Covers the two shapes Alembic migrations use: a foreign key inside
    `op.create_table` (the documented schema style) and a standalone
    `op.create_foreign_key`.
    """
    found: set[str] = set()
    for path in sorted(MIGRATIONS.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            call = _dotted_call_name(node)
            if call == "op.create_table":
                table = _first_positional_str(node)
                references = any(
                    value == ITEM_VERSIONS or value.startswith(f"{ITEM_VERSIONS}.")
                    for value in _string_literals(node)
                )
                if table and table != ITEM_VERSIONS and references:
                    found.add(table)
            elif call == "op.create_foreign_key":
                # (name, source_table, referent_table, local_cols, remote_cols)
                if len(node.args) >= 3:
                    referent = node.args[2]
                    source = node.args[1]
                    if (
                        isinstance(referent, ast.Constant)
                        and referent.value == ITEM_VERSIONS
                        and isinstance(source, ast.Constant)
                        and isinstance(source.value, str)
                    ):
                        found.add(source.value)
    return found


def test_retention_registry_matches_migration_foreign_keys() -> None:
    """A table that references `item_versions` in a migration must be registered.

    Fast: it reads the migration source, not a database, so it runs in
    `verify-fast` and fails at the task gate rather than in CI.
    """
    referenced = _tables_referencing_item_versions()
    registered = set(RETENTION_REGISTRY)
    assert referenced == registered, (
        "RETENTION_REGISTRY disagrees with the migrations "
        "(docs/extension-seams.md §2 item 4). "
        f"missing from registry: {sorted(referenced - registered)}; "
        f"registered but no migration declares it: {sorted(registered - referenced)}"
    )


@pytest.mark.slow
async def test_retention_registry_covers_every_table_that_references_item_versions(
    session: AsyncSession,
) -> None:
    """The live schema must agree with the registry, not just the migrations.

    `item_versions` exists now (baseline c3d4e5f6a7b8), so this runs for real.
    The query matches on `confrelid`, which catches both single-column and
    composite foreign keys pointing at the table — the `d2` rewrite made the
    latter the common case.
    """
    item_versions_exists = await session.scalar(
        text("SELECT to_regclass(:t) IS NOT NULL"), {"t": ITEM_VERSIONS}
    )
    if not item_versions_exists:
        # Pre-sub-project-3 databases. A non-empty registry would name tables
        # that do not exist, which is worse than an empty one.
        assert frozenset() == RETENTION_REGISTRY, (
            "RETENTION_REGISTRY is non-empty but item_versions does not exist yet"
        )
        return

    rows = await session.execute(
        text(
            "SELECT DISTINCT conrelid::regclass::text AS table_name"
            " FROM pg_constraint"
            " WHERE contype = 'f' AND confrelid = CAST(:t AS regclass)"
        ),
        {"t": ITEM_VERSIONS},
    )
    actual = {row[0] for row in rows}
    missing = actual - set(RETENTION_REGISTRY)
    assert not missing, (
        f"tables reference item_versions but are missing from RETENTION_REGISTRY: {sorted(missing)}"
    )
