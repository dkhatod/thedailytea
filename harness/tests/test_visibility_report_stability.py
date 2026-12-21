"""
One lake content, one markdown — for every report the package exposes.

The reader diffs last night's page against tonight's. That diff is only readable if the same lake
renders the same bytes, so a report's row *order* must be decided by the report's own identity
column and never by the physical order rows happen to sit in. Two renders of one lake disagreed
because six reports sorted by a tied key with no tiebreaker: DuckDB's parallel aggregates hand the
sort its input in a different order each execution and the sort is not stable with respect to it.

Both falsifiers below are real, not hypothetical. The first renders one lake three times in one
process. The second builds the *same* lake content twice with the rows inserted in opposite order —
a rebuild, a re-ingest or a snapshot restore produces that, and the page must not change.

The lake is seeded through ``seedutil`` (the lake's own schema) with one deliberate tie in every
report: equal p95 ms, equal file totals, equal suite fail counts, equal skip totals, equal flip
rates, equal risk scores. Its runs also share ``started_at`` in pairs, so the window boundary, "the
latest run" and the modal parameter config are ties as well — the three places a report *picks* a
row instead of sorting one. The data is a list of ``(table, columns)`` rows so the two lakes share
one definition and differ only in insertion order.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
_TOOL_DIR = HERE.parent / "bin"
if str(_TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOL_DIR))

from tdt_test_visibility import reports  # noqa: E402

_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_row = _seedutil.insert_row
seed_conn = _seedutil.seed_conn

_stability_spec = importlib.util.spec_from_file_location(
    "report_stability_lake", HERE / "report_stability_lake.py"
)
assert _stability_spec is not None and _stability_spec.loader is not None
_stability = importlib.util.module_from_spec(_stability_spec)
_stability_spec.loader.exec_module(_stability)
_rows = _stability.rows


def _lake(rows: list[tuple[str, dict[str, Any]]]) -> Any:
    conn = seed_conn()
    for table, columns in rows:
        insert_row(conn, table, **columns)
    return conn


@pytest.fixture(scope="module")
def lakes() -> Any:
    """One lake content, twice: rows inserted forward, and in reverse.

    Built once per session of these tests: the insertion order is the whole
    variable under test, so the two databases must differ in nothing else.
    """
    rows = _rows()
    forward, backward = _lake(rows), _lake(list(reversed(rows)))
    try:
        yield forward, backward
    finally:
        forward.close()
        backward.close()


@pytest.mark.parametrize("name", sorted(reports.REPORTS))
def test_report_renders_the_same_bytes_three_times(lakes: Any, name: str) -> None:
    """One lake, one process, three renders: the reader's night-to-night diff."""
    renders = [reports.run_report(name, conn=lakes[0]) for _ in range(3)]
    assert renders[0] == renders[1] == renders[2], (
        f"{name}: three renders of one lake disagree — the ORDER BY has no unique key\n"
        + _first_difference(renders)
    )


@pytest.mark.parametrize("name", sorted(reports.REPORTS))
def test_report_ignores_the_order_rows_were_inserted(lakes: Any, name: str) -> None:
    """The same lake content, rebuilt in the opposite physical order."""
    before = reports.run_report(name, conn=lakes[0])
    after = reports.run_report(name, conn=lakes[1])
    assert "query failed" not in before, f"{name}: {before.splitlines()[:3]}"
    assert before == after, (
        f"{name}: the page follows the lake's physical row order\n"
        + _first_difference((before, after))
    )


def _first_difference(renders: list[str] | tuple[str, ...]) -> str:
    lines = [render.splitlines() for render in renders]
    for index, first in enumerate(lines[0]):
        for other in lines[1:]:
            candidate = other[index] if index < len(other) else "<missing>"
            if candidate != first:
                return f"  first render: {first}\n  differs as:   {candidate}"
    return "  (the renders differ in trailing whitespace or length)"  # pragma: no cover


def test_the_fixture_gives_every_report_rows_and_real_ties(lakes: Any) -> None:
    """A stability test over an empty or untied lake proves nothing.

    A report with no rows renders the same empty page three times and a report
    whose sort keys are all distinct has no tie to resolve; both would pass
    the tests above without ever ordering anything. So the fixture is pinned:
    every report sees rows, and each tie-prone report has two rows sharing its
    leading sort value.
    """
    rendered = {name: reports.run_report(name, conn=lakes[0]) for name in reports.REPORTS}
    empty = sorted(name for name, md in rendered.items() if "0 rows matched" in md)
    assert empty == [], f"these reports see no rows and so prove nothing: {empty}"
    for name in ("slow", "file-budget", "cache-hit", "compose-stages", "skip-census"):
        values = _leading_values(rendered[name])
        assert len(set(values)) < len(values), f"{name}: no two rows share the leading sort key"


def _leading_values(markdown: str) -> list[str]:
    """The second column of every table row: each report's leading sort value."""
    values = []
    for line in markdown.splitlines():
        if line.startswith("| ") and not line.startswith(
            ("| nodeid", "| file", "| stage", "| ---")
        ):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) > 1:
                values.append(cells[1])
    return values
