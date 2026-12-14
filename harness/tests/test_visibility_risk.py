"""Seeded-lake falsifiers for the risk heatmap and the churn it multiplies.

The heatmap exists to answer one question — where should the next hour of
testing effort go — so the claims that matter are the ordering (a file that
keeps changing and that no test executes ranks above a large well-covered
one), the three inputs it multiplies (churn, thin coverage, failure history),
and the honest absences: a factor that was never measured prints empty and
never 0. Churn ingest is proved with an injected `git log` transcript, so no
test shells out to the real repository or reads its history.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import datetime
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake, lake_churn, reports  # noqa: E402
from tdt_test_visibility.reports_sql import REPORTS  # noqa: E402

# Shared lake seeding, loaded by path (see test_visibility_reports.py): the
# schema comes from lake.ensure_schema, never a hand-copied DDL.
_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_row = _seedutil.insert_row
seed_conn = _seedutil.seed_conn

HOT = "backend/app/curated/flow/book.py"
THIN = "backend/app/api/tea.py"
STABLE = "backend/app/core/cache.py"
GONE = "backend/app/legacy/retired.py"
FRONTEND = "frontend/src/lib/thing.ts"

THIN_TEST = "backend/tests/test_api.py::test_tea"
STABLE_TEST = "backend/tests/test_cache.py::test_cache"

RUN_OK = "cov-pytest-ok"
RUN_FAILED = "cov-pytest-failed"
RUN_VITEST = "cov-vitest-later"


def _churn_log(counts: dict[str, int]) -> str:
    """A `git log --name-only --pretty=format:%H%x00%cI` transcript.

    Newest first, exactly as git prints it: a commit line per commit, then the
    paths it touched. A path with n commits appears in the n newest ones.
    """
    lines: list[str] = []
    for commit in range(max(counts.values())):
        lines.append(f"{commit:040x}\x002026-12-{commit + 1:02d}T10:00:00+00:00")
        lines.extend(path for path, count in counts.items() if count > commit)
    return "\n".join(lines) + "\n"


def _coverage(conn, run_id: str, nodeid: str, source_file: str, lines: list[int]) -> None:
    insert_row(
        conn,
        "test_coverage",
        run_id=run_id,
        nodeid=nodeid,
        source_file=source_file,
        line_ranges=lines,
        sha="0" * 64,
        runner="pytest",
    )


def _result(conn, run_id: str, nodeid: str, outcome: str) -> None:
    insert_row(
        conn,
        "test_results",
        run_id=run_id,
        nodeid=nodeid,
        file=nodeid.split("::")[0],
        outcome=outcome,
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


def _by_file(markdown: str) -> dict[str, list[str]]:
    return {row[0]: row for row in _table_rows(markdown)}


@pytest.fixture()
def hot_lake(tmp_path: Path):
    """Three source files whose churn, coverage and failures disagree.

    HOT changes most and no test executed a single line of it. THIN changes
    less but its only test fails. STABLE is the big, well-covered file every
    other fix should wait behind. GONE was deleted after its commits landed,
    and FRONTEND out-churns every backend file — so a normalisation taken
    before the backend/app filter, or a ghost kept in the churn table, hands
    the top row to a file nobody should test.
    """
    root = tmp_path / "repo"
    counts = {HOT: 9, THIN: 3, STABLE: 1, GONE: 12, FRONTEND: 20}
    for path in counts:
        if path == GONE:
            continue  # deleted after its commits: a ghost, not a target
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).touch()
    conn = seed_conn(tmp_path / "risk.duckdb")
    lake.ingest_churn(
        root=root, git=lambda _root, _since: _churn_log(counts), conn=conn, refresh_hours=0
    )
    insert_row(
        conn,
        "coverage_runs",
        run_id=RUN_OK,
        ok=True,
        collected_at=datetime(2026, 12, 10, 4, 0),
        runner="pytest",
    )
    # Two newer coverage runs claim HOT is covered: a later *failed* pytest run
    # and a later ok *vitest* one. Neither decides lines covered.
    insert_row(
        conn,
        "coverage_runs",
        run_id=RUN_FAILED,
        ok=False,
        collected_at=datetime(2026, 12, 13, 4, 0),
        runner="pytest",
    )
    insert_row(
        conn,
        "coverage_runs",
        run_id=RUN_VITEST,
        ok=True,
        collected_at=datetime(2026, 12, 12, 4, 0),
        runner="vitest",
    )
    _coverage(conn, RUN_OK, THIN_TEST, THIN, [10, 11])
    _coverage(conn, RUN_OK, STABLE_TEST, STABLE, [1, 200])
    _coverage(conn, RUN_FAILED, "backend/tests/test_book.py::test_book", HOT, [1, 400])
    _coverage(conn, RUN_VITEST, "frontend/src/lib/thing.test.ts", HOT, [1, 500])
    _result(conn, RUN_OK, THIN_TEST, "failed")
    _result(conn, "run-2", THIN_TEST, "failed")
    _result(conn, "run-3", THIN_TEST, "failed")
    _result(conn, RUN_OK, STABLE_TEST, "passed")
    yield conn
    conn.close()


def test_risk_heatmap_puts_churning_uncovered_failing_first(hot_lake) -> None:
    md = reports.run_report("risk-heatmap", conn=hot_lake)
    rows = _table_rows(md)
    assert [row[0] for row in rows] == [HOT, THIN, STABLE], "attention order, not severity"
    hot = _by_file(md)[HOT]
    assert hot[1:] == [  # commits, tests_touching, lines_covered, failures, risk
        "9",
        "0",
        "0",
        "0",
        "1",  # max churn x full thinness (1/(1+0)) x no failure history
    ]
    thin = _by_file(md)[THIN]
    assert thin[1:] == ["3", "1", "2", "3", "0.22"]
    # A measured near-zero prints as 0 through the shared 2-decimal formatter;
    # an *unmeasured* factor prints as an empty cell (asserted below).
    assert _by_file(md)[STABLE][1:] == ["1", "1", "200", "0", "0"]


def test_risk_heatmap_ignores_ghosts_and_other_desks(hot_lake) -> None:
    """A deleted path and a frontend file are never rows of this report."""
    seen = set(_by_file(reports.run_report("risk-heatmap", conn=hot_lake)))
    assert seen == {HOT, THIN, STABLE}
    assert GONE not in seen and FRONTEND not in seen


def test_risk_heatmap_without_churn_leaves_risk_unmeasured(tmp_path: Path) -> None:
    """No churn ingest yet: commits and risk are empty, never an invented 0."""
    conn = seed_conn(tmp_path / "no-churn.duckdb")
    insert_row(
        conn,
        "coverage_runs",
        run_id=RUN_OK,
        ok=True,
        collected_at=datetime(2026, 12, 10, 4, 0),
        runner="pytest",
    )
    _coverage(conn, RUN_OK, THIN_TEST, THIN, [10, 11])
    _result(conn, RUN_OK, THIN_TEST, "passed")
    try:
        md = reports.run_report("risk-heatmap", conn=conn)
    finally:
        conn.close()
    rows = _table_rows(md)
    assert [row[0] for row in rows] == [THIN]
    assert rows[0][1:] == ["", "1", "2", "0", ""], "churn absent -> risk absent"


def test_risk_heatmap_without_coverage_leaves_coverage_unmeasured(
    tmp_path: Path,
) -> None:
    """Churn without an ok pytest coverage run: no invented 0 lines covered."""
    root = tmp_path / "repo"
    (root / HOT).parent.mkdir(parents=True)
    (root / HOT).touch()
    conn = seed_conn(tmp_path / "no-coverage.duckdb")
    lake.ingest_churn(
        root=root, git=lambda _root, _since: _churn_log({HOT: 9}), conn=conn, refresh_hours=0
    )
    try:
        md = reports.run_report("risk-heatmap", conn=conn)
    finally:
        conn.close()
    rows = _table_rows(md)
    assert [row[0] for row in rows] == [HOT]
    assert rows[0][1:] == ["9", "", "", "", ""], "coverage absent -> risk absent"


def test_risk_heatmap_empty_lake_names_the_two_ingests(tmp_path: Path) -> None:
    conn = seed_conn(tmp_path / "empty.duckdb")
    try:
        md = reports.run_report("risk-heatmap", conn=conn)
    finally:
        conn.close()
    assert "0 rows matched" in md
    assert "observe ingest" in md and "coverage" in md  # names the switches


def test_risk_heatmap_is_registered_and_says_what_it_ranks() -> None:
    assert "risk-heatmap" in REPORTS
    assert "risk-heatmap" in reports.list_reports()
    spec = REPORTS["risk-heatmap"]
    assert spec.columns == (
        "source_file",
        "commits",
        "tests_touching",
        "lines_covered",
        "failures",
        "risk",
    )
    description = spec.description.lower()
    assert "attention" in description and "not severity" in description
    assert "0 covered lines" in description  # the by-construction top row is stated


def test_ingest_churn_counts_commits_and_keeps_the_newest_commit(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    for path in (HOT, FRONTEND):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).touch()
    log = (
        f"{1:040x}\x002026-12-13T10:00:00+00:00\n{HOT}\n{FRONTEND}\n"
        f"{2:040x}\x002026-12-01T09:30:00-05:00\n{HOT}\n"
        f"{3:040x}\x002026-11-20T12:00:00+00:00\n{FRONTEND}\n"
    )
    seen: list[tuple[Path, str]] = []

    def fake_git(git_root: Path, since: str) -> str:
        seen.append((git_root, since))
        return log

    conn = seed_conn(tmp_path / "churn.duckdb")
    try:
        result = lake.ingest_churn(root=root, conn=conn, git=fake_git, refresh_hours=0)
        rows = {
            row[0]: row[1:]
            for row in conn.execute(
                "SELECT source_file, commits, last_sha, last_at FROM file_churn ORDER BY 1"
            ).fetchall()
        }
        # A second, shorter transcript replaces the view instead of adding to it.
        lake.ingest_churn(
            root=root,
            conn=conn,
            git=lambda _root, _since: f"{4:040x}\x002026-12-14T08:00:00+00:00\n{HOT}\n",
            refresh_hours=0,
        )
        replaced = conn.execute("SELECT source_file, commits FROM file_churn").fetchall()
    finally:
        conn.close()
    assert result == {"status": "refreshed", "files": 2}
    assert seen == [(root, "90 days ago")]  # the documented window, passed through once
    assert rows[HOT] == (2, f"{1:040x}", datetime(2026, 12, 13, 10, 0))
    # git log is newest first: the *first* commit seen is the last to touch it.
    assert rows[FRONTEND] == (2, f"{1:040x}", datetime(2026, 12, 13, 10, 0))
    assert replaced == [(HOT, 1)], "churn is a materialised view, not history"


def test_ingest_churn_without_git_skips_instead_of_crashing(tmp_path: Path) -> None:
    conn = seed_conn(tmp_path / "churn.duckdb")
    try:
        result = lake.ingest_churn(
            root=tmp_path, conn=conn, git=lambda _root, _since: None, refresh_hours=0
        )
        rows = conn.execute("SELECT count(*) FROM file_churn").fetchone()
    finally:
        conn.close()
    assert result["status"] == "skipped"
    assert rows == (0,)  # nothing invented, nothing destroyed


def _now() -> str:
    """A naive-UTC stamp of now, the shape the ingest index records."""
    from datetime import UTC

    return datetime.now(UTC).replace(tzinfo=None).isoformat()


def test_ingest_churn_refreshes_at_most_once_a_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A recorded refresh suppresses the next git call: observed runs stay cheap."""
    from tdt_test_visibility import lake as lake_module

    monkeypatch.setattr(lake_module, "_load_ingest_index", lambda: {"_churn_at": _now()})
    monkeypatch.setattr(
        lake_module, "_save_ingest_index", lambda _index: pytest.fail("nothing to record")
    )

    def git_must_not_run(_root: Path, _since: str) -> str:
        raise AssertionError("git log must not run inside the refresh window")

    result = lake.ingest_churn(root=tmp_path, conn=None, git=git_must_not_run)
    assert result["status"] == "skipped"


def test_churn_ingest_is_reachable_through_the_lake_module() -> None:
    """`lake.ingest_churn` is the one name the CLI and the report callers use."""
    assert lake.ingest_churn is lake_churn.ingest_churn


def test_auto_ingest_asks_for_churn_and_survives_its_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The post-run upkeep refreshes churn; a churn failure is only a warning."""
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(tmp_path / "vis"))
    from tdt_test_visibility import cli

    monkeypatch.setattr(lake, "ingest_all_pending", lambda: [])
    asked: list[str] = []

    def boom(*_args: object, **_kwargs: object) -> dict[str, object]:
        asked.append("churn")
        raise RuntimeError("git vanished")

    monkeypatch.setattr(lake, "ingest_churn", boom)
    cli._auto_ingest()  # an observed run's exit code is never churn's
    assert asked == ["churn"]
    assert "churn refresh skipped" in capsys.readouterr().err


def test_ingest_command_refreshes_churn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`observe ingest` is the nightly refresh path; it must ask for churn."""
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(tmp_path / "vis"))
    from tdt_test_visibility import cli

    asked: list[str] = []
    monkeypatch.setattr(
        lake, "ingest_churn", lambda *_a, **_k: asked.append("churn") or {"files": 0}
    )
    assert cli._ingest_command([]) == 0
    assert asked == ["churn"]
