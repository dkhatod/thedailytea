"""`docs/schema.md` section 3 is generated: every table must belong to a group.

`scripts/gen_schema_doc.py` prints a “Review these tables” placeholder for any table not
named in `GROUPS`; a new migration adds a table and the catalog silently grows an ungrouped
row. This test reads the committed `docs/schema.md` DDL against the generator's own groups,
and requires the generator's `edition_plan_wire` row to stay in the Editions group (ADR-0196).
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "docs" / "schema.md"


def load_generator() -> ModuleType:
    """`scripts/gen_schema_doc.py` is a script, not a package module: load it by path."""
    spec = importlib.util.spec_from_file_location(
        "gen_schema_doc_under_test", ROOT / "scripts" / "gen_schema_doc.py"
    )
    assert spec and spec.loader, "scripts/gen_schema_doc.py is missing"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_generated_table_is_in_a_documented_group() -> None:
    module: Any = load_generator()
    grouped = {name for _title, _blurb, tables in module.GROUPS for name in tables}
    created = set(re.findall(r"^CREATE TABLE ([a-z_][a-z0-9_]*)", SCHEMA.read_text(), re.M))
    assert created, "docs/schema.md has no generated DDL"
    # `read_clearings` predates this pin: it sits in the generator's review placeholder at
    # the base. Naming it here keeps a *new* ungrouped table a red without hiding the debt.
    ungrouped = created - grouped - {"alembic_version"}
    assert ungrouped <= {"read_clearings"}, (
        f"tables in docs/schema.md but not in gen_schema_doc.GROUPS: {sorted(ungrouped)}"
    )


def test_the_editions_group_names_the_reader_wire_table() -> None:
    module: Any = load_generator()
    editions = next(tables for title, _blurb, tables in module.GROUPS if title == "3.4 Editions")
    assert "edition_plan_wire" in editions
    assert "edition_page_plans" in editions
