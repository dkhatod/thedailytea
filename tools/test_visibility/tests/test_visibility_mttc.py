"""Falsifiers for MTTC — time from a test file's first red to its attribution.

The report exists to answer one question the rest of the harness cannot: *did any of this make
anyone faster*. A number like that is worthless the moment it can be made to look good, so
every claim here is a case where a plausible implementation prints something attractive and
wrong, seeded into a throwaway lake through ``seedutil`` (the lake's own schema):

- a **narrow** green run closing a **wide** red one (the smoke-lane lie), which is why the
  closing run must be at least as wide as the widest observation of that file;
- red → green → red read as one span instead of **two episodes**;
- a red nobody ever resolved, folded into the median instead of counted separately;
- a run that never executed the file counted as evidence either way;
- ``insufficient history`` printed as ``0`` minutes.

The last three are the honesty rules, not edge cases: the numbers in this report are the ones
the owner is asked to trust.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TOOL_DIR = ROOT / "tools"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.test_visibility import cli, lake, mttc  # noqa: E402
from tools.test_visibility.reports import REPORTS  # noqa: E402
from tools.test_visibility.reports_sql.attribution import (  # noqa: E402
    MIN_EPISODES,
    MIN_RUNS,
)

_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_row = _seedutil.insert_row
seed_conn = _seedutil.seed_conn

BASE = datetime(2026, 1, 5, 9, 0, 0)
GAP = timedelta(minutes=10)


def _run(conn: Any, index: int, minutes: int | None = None) -> str:
    """Run rNN at BASE + ``minutes``: ten minutes per index unless a case needs a real gap."""
    run_id = f"r{index:02d}"
    offset = GAP * index if minutes is None else timedelta(minutes=minutes)
    insert_row(conn, "runs", run_id=run_id, started_at=BASE + offset, stage="suite")
    return run_id


def _observe(conn: Any, run_id: str, file: str, passing: int = 0, failing: int = 0) -> None:
    """This run executed ``file``: ``failing`` tests failed, ``passing`` tests passed."""
    for n in range(failing):
        insert_row(
            conn,
            "test_results",
            run_id=run_id,
            nodeid=f"{file}::f{n}",
            file=file,
            line=1,
            outcome="failed",
            attempt=1,
        )
    for n in range(passing):
        insert_row(
            conn,
            "test_results",
            run_id=run_id,
            nodeid=f"{file}::p{n}",
            file=file,
            line=1,
            outcome="passed",
            attempt=1,
        )


def _not_run(conn: Any, run_id: str, file: str) -> None:
    """The module never started: a row exists, and it says nothing about the file's verdict."""
    insert_row(
        conn,
        "test_results",
        run_id=run_id,
        nodeid=f"{file}::f0",
        file=file,
        line=1,
        outcome="not_run",
        reason_code="MODULE_NOT_STARTED",
        attempt=1,
    )


def _attribute(conn: Any, run_id: str, file: str) -> None:
    insert_row(
        conn,
        "red_attributions",
        run_id=run_id,
        file=file,
        code="pre_existing",
        noted_at=BASE,
    )


def _main_lake(*, extra_runs: int = 0) -> Any:
    """Four runs, five files, one documented departure each from a naive implementation.

    r01  wide red(3) | twice red | never red(2) | pre red | gap red
    r02  wide GREEN(1, narrow) | twice green | -          | pre red + attribution | gap not_run
    r03  wide green(3) | twice red | -                    | -                     | gap green
    r04  wide green(3) | twice green | -                  | -                     | -
    """
    conn = seed_conn()
    r1, r2, r3, r4 = (_run(conn, index) for index in range(1, 5))
    _observe(conn, r1, "test_wide.py", failing=3)
    _observe(conn, r2, "test_wide.py", passing=1)
    _observe(conn, r3, "test_wide.py", passing=3)
    _observe(conn, r4, "test_wide.py", passing=3)
    _observe(conn, r1, "test_twice.py", failing=1)
    _observe(conn, r2, "test_twice.py", passing=1)
    _observe(conn, r3, "test_twice.py", failing=1)
    _observe(conn, r4, "test_twice.py", passing=1)
    _observe(conn, r1, "test_never.py", failing=2)
    _observe(conn, r1, "test_pre.py", failing=1)
    _observe(conn, r2, "test_pre.py", failing=1)
    _attribute(conn, r2, "test_pre.py")
    _observe(conn, r1, "test_gap.py", failing=1)
    _not_run(conn, r2, "test_gap.py")
    _observe(conn, r3, "test_gap.py", passing=1)
    for index in range(5, 5 + extra_runs):
        _run(conn, index)
    return conn


def _rows(page: Any) -> dict[str, dict[str, Any]]:
    """The report's rows as {key: row}: 'all', a week date, or the file name."""
    assert page.headers, "the page carried no headers"
    out: dict[str, dict[str, Any]] = {}
    for row in page.rows:
        cells = dict(zip(page.headers, row, strict=True))
        key = "all" if cells["scope"] == "all" else str(cells["file"])
        out[key] = cells
    return out


# --- the definition ------------------------------------------------------------------


def test_a_narrow_green_run_cannot_close_a_wide_red() -> None:
    """A smoke lane that runs one test of a file is not evidence that the file is green.

    test_wide.py failed with 3 tests in r01, ran 1 test green in r02, and only ran as widely
    as it failed in r03. A naive "any later run without a failure" close reports 10 min / 2
    runs, which is the lie: the file was never shown green until r03.
    """
    page = mttc.page(conn=_main_lake())
    row = _rows(page)["test_wide.py"]
    assert row["median_minutes"] == pytest.approx(20.0), row
    assert row["median_runs"] == 3, row
    assert row["closed_green"] == 1


def test_two_reds_apart_are_two_episodes_not_one_span() -> None:
    """red, green, red: two episodes of 10 minutes, never one 20-minute span."""
    page = mttc.page(conn=_main_lake())
    row = _rows(page)["test_twice.py"]
    assert row["reds"] == 2, row
    assert row["closed_green"] == 2
    assert row["worst_minutes"] == pytest.approx(10.0)
    assert row["worst_runs"] == 2


def test_a_red_nobody_resolved_is_counted_and_never_in_the_median() -> None:
    """The most important number: a red with no attribution is not a fast red."""
    page = mttc.page(conn=_main_lake())
    rows = _rows(page)
    never = rows["test_never.py"]
    assert never["never_attributed"] == 1
    assert never["median_minutes"] is None, "an unresolved red has no duration to average"
    assert never["median_runs"] is None
    total = rows["all"]
    assert total["reds"] == 6
    assert total["never_attributed"] == 1
    # 20, 10, 10 (twice), 10 (pre), 20 (gap) with the unresolved red absent: median 10.
    assert total["median_minutes"] == pytest.approx(10.0)
    assert total["worst_minutes"] == pytest.approx(20.0)


def test_attributed_pre_existing_closes_the_episode_and_is_counted_apart() -> None:
    """The harness earning its keep: red, still red, but recorded as not ours."""
    page = mttc.page(conn=_main_lake())
    rows = _rows(page)
    row = rows["test_pre.py"]
    assert row["pre_existing"] == 1, row
    assert row["closed_green"] == 0
    assert row["median_minutes"] == pytest.approx(10.0)
    assert row["median_runs"] == 2
    assert rows["all"]["pre_existing"] == 1


def test_a_run_that_never_executed_the_file_cannot_open_or_close_an_episode() -> None:
    """not_run is not evidence: test_gap.py closes in r03, and the run count counts r01, r03."""
    page = mttc.page(conn=_main_lake())
    row = _rows(page)["test_gap.py"]
    assert row["closed_green"] == 1
    assert row["median_minutes"] == pytest.approx(20.0), "r02 cannot pin the red to r01→r02"
    assert row["median_runs"] == 2, "two runs executed the file; the third did not run it"


def test_the_median_is_a_median_not_a_mean() -> None:
    """Episodes of 10, 40 and 130 minutes: the median is 40, the mean would be 60."""
    conn = seed_conn()
    # 0, 10, 40, 130 minutes: gaps of 10, 40 and 130, whose mean (60) differs from the median.
    runs = [
        _run(conn, index, minutes)
        for index, minutes in zip(range(1, 5), (0, 10, 40, 130), strict=True)
    ]
    _observe(conn, runs[0], "test_a.py", failing=1)
    _observe(conn, runs[1], "test_a.py", passing=1)
    _observe(conn, runs[0], "test_b.py", failing=1)
    _observe(conn, runs[2], "test_b.py", passing=1)
    _observe(conn, runs[0], "test_c.py", failing=1)
    _observe(conn, runs[3], "test_c.py", passing=1)
    row = _rows(mttc.page(conn=conn))["all"]
    assert row["median_minutes"] == pytest.approx(40.0), row
    assert row["worst_minutes"] == pytest.approx(130.0)


# --- the three states ----------------------------------------------------------------


def test_insufficient_history_is_unknown_and_never_zero() -> None:
    """Four runs is not "instant causation": it is "we cannot say yet", with the floors named."""
    page = mttc.page(conn=_main_lake())
    assert page.code == 3
    assert "UNKNOWN — insufficient history" in page.markdown
    assert f"{MIN_RUNS} runs" in page.markdown
    assert f"{MIN_EPISODES} resolved episodes" in page.markdown
    assert page.summary["runs_in_lake"] == 4
    assert page.summary["never_attributed"] == 1


def test_enough_history_is_a_real_report() -> None:
    """Ten runs and five resolved episodes crosses both floors: exit 0, no UNKNOWN."""
    page = mttc.page(conn=_main_lake(extra_runs=MIN_RUNS - 4))
    assert page.summary["runs_in_lake"] == MIN_RUNS
    assert page.code == 0
    assert "UNKNOWN" not in page.markdown


def test_a_missing_lake_measured_nothing() -> None:
    """No lake is routine, and it is a measurement of nothing — exit 2, never a green page."""
    page = mttc.page(conn=None, path=Path("/nonexistent/visibility.duckdb"))
    assert page.code == 2
    assert page.summary == {}
    assert "/nonexistent/visibility.duckdb" in page.markdown


def test_a_broken_lake_is_not_a_zero() -> None:
    """A lake whose results table is gone raises, and the page says so: exit 1, never 0."""
    conn = _main_lake()
    conn.execute("DROP TABLE test_results")
    page = mttc.page(conn=conn)
    assert page.code == 1
    assert page.summary == {}
    assert "test_results" in page.markdown


def test_a_pre_migration_lake_says_unknown_not_broken(tmp_path: Path) -> None:
    """The first lake this report ever reads has no attribution table: UNKNOWN, not BROKEN."""
    conn = _main_lake()
    conn.execute("DROP TABLE red_attributions")
    page = mttc.page(conn=conn, path=tmp_path / "visibility.duckdb")
    assert page.code == 3, page.markdown
    assert "attribution table absent" in page.markdown
    assert _rows(page)["test_pre.py"]["pre_existing"] == 0


# --- the CLI surface -----------------------------------------------------------------


def _lake_in(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis"))
    (tmp_path / "vis").mkdir(parents=True, exist_ok=True)
    path = lake.lake_path()
    source = _main_lake()
    target = lake.connect()
    for table, columns in (
        ("runs", ("run_id", "started_at", "stage")),
        ("test_results", ("run_id", "nodeid", "file", "line", "outcome", "attempt")),
        ("red_attributions", ("run_id", "file", "code", "noted_at")),
    ):
        names = ", ".join(columns)
        rows = source.execute(f"SELECT {names} FROM {table}").fetchall()  # noqa: S608
        marks = ", ".join("?" for _ in columns)
        target.executemany(f"INSERT INTO {table} ({names}) VALUES ({marks})", rows)  # noqa: S608
    target.close()
    source.close()
    return path


def test_observe_mttc_exits_three_when_the_history_is_thin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _lake_in(tmp_path, monkeypatch)
    code = cli.main(["mttc"])
    out = capsys.readouterr().out
    assert code == 3
    assert "UNKNOWN — insufficient history" in out
    assert any(line.startswith("_Source:") for line in out.splitlines())


def test_observe_mttc_on_an_empty_lake_exits_two_with_a_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis"))
    lake.connect().close()  # a lake that exists and holds nothing
    code = cli.main(["mttc"])
    captured = capsys.readouterr()
    assert code == 2
    assert captured.err.strip(), "rc 2 must name why (test_visibility_honesty fails otherwise)"


def test_observe_attribute_records_it_and_a_second_time_changes_nothing() -> None:
    conn = _main_lake()
    conn.execute("DELETE FROM red_attributions")
    # Two failing results for that file in r01: the count is what the note reports.
    assert mttc.record_attribution(conn, "r01", "test_never.py") == 2
    assert mttc.record_attribution(conn, "r01", "test_never.py") == 2
    rows = conn.execute(
        "SELECT run_id, file, code FROM red_attributions WHERE run_id = 'r01'"
    ).fetchall()
    assert rows == [("r01", "test_never.py", "pre_existing")], rows


def test_observe_attribute_refuses_a_file_the_run_never_executed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _lake_in(tmp_path, monkeypatch)
    code = cli.main(["attribute", "r01", "test_absent.py"])
    captured = capsys.readouterr()
    assert code == 2, "a write that wrote nothing must never look like work"
    assert "test_absent.py" in captured.err
    assert cli.main(["attribute", "r01", "test_never.py"]) == 0
    assert "pre_existing" in capsys.readouterr().out


def test_observe_attribute_bare_is_a_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis"))
    assert cli.main(["attribute"]) == 2
    assert capsys.readouterr().err.strip()


# --- registration --------------------------------------------------------------------


def test_mttc_is_a_registered_report_and_the_page_is_stable() -> None:
    """`observe report mttc` must exist and one lake must render one page."""
    assert "mttc" in REPORTS
    conn = _main_lake()
    first = mttc.page(conn=conn).markdown
    assert first == mttc.page(conn=conn).markdown
    assert "narrow measurement may never close a wide one" in first
