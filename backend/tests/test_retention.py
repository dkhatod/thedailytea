"""Retention registry guards (docs/data-model.md §8, docs/extension-seams.md)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.retention import PIN_RULES, RETENTION_REGISTRY

MIGRATIONS = Path(__file__).resolve().parents[2] / "backend" / "migrations"
ITEM_VERSIONS = "item_versions"


def _dotted_call_name(node: ast.Call) -> str:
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


def _fk_edge(node: ast.Call) -> str:
    ondelete = "RESTRICT"
    for keyword in node.keywords:
        if (
            keyword.arg == "ondelete"
            and isinstance(keyword.value, ast.Constant)
            and isinstance(keyword.value.value, str)
        ):
            ondelete = keyword.value.value
    upper = ondelete.upper()
    if upper.startswith("SET NULL"):
        return "set_null"
    if upper.startswith(("RESTRICT", "NO ACTION")):
        return "restrict"
    return upper.lower()


def _reference_edges() -> dict[str, str]:
    edges: dict[str, str] = {}
    for path in sorted(MIGRATIONS.glob("*.py")) + sorted((MIGRATIONS / "versions").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            call = _dotted_call_name(node)
            if call == "op.create_table":
                table = _first_positional_str(node)
                if not table or table == ITEM_VERSIONS:
                    continue
                for child in ast.walk(node):
                    if not isinstance(child, ast.Call):
                        continue
                    if _dotted_call_name(child) not in {
                        "sa.ForeignKeyConstraint",
                        "ForeignKeyConstraint",
                    }:
                        continue
                    references = _string_literals(child)
                    if not any(
                        value == ITEM_VERSIONS or value.startswith(f"{ITEM_VERSIONS}.")
                        for value in references
                    ):
                        continue
                    edge = _fk_edge(child)
                    previous = edges.get(table)
                    assert previous in (None, edge), f"{table}: {previous} != {edge}"
                    edges[table] = edge
            elif call == "op.create_foreign_key":
                if len(node.args) < 3:
                    continue
                referent = node.args[2]
                source = node.args[1]
                if (
                    isinstance(referent, ast.Constant)
                    and referent.value == ITEM_VERSIONS
                    and isinstance(source, ast.Constant)
                    and isinstance(source.value, str)
                ):
                    edges[source.value] = _fk_edge(node)
    return edges


def test_retention_registry_matches_migration_foreign_keys() -> None:
    referenced = set(_reference_edges())
    registered = set(RETENTION_REGISTRY)
    assert referenced == registered, (
        f"missing from registry: {sorted(referenced - registered)}; "
        f"registered but no migration declares it: {sorted(registered - referenced)}"
    )


def test_pin_rules_match_migration_ondelete_edges() -> None:
    assert {rule.table: rule.edge for rule in PIN_RULES} == _reference_edges()
    assert {rule.table for rule in PIN_RULES if rule.pins_version} == {
        "edition_items",
        "item_highlights",
        "note_sources",
        "qualifications",
    }


@pytest.mark.slow
async def test_retention_registry_covers_every_table_that_references_item_versions(
    session: AsyncSession,
) -> None:
    item_versions_exists = await session.scalar(
        text("SELECT to_regclass(:t) IS NOT NULL"), {"t": ITEM_VERSIONS}
    )
    if not item_versions_exists:
        assert frozenset() == RETENTION_REGISTRY
        return
    rows = await session.execute(
        text(
            "SELECT DISTINCT conrelid::regclass::text AS table_name, confdeltype"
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
    live_edges = {
        row[0]: {"n": "set_null", "r": "restrict", "a": "restrict"}[row[1]] for row in rows
    }
    assert live_edges == {rule.table: rule.edge for rule in PIN_RULES}
