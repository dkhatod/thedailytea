"""Seeded-lake falsifiers for `surface-usage`, the prune queue.

The lake records one `report_usage` row per executed report / sql / affected /
agent-loop route, but a recorded row is only worth keeping if something reads
it back. This report is that consumer: per surface+name it says whether the
surface was *used* inside a 90-day window, is *cold* (never recorded, or last
recorded before the window) or *unknown* (recorded without a timestamp, so it
cannot be aged — not a zero).

Two claims matter to a human deciding what to delete:

- the order *is* the queue: surfaces never recorded come first, then the
  stalest, so the top of the page and the bottom are different decisions;
- the expected set comes from the CLI's own registries (every `observe
  report` name, every agent-loop route, the two surfaces cli.py records
  itself), so a surface that exists in code and was never recorded is named
  even when the lake has no row for it — and a surface added later cannot be
  silently missed.

A lake without the table is *unknown*, never zeros: the report refuses to
print a verdict it cannot compute.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb
import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import (  # noqa: E402
    agentloop,
    reports,
    reports_sql,
)
from tdt_test_visibility.reports_sql import usage as usage_sql  # noqa: E402

# Shared lake seeding, loaded by path (see test_visibility_reports.py): the
# schema comes from lake.ensure_schema, never a hand-copied DDL.
_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_row = _seedutil.insert_row
seed_conn = _seedutil.seed_conn

REPORT = "surface-usage"
NOW = datetime.now(UTC).replace(tzinfo=None)


def _used(conn, surface: str, name: str, *, days_ago: int = 0) -> None:
    insert_row(
        conn,
        "report_usage",
        invoked_at=NOW - timedelta(days=days_ago),
        surface=surface,
        name=name,
        via="cli",
    )


def _table_rows(markdown: str) -> list[list[str]]:
    """Body rows of the rendered table, cells split and unescaped."""
    rows = []
    for line in markdown.splitlines():
        if not line.startswith("|") or line.startswith("| ---"):
            continue
        cells = [cell.strip().replace("\\|", "|") for cell in line.strip("|").split("|")]
        rows.append(cells)
    return rows[1:]  # the first row is the header


def _by_key(markdown: str) -> dict[tuple[str, str], list[str]]:
    return {(row[0], row[1]): row for row in _table_rows(markdown)}


def _header(markdown: str) -> list[str]:
    for line in markdown.splitlines():
        if line.startswith("|") and not line.startswith("| ---"):
            return [cell.strip() for cell in line.strip("|").split("|")]
    raise AssertionError(f"no table rendered:\n{markdown}")


@pytest.fixture()
def usage_lake(tmp_path: Path):
    """One hot surface, one stale, one undated, one recorded-but-unlisted."""
    conn = seed_conn(tmp_path / "usage.duckdb")
    _used(conn, "report", "slow", days_ago=0)  # hot: used inside the window
    _used(conn, "report", "regressions", days_ago=200)  # stale: cold
    insert_row(conn, "report_usage", invoked_at=None, surface="route", name="digest", via="cli")
    _used(conn, "route", "gone", days_ago=1)  # recorded, but no registry entry
    yield conn
    conn.close()


def test_surface_usage_orders_never_used_first_then_stalest(usage_lake) -> None:
    md = reports.run_report(REPORT, conn=usage_lake, params={"limit": 200})
    rows = _table_rows(md)
    verdict_at = _header(md).index("verdict")
    last_used_at = _header(md).index("last_used")
    by_key = _by_key(md)

    stale = by_key[("report", "regressions")]
    hot = by_key[("report", "slow")]
    never = by_key[("sql", "sql")]  # a registry surface the lake never saw

    # Verdicts, from the evidence each row carries.
    assert never[verdict_at] == "cold" and never[last_used_at] == "", "never used: no invented age"
    assert stale[verdict_at] == "cold" and stale[last_used_at] == "200"
    assert hot[verdict_at] == "used" and hot[last_used_at] == "0"

    # The order is the queue: every never-recorded surface sits above the
    # oldest recorded one, and the stale surface above the hot one.
    never_positions = [
        i for i, row in enumerate(rows) if row[verdict_at] == "cold" and row[last_used_at] == ""
    ]
    assert never_positions, "no never-recorded surface in the queue"
    assert max(never_positions) < rows.index(stale), "a stale surface outranks a never-used one"
    assert rows.index(stale) < rows.index(hot), "stalest first, not newest"
    # Every registry surface is named even though the lake has no row for it:
    # this is the reverse gap (surfaces that exist in code but never ran).
    for name in reports.REPORTS:
        assert ("report", name) in by_key, f"report {name!r} missing from the queue"
    for name in agentloop.ROUTES:
        assert ("route", name) in by_key, f"route {name!r} missing from the queue"


def test_surface_usage_marks_a_recorded_name_the_registry_lost(usage_lake) -> None:
    """A name in the lake but not in code is evidence, not noise: say `no`."""
    md = reports.run_report(REPORT, conn=usage_lake, params={"limit": 200})
    header = _header(md)
    gone = _by_key(md)[("route", "gone")]
    assert gone[header.index("expected")] == "no"
    assert gone[header.index("verdict")] == "used"
    assert _by_key(md)[("route", "digest")][header.index("expected")] == "yes"


def test_surface_usage_undated_row_is_unknown_not_cold(usage_lake) -> None:
    """A row without a timestamp cannot be aged: unknown, never a fake zero."""
    md = reports.run_report(REPORT, conn=usage_lake, params={"limit": 200})
    header = _header(md)
    digest = _by_key(md)[("route", "digest")]
    assert digest[header.index("verdict")] == "unknown"
    assert digest[header.index("invocations")] == "1", "one row is recorded; its age is not known"
    assert digest[header.index("last_used")] == ""


def test_surface_usage_without_the_table_is_unknown_not_zeros(tmp_path: Path) -> None:
    """A pre-telemetry lake has no `report_usage` table: refuse to invent rows."""
    conn = duckdb.connect(str(tmp_path / "pre-telemetry.duckdb"))
    try:
        conn.execute("CREATE TABLE runs (run_id VARCHAR)")  # hand DDL on purpose: pre-migration
        md = reports.run_report(REPORT, conn=conn)
    finally:
        conn.close()
    assert "no lake data yet" in md
    assert "report_usage" in md, "the missing table is named, not guessed at"
    assert not [line for line in md.splitlines() if line.startswith("|")], "no fabricated table"
    assert "cold" not in md and "used" not in md


def test_expected_set_is_derived_from_the_registries_not_a_copied_list() -> None:
    """A surface that gains a registry entry tomorrow lands in the SQL today."""
    from tdt_test_visibility.reports_sql._spec import ReportSpec

    fake = ReportSpec("Made up", "d", "SELECT 1", ("x",))
    spec = usage_sql.build({**reports_sql.REPORTS, "brand-new-report": fake})
    assert "('report', 'brand-new-report')" in spec.sql_template
    for name in reports_sql.REPORTS:
        assert f"('report', '{name}')" in spec.sql_template
    for name in agentloop.ROUTES:
        assert f"('route', '{name}')" in spec.sql_template
    # The two surfaces cli.py records by hand (no registry owns them).
    assert "('sql', 'sql')" in spec.sql_template
    assert "('affected', 'affected')" in spec.sql_template
