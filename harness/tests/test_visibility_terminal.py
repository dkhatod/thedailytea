"""The terminal is not the lake's canvas, and the page names its lake.

The red team put this exact string in a `test_coverage.source_file` row and
`observe sql` printed it verbatim: live ANSI that can repaint a FAILED line, a
NUL and a BEL. This repo already lost a verdict to colour defeating a regex
(9e4ea688), and `explain.py` strips ANSI for that reason. One scrubber now
stands between every rendered cell and the terminal, and every page ends with
the lake file that answered -- `TDT_VISIBILITY_HOME` names the runs directory
and the lake is its sibling, so a page that does not name its file leaves the
reader guessing which file one level up it read.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from collections.abc import Iterator
from pathlib import Path

import duckdb
import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

import tdt_test_visibility as _pkg  # noqa: E402
from tdt_test_visibility import reports  # noqa: E402

_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_row = _seedutil.insert_row
insert_run = _seedutil.insert_run
seed_conn = _seedutil.seed_conn

LAKE_KEY = f"{_pkg.__name__}.lake"


@pytest.fixture()
def lake_db(tmp_path: Path) -> Iterator[Path]:
    """An existing, empty lake: enough for a page that names its source."""
    path = tmp_path / "lake.duckdb"
    seed_conn(path).close()
    yield path


@pytest.fixture()
def conn(lake_db: Path) -> Iterator[duckdb.DuckDBPyConnection]:
    opened = duckdb.connect(str(lake_db), read_only=True)
    try:
        yield opened
    finally:
        opened.close()


# --- the terminal is not the lake's canvas ---------------------------------------
#
# The red team put this exact string in a `test_coverage.source_file` row and
# `observe sql` printed it verbatim: live ANSI that can repaint a FAILED line,
# a NUL and a BEL. This repo already lost a verdict to colour defeating a
# regex (9e4ea688), so nothing a lake row contains may reach a terminal raw.
HOSTILE_CELL = "back\x1b[31mGARBAGE\x1b[0m\x00\x07end"


def _point_lake(monkeypatch: pytest.MonkeyPatch, path: Path) -> types.ModuleType:
    """Make reports.lake_path()/lake.connect() read ``path``."""
    module = types.ModuleType(f"{reports.__package__}.lake")
    module.lake_path = lambda: str(path)  # type: ignore[attr-defined]
    module.connect = (  # type: ignore[attr-defined]
        lambda read_only=False: duckdb.connect(str(path), read_only=read_only)
    )
    monkeypatch.setitem(sys.modules, LAKE_KEY, module)
    monkeypatch.setattr(_pkg, "lake", module, raising=False)
    return module


def test_scrub_control_strips_colour_and_renders_other_controls_visibly() -> None:
    assert reports.scrub_control(HOSTILE_CELL) == "backGARBAGE\\x00\\x07end"
    assert reports.scrub_control("plain | text") == "plain | text"  # no false positive
    assert reports.scrub_control("tab\there\x7f") == "tab\\x09here\\x7f"


def test_colour_cannot_hide_a_breach_verdict() -> None:
    """The 9e4ea688 failure mode, one renderer up: colour defeating the matcher."""
    coloured = "\x1b[31mBREACH\x1b[0m"
    rendered = (
        f"| metric | verdict |\n| --- | --- |\n| flake_rate | {reports.scrub_control(coloured)} |\n"
    )
    assert reports.has_breach(rendered) is True


@pytest.fixture()
def hostile_lake(tmp_path: Path) -> Iterator[Path]:
    path = tmp_path / "hostile.duckdb"
    conn = seed_conn(path)
    try:
        insert_run(conn, run_id="r1", started_at="2026-02-01T09:00:00")
        insert_row(
            conn,
            "test_coverage",
            run_id="r1",
            nodeid="test_hostile.py::test_one",
            source_file=HOSTILE_CELL,
        )
    finally:
        conn.close()
    yield path


def test_sql_output_keeps_lake_bytes_out_of_the_terminal(
    monkeypatch: pytest.MonkeyPatch, hostile_lake: Path
) -> None:
    _point_lake(monkeypatch, hostile_lake)
    md = reports.run_sql("SELECT source_file FROM test_coverage")
    # Nothing live: no ESC (colour/OSC-8), no NUL, no BEL.
    assert "\x1b" not in md
    assert "\x00" not in md and "\x07" not in md
    # The ANSI wrapper is gone, the controls that remain are visible text.
    assert "backGARBAGE\\x00\\x07end" in md
    # Both the takeaway line and the table cell carry it, scrubbed.
    assert md.count("backGARBAGE\\x00\\x07end") >= 2


def test_report_names_the_lake_it_read(monkeypatch: pytest.MonkeyPatch, lake_db: Path) -> None:
    _point_lake(monkeypatch, lake_db)
    md = reports.run_report("slow")
    source = next(line for line in md.splitlines() if line.startswith("_Source:"))
    assert str(lake_db) in source


def test_sql_names_the_lake_it_read(monkeypatch: pytest.MonkeyPatch, hostile_lake: Path) -> None:
    _point_lake(monkeypatch, hostile_lake)
    md = reports.run_sql("SELECT 1 AS one")
    assert str(hostile_lake) in md


def test_a_caller_supplied_connection_is_named_as_such(
    conn: duckdb.DuckDBPyConnection,
) -> None:
    md = reports.run_report("slow", conn=conn)
    source = next(line for line in md.splitlines() if line.startswith("_Source:"))
    assert "caller-supplied connection" in source


def test_a_missing_lake_names_the_file_it_looked_for(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setitem(sys.modules, LAKE_KEY, None)
    monkeypatch.setattr(reports, "lake_path", lambda: str(tmp_path / "absent.duckdb"))
    md = reports.run_report("slow")
    assert "no lake data yet" in md
    assert str(tmp_path / "absent.duckdb") in md


def test_measured_rows_counts_only_data_rows() -> None:
    md = "| a | verdict |\n| --- | --- |\n| one | within budget |\n| two | BREACH |\n"
    assert reports.measured_rows(md) == 2
    assert reports.measured_rows("# empty\n\n**Takeaway:** 0 rows matched.\n") == 0
