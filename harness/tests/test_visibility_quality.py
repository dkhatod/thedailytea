"""Seeded-lake falsifiers for the release quality ledger and defect density.

These two reports answer the question the window reports cannot: *was the
suite better at sha A or B, and which area got worse?* A seeded lake with a
known answer is the judge — three shas where one regresses on flakes, one
improves on latency, and the oldest has no predecessor at all — plus failures
spread across two areas and one file outside the test roots.

The assertions read the rendered markdown, i.e. the real consumer, and the
ones that matter most are the honest blanks: no predecessor is blank, nothing
moved is ``flat``, a probe-only sha is absent, and a lake with no git snapshot
never invents a commit.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import reports  # noqa: E402

# Shared lake seeding, loaded by path (see test_visibility_reports.py): the
# schema comes from lake.ensure_schema, never a hand-copied DDL.
_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_result = _seedutil.insert_result
insert_row = _seedutil.insert_row
insert_run = _seedutil.insert_run
seed_conn = _seedutil.seed_conn

LEDGER_COLUMNS = [
    "sha",
    "committed_at",
    "subject",
    "runs",
    "passed",
    "failed",
    "flake_rate",
    "p95_ms",
    "delta",
]
DENSITY_COLUMNS = ["area", "failing_results", "signatures", "shas_affected", "share_pct"]

# Three shas, two runs of 20 nodeids each: 20 identical nodeids per run so the
# completeness floor (>=25% of the largest run) keeps every run.
NODEIDS = 20
SHAS = {
    "aaa1111aaaa1111": ("01", "baseline commit"),
    "bbb2222bbbb2222": ("02", "regress the flakes"),
    "ccc3333cccc3333": ("03", "improve the latency"),
}


def _run(conn, run_id: str, day: str, sha: str, subject: str) -> None:
    insert_run(
        conn,
        run_id=run_id,
        started_at=f"2026-02-{day}T09:00:00",
        finished_at=f"2026-02-{day}T09:30:00",
        stage="suite",
        exit_code=0,
        verdict="trustworthy",
        passed=NODEIDS,
        failed=0,
        skipped=0,
        xfail=0,
        host="mac",
    )
    insert_row(
        conn,
        "git_snapshots",
        run_id=run_id,
        sha=sha,
        branch="main",
        dirty=False,
        subject=subject,
        committed_at=f"2026-02-{day}T08:00:00",
    )


def _results(conn, run_id: str, p95_ms: float | None, failed: set[int]) -> None:
    for index in range(NODEIDS):
        outcome = "failed" if index in failed else "passed"
        insert_result(
            conn,
            run_id=run_id,
            nodeid=f"backend/tests/test_area{index}.py::test_n{index}",
            file=f"backend/tests/test_area{index}.py",
            line=1,
            outcome=outcome,
            reason_code="assertion" if outcome == "failed" else "ok",
            total_ms=p95_ms,
            total_us=None if p95_ms is None else int(p95_ms * 1000),
            attempt=1,
        )


def _bulk_run(
    conn,
    run_id: str,
    day: str,
    *,
    fpath: str,
    passed: int,
    failed: int,
    sha: str | None = None,
    stage: str = "suite",
) -> None:
    """One run whose results all live in ``fpath``: ``passed`` passes, ``failed`` fails.

    ``sha=None`` leaves the run unattributable (no git snapshot) — the honest
    "no commit" case, not a guess from the branch or host.
    """
    insert_run(
        conn,
        run_id=run_id,
        started_at=f"2026-02-{day}T09:00:00",
        stage=stage,
        verdict="trustworthy" if failed == 0 else "untrustworthy",
        passed=passed,
        failed=failed,
        skipped=0,
        xfail=0,
        host="mac",
    )
    if sha is not None:
        insert_row(
            conn,
            "git_snapshots",
            run_id=run_id,
            sha=sha,
            branch="main",
            dirty=False,
            subject=f"run {run_id}",
            committed_at=f"2026-02-{day}T08:00:00",
        )
    for index in range(passed):
        insert_result(
            conn,
            run_id=run_id,
            nodeid=f"{fpath}::test_ok_{index}",
            file=fpath,
            line=1,
            outcome="passed",
            total_ms=10.0,
            attempt=1,
        )
    for index in range(failed):
        insert_result(
            conn,
            run_id=run_id,
            nodeid=f"{fpath}::test_bad_{index}",
            file=fpath,
            line=1,
            outcome="failed",
            signature=f"sig-bulk-{index}",
            total_ms=10.0,
            attempt=1,
        )


@pytest.fixture()
def ledger_conn(tmp_path: Path):
    """Oldest all-green 100 ms; middle regresses 2 flakes; newest halves p95.

    The middle sha's flakes are 2 of 20 nodeids (10 %) against the oldest's 0
    (mild failure-rate movement cannot outshout them); the newest keeps 1 flake
    (5 %, a 5 pp improvement) and drops p95 100 -> 40 ms (a 60 % improvement),
    so the loudest mover *changes metric* between the two rows.
    """
    conn = seed_conn(tmp_path / "ledger.duckdb")
    for sha, (day, subject) in SHAS.items():
        for run_index in (1, 2):
            run_id = f"{sha[:3]}-r{run_index}"
            _run(conn, run_id, day, sha, subject)
            if sha.startswith("bbb"):
                _results(conn, run_id, 100.0, {1} if run_index == 2 else {0})
            elif sha.startswith("ccc"):
                _results(conn, run_id, 40.0, {0} if run_index == 1 else set())
            else:
                _results(conn, run_id, 100.0, set())
    yield conn
    conn.close()


def _rows(markdown: str) -> list[list[str]]:
    rows = []
    for line in markdown.splitlines():
        if not line.startswith("|") or line.startswith("| ---"):
            continue
        rows.append([cell.strip().replace("\\|", "|") for cell in line.strip("|").split("|")])
    return rows[1:]  # the first row is the header


def _header(markdown: str) -> list[str]:
    for line in markdown.splitlines():
        if line.startswith("|") and not line.startswith("| ---"):
            return [cell.strip() for cell in line.strip("|").split("|")]
    return []


def _by_sha(markdown: str) -> dict[str, list[str]]:
    return {row[0]: row for row in _rows(markdown)}


def _ledger(conn, **params) -> str:
    return reports.run_report("release-ledger", conn=conn, params=params or {"limit": 10})


def test_ledger_orders_newest_first_and_counts_each_sha(ledger_conn) -> None:
    md = _ledger(ledger_conn)
    assert _header(md) == LEDGER_COLUMNS
    rows = _rows(md)
    assert [row[0] for row in rows] == ["ccc3333", "bbb2222", "aaa1111"], "newest sha first"
    assert all(len(row[0]) == 7 for row in rows), "sha shortened to 7 characters"
    newest = rows[0]
    assert newest[1].startswith("2026-02-03")  # committed_at, from the git snapshot
    assert newest[2] == "improve the latency"
    assert newest[3] == "2"  # both runs at that sha
    assert newest[4] == "39" and newest[5] == "1"  # one failing result, 39 passes
    assert newest[6] == "5"  # 1 flaky of 20 tested = 5 %
    assert newest[7] == "40"  # p95 ms
    middle = _by_sha(md)["bbb2222"]
    assert middle[4] == "38" and middle[5] == "2"
    assert middle[6] == "10"  # 2 flaky of 20 = 10 %


def test_ledger_delta_names_the_loudest_move_with_both_endpoints(ledger_conn) -> None:
    """Two different metrics win, and each label carries its endpoints."""
    by_sha = _by_sha(_ledger(ledger_conn))
    assert by_sha["bbb2222"][8] == "flake_rate +10.0pp (0.0→10.0)", "flakes are the loudest move"
    assert by_sha["ccc3333"][8] == "p95_ms -60.0% (100→40)", "latency wins once flakes ease"
    # The delta names one metric; the row still shows the rest for the reader to weigh.
    assert by_sha["ccc3333"][6] == "5"


def test_ledger_oldest_sha_has_no_delta(ledger_conn) -> None:
    """Insufficient history is blank, never invented (and never 'flat')."""
    md = _ledger(ledger_conn)
    assert _by_sha(md)["aaa1111"][8] == ""
    assert all(row[8] != "flat" for row in _rows(md)), "three shas with moves are not flat"


def test_ledger_single_sha_has_no_delta(tmp_path: Path) -> None:
    conn = seed_conn(tmp_path / "single.duckdb")
    try:
        _run(conn, "only-r1", "01", "aaa1111aaaa1111", "only commit")
        _results(conn, "only-r1", 100.0, set())
        rows = _rows(_ledger(conn))
    finally:
        conn.close()
    assert len(rows) == 1
    assert rows[0][8] == "", "one sha cannot be compared with itself"


def test_ledger_truncates_a_long_subject(tmp_path: Path) -> None:
    """A commit subject wider than the column is cut at 60 characters, never wrapped."""
    conn = seed_conn(tmp_path / "subject.duckdb")
    subject = "a very long commit subject that must be cut at sixty characters to fit the table"
    try:
        for day, sha in (("01", "aaa1111aaaa1111"), ("02", "bbb2222bbbb2222")):
            run_id = f"{sha[:3]}-r1"
            _run(conn, run_id, day, sha, subject)
            _results(conn, run_id, 100.0, set())
        rows = _rows(_ledger(conn))
    finally:
        conn.close()
    assert len(rows[0][2]) == 60 and rows[0][2].endswith("…")
    assert subject.startswith(rows[0][2][:-1])


def test_ledger_flat_sha_says_flat(tmp_path: Path) -> None:
    """A predecessor exists and nothing moved: say 'flat', not a fake +0.0."""
    conn = seed_conn(tmp_path / "flat.duckdb")
    try:
        for day, sha in (("01", "aaa1111aaaa1111"), ("02", "bbb2222bbbb2222")):
            run_id = f"{sha[:3]}-r1"
            _run(conn, run_id, day, sha, f"steady {day}")
            _results(conn, run_id, 100.0, set())
        rows = _rows(_ledger(conn))
    finally:
        conn.close()
    assert [row[8] for row in rows] == ["flat", ""]


def test_ledger_skips_probe_runs_and_says_why(tmp_path: Path) -> None:
    """A 40-result suite sha stays; a 3-result fast-only sha is absent by design."""
    conn = seed_conn(tmp_path / "probe.duckdb")
    try:
        _bulk_run(
            conn,
            "suite-r1",
            "01",
            fpath="backend/tests/test_suite.py",
            passed=40,
            failed=0,
            sha="aaa1111aaaa1111",
        )
        _bulk_run(
            conn,
            "probe-r1",
            "02",
            fpath="backend/tests/test_fast.py",
            passed=0,
            failed=3,
            sha="bbb2222bbbb2222",
            stage="fast",
        )
        md = _ledger(conn)
        rows = _rows(md)
    finally:
        conn.close()
    assert [row[0] for row in rows] == ["aaa1111"], "the fast-only sha never becomes a ledger row"
    assert "at least one decided result" in md, "answers 'the ledger lost my commit'"
    assert "fast-only" in md


def test_ledger_without_git_snapshots_is_blank(tmp_path: Path) -> None:
    """Runs without a snapshot cannot be attributed to a commit: no invented sha."""
    conn = seed_conn(tmp_path / "nosnap.duckdb")
    try:
        _bulk_run(
            conn,
            "anon-r1",
            "01",
            fpath="backend/tests/test_anon.py",
            passed=1,
            failed=0,
        )
        md = _ledger(conn)
    finally:
        conn.close()
    assert "0 rows matched" in md
    assert "git snapshot" in md


def test_quality_reports_on_an_empty_lake_degrade(tmp_path: Path) -> None:
    conn = seed_conn(tmp_path / "empty.duckdb")
    try:
        ledger = _ledger(conn)
        density = reports.run_report("defect-density", conn=conn)
    finally:
        conn.close()
    for md in (ledger, density):
        assert "0 rows matched" in md
        assert "| ---" not in md, "no table is invented for empty results"


# --- defect density -------------------------------------------------------

ACCOUNT = "backend/tests/test_account.py"
WIDGETS = "backend/tests/unit/test_widgets.py"
STANDALONE = "standalone.py"


def _failure(conn, run_id: str, fpath: str, nodeid: str, signature: str) -> None:
    insert_result(
        conn,
        run_id=run_id,
        nodeid=f"{fpath}::{nodeid}",
        file=fpath,
        line=1,
        outcome="failed",
        signature=signature,
        total_ms=10.0,
        attempt=1,
    )


def _pass(conn, run_id: str, nodeid: str) -> None:
    insert_result(
        conn,
        run_id=run_id,
        nodeid=f"backend/tests/test_account.py::{nodeid}",
        file=ACCOUNT,
        line=1,
        outcome="passed",
        total_ms=10.0,
        attempt=1,
    )


@pytest.fixture()
def density_conn(tmp_path: Path):
    """Two complete runs at two shas; failures in two areas plus one stray file."""
    conn = seed_conn(tmp_path / "density.duckdb")
    plan = {
        "r1": ("01", "aaa1111aaaa1111"),
        "r2": ("02", "bbb2222bbbb2222"),
    }
    for run_id, (day, sha) in plan.items():
        insert_run(
            conn,
            run_id=run_id,
            started_at=f"2026-02-{day}T09:00:00",
            stage="suite",
            verdict="untrustworthy",
            passed=9,
            failed=3,
            skipped=0,
            xfail=0,
            host="mac",
        )
        insert_row(
            conn,
            "git_snapshots",
            run_id=run_id,
            sha=sha,
            branch="main",
            dirty=False,
            subject=f"run {run_id}",
            committed_at=f"2026-02-{day}T08:00:00",
        )
        for index in range(9):
            _pass(conn, run_id, f"test_ok_{index}")
    _failure(conn, "r1", ACCOUNT, "test_a", "sig-a")
    _failure(conn, "r1", ACCOUNT, "test_b", "sig-b")
    _failure(conn, "r2", ACCOUNT, "test_a", "sig-a")
    _failure(conn, "r2", WIDGETS, "test_c", "sig-c")
    _failure(conn, "r2", WIDGETS, "test_d", "sig-c")
    _failure(conn, "r1", STANDALONE, "test_e", "sig-d")
    yield conn
    conn.close()


def test_defect_density_ranks_the_breaking_area(density_conn) -> None:
    md = reports.run_report("defect-density", conn=density_conn)
    assert _header(md) == DENSITY_COLUMNS
    rows = _rows(md)
    assert [row[0] for row in rows] == ["test_account.py", "unit", "standalone.py"]
    account, unit, stray = rows
    assert account[1:4] == ["3", "2", "2"]  # results, distinct signatures, shas affected
    assert account[4] == "50"  # 3 of 6 failures
    assert unit[1:4] == ["2", "1", "1"]
    assert unit[4] == "33.3"
    assert stray[1:4] == ["1", "1", "1"]
    assert stray[4] == "16.7"


def test_defect_density_blank_shas_when_no_snapshot(tmp_path: Path) -> None:
    """Ranking survives without git snapshots; the sha count is blank, not 0."""
    conn = seed_conn(tmp_path / "density-nosnap.duckdb")
    try:
        insert_run(
            conn,
            run_id="r1",
            started_at="2026-02-01T09:00:00",
            stage="suite",
            verdict="untrustworthy",
            passed=9,
            failed=1,
            skipped=0,
            xfail=0,
            host="mac",
        )
        for index in range(9):
            _pass(conn, "r1", f"test_ok_{index}")
        _failure(conn, "r1", ACCOUNT, "test_a", "sig-a")
        rows = _rows(reports.run_report("defect-density", conn=conn))
    finally:
        conn.close()
    assert [row[0] for row in rows] == ["test_account.py"]
    assert rows[0][3] == "", "no snapshot in the window means 'commit unknown', never 0"


def test_defect_density_ignores_failures_in_probe_runs(tmp_path: Path) -> None:
    """A truncated probe run cannot pad an area: only complete runs are counted."""
    conn = seed_conn(tmp_path / "density-probe.duckdb")
    try:
        _bulk_run(
            conn,
            "suite-r1",
            "01",
            fpath="backend/tests/test_suite.py",
            passed=40,
            failed=0,
        )
        _bulk_run(
            conn,
            "probe-r1",
            "02",
            fpath=STANDALONE,
            passed=0,
            failed=3,
            stage="fast",
        )
        md = reports.run_report("defect-density", conn=conn)
    finally:
        conn.close()
    assert "0 rows matched" in md, "probe-only failures are not a density answer"


def test_ledger_loudness_weighs_flake_points_against_p95_percent(tmp_path: Path) -> None:
    """5 pp of flake outshouts +40 % of p95: 1 pp = 10 %, the documented ratio.

    Change the p95 loudness weight and this row names p95_ms instead — the
    constant is pinned, not just described.
    """
    conn = seed_conn(tmp_path / "loudness.duckdb")
    try:
        for day, sha, p95, failed in (
            ("01", "aaa1111aaaa1111", 100.0, set()),
            ("02", "bbb2222bbbb2222", 140.0, {0}),
        ):
            for run_index in (1, 2):
                run_id = f"{sha[:3]}-r{run_index}"
                _run(conn, run_id, day, sha, f"noise {day}")
                misses = failed if run_index == 1 else set()
                _results(conn, run_id, p95, misses)
        rows = _rows(_ledger(conn))
    finally:
        conn.close()
    assert rows[0][8] == "flake_rate +5.0pp (0.0→5.0)"


def test_ledger_blank_p95_when_no_durations(tmp_path: Path) -> None:
    """A lake without durations (older/vitest rows) loses p95, not the row."""
    conn = seed_conn(tmp_path / "noduration.duckdb")
    try:
        for run_index in (1, 2):
            _run(conn, f"r{run_index}", "01", "aaa1111aaaa1111", "no durations")
            _results(conn, f"r{run_index}", None, {0} if run_index == 1 else set())
        rows = _rows(_ledger(conn))
    finally:
        conn.close()
    assert len(rows) == 1
    assert rows[0][6] == "5"  # flake_rate still measured
    assert rows[0][7] == "", "p95 is blank, never 0"


def test_quality_reports_are_registered() -> None:
    listed = reports.list_reports()
    assert "release-ledger" in listed and "defect-density" in listed
