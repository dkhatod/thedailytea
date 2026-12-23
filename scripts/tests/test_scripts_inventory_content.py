"""The scripts census is content-derived: no commit-date field can stale on its own commit."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import scripts_inventory as inv  # noqa: E402  # pyrefly: ignore[missing-import]

FIELDS = {"role", "owner", "lines", "callers", "selftest", "test", "reached"}


def test_the_inventory_rows_have_no_commit_date_field() -> None:
    data = json.loads((REPO / inv.INVENTORY).read_text(encoding="utf-8"))
    assert data["scripts"]
    for name, row in data["scripts"].items():
        assert set(row) == FIELDS, name


def test_the_builder_reads_no_commit_date() -> None:
    assert not hasattr(inv, "_last_change")
    built = inv.build(REPO)
    assert "last_change" not in built["scripts"]["rederive"]
