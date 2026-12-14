"""A guarded run reaches the lake, and stays what it is: evidence that something ran.

`scripts/memguard.sh` writes one JSON line per run; `lake_receipts.ingest_receipts` folds it into
a `runs` row. The two halves that matter and each has a test: the fold is **idempotent** (an
ingest on every run, and on every `make tests`, must not multiply rows) and it writes **no
per-test rows**, which is the structural reason `make verdict` cannot read a receipt as an
executed owner test -- not a rule somebody has to remember.

Reverting `ingest_receipts` makes the first test fail by name; dropping the `test_results` half of
the contract (the temptation, to make a receipt look like a run) makes the second one fail.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness" / "bin"))

from tdt_test_visibility import common, lake, lake_receipts  # noqa: E402

ROW: dict[str, object] = {
    "ts": "2026-12-14T15:44:42Z",
    "seconds": 41,
    "peak_mb": 604,
    "cap_mb": 4000,
    "timeout_s": 600,
    "exit": 0,
    "sha": "abc1234def5678",
    "branch": "lane/test-shape",
    "dirty": False,
    "cmd": "uv run python scripts/pytest_counts.py harness/tests/test_gate.py -q ",
}


def a_receipts_file(tmp_path: Path, rows: list[dict[str, object]] | None = None) -> Path:
    path = tmp_path / "receipts.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows or [ROW]))
    return path


def a_lake() -> object:
    import duckdb

    conn = duckdb.connect(":memory:")
    lake.ensure_schema(conn)
    return conn


def test_one_receipt_becomes_one_run_row_with_its_numbers(tmp_path: Path) -> None:
    """Before this, a lane's suite run left no row at all: the lake could only say "no evidence"."""
    conn = a_lake()

    laid = lake_receipts.ingest_receipts(conn, a_receipts_file(tmp_path))

    assert laid == 1
    run = conn.execute(  # type: ignore[attr-defined]
        "SELECT stage, exit_code, verdict FROM runs"
    ).fetchall()
    assert run == [(lake_receipts.STAGE, 0, lake_receipts.VERDICT)], run
    git = conn.execute(  # type: ignore[attr-defined]
        "SELECT sha, branch, dirty FROM git_snapshots"
    ).fetchall()
    assert git == [(ROW["sha"], ROW["branch"], False)], git
    extra = json.loads(
        conn.execute("SELECT extra FROM env_snapshots").fetchone()[0]  # type: ignore[attr-defined]
    )
    assert extra["cmd"] == ROW["cmd"] and extra["peak_mb"] == 604 and extra["seconds"] == 41
    stamps = conn.execute(  # type: ignore[attr-defined]
        "SELECT started_at, finished_at FROM runs"
    ).fetchone()
    assert stamps[0] is not None and stamps[1] > stamps[0], stamps


def test_a_receipt_writes_no_per_test_rows_because_it_knows_none(tmp_path: Path) -> None:
    """The contract: a receipt is evidence that something ran, never evidence of what passed."""
    conn = a_lake()

    lake_receipts.ingest_receipts(conn, a_receipts_file(tmp_path))

    assert conn.execute("SELECT count(*) FROM test_results").fetchone()[0] == 0  # type: ignore[attr-defined]
    signatures = conn.execute("SELECT count(*) FROM signatures").fetchone()[0]  # type: ignore[attr-defined]
    assert signatures == 0, "a receipt states no failure, so it may not invent a signature"


def test_the_same_receipts_file_folds_once_however_often_it_is_read(tmp_path: Path) -> None:
    """`observe ingest` and `make tests` both fold: the second one must insert nothing."""
    conn = a_lake()
    path = a_receipts_file(tmp_path)

    first = lake_receipts.ingest_receipts(conn, path)
    second = lake_receipts.ingest_receipts(conn, path)

    assert (first, second) == (1, 0)
    assert conn.execute("SELECT count(*) FROM runs").fetchone()[0] == 1  # type: ignore[attr-defined]


def test_two_different_runs_are_two_rows(tmp_path: Path) -> None:
    """Idempotence is by content, not by file: a second run of the same command is its own row."""
    conn = a_lake()
    later: dict[str, object] = {**ROW, "ts": "2026-12-14T16:00:00Z", "exit": 1, "seconds": 3}

    lake_receipts.ingest_receipts(conn, a_receipts_file(tmp_path, [ROW, later]))

    assert conn.execute("SELECT count(*) FROM runs").fetchone()[0] == 2  # type: ignore[attr-defined]
    assert sorted(row[0] for row in conn.execute("SELECT exit_code FROM runs").fetchall()) == [  # type: ignore[attr-defined]
        0,
        1,
    ]


def test_a_half_written_line_is_skipped_and_read_whole_next_time(tmp_path: Path) -> None:
    """Two guards append at once, so the last line of a read can be torn. Skipped, not fatal."""
    conn = a_lake()
    path = tmp_path / "receipts.jsonl"
    path.write_text(json.dumps(ROW) + "\n" + '{"ts":"2026-12-14T16:0')

    assert lake_receipts.ingest_receipts(conn, path) == 1
    whole = json.dumps(ROW) + "\n" + json.dumps({**ROW, "ts": "2026-12-14T17:00:00Z"}) + "\n"
    path.write_text(whole)
    assert lake_receipts.ingest_receipts(conn, path) == 1


def test_a_missing_file_is_zero_rows_and_not_an_error(tmp_path: Path) -> None:
    assert lake_receipts.ingest_receipts(a_lake(), tmp_path / "absent.jsonl") == 0


def test_the_receipts_file_is_beside_the_run_dirs_the_observer_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One destination, `common.run_root()`, so the guard and the lake cannot disagree."""
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(tmp_path / "runs"))

    assert lake_receipts.receipts_path() == tmp_path / "runs" / "receipts.jsonl"


def test_a_receipt_whose_tree_it_could_not_inspect_says_so(tmp_path: Path) -> None:
    """`dirty: null` is "not known", and it must not be read as a clean tree."""
    conn = a_lake()

    lake_receipts.ingest_receipts(conn, a_receipts_file(tmp_path, [{**ROW, "dirty": None}]))

    assert conn.execute("SELECT dirty FROM git_snapshots").fetchone()[0] is None  # type: ignore[attr-defined]


def test_a_linked_worktree_reads_the_clone_it_came_from(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`git coworktree add` does not carry `.cache`, so a worktree started with an empty lake.

    Six `NOT MEASURED` rows in one lane's page were a lake that existed a directory away. The
    `.git` pointer file is the whole evidence that a directory is a linked worktree.
    """
    monkeypatch.delenv("TDT_VISIBILITY_HOME", raising=False)
    clone = tmp_path / "clone"
    (clone / ".git" / "worktrees" / "lane").mkdir(parents=True)
    linked = tmp_path / "wt-lane"
    linked.mkdir()
    (linked / ".git").write_text(f"gitdir: {clone / '.git' / 'worktrees' / 'lane'}\n")

    assert common.clone_root(linked) == clone
    assert common.clone_root(clone) == clone, "the main checkout is its own clone"


def test_the_checkout_with_the_lake_registers_itself_for_every_worktree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """First writer wins, and only a checkout that has a LAKE may write.

    The main checkout is not the answer on a machine with 120 worktrees: the lakes are wherever
    the lanes work, so the fact is recorded once in the shared git dir, beside `tea-lanes`.
    """
    monkeypatch.delenv("TDT_VISIBILITY_HOME", raising=False)
    clone = tmp_path / "clone"
    (clone / ".git" / "worktrees" / "lane").mkdir(parents=True)
    worker = tmp_path / "wt-worker"
    (worker / ".cache" / "tdt-visibility").mkdir(parents=True)
    (worker / ".cache" / "tdt-visibility" / "visibility.duckdb").write_text("")
    (worker / ".git").write_text(f"gitdir: {clone / '.git' / 'worktrees' / 'lane'}\n")

    assert common.shared_checkout(worker) == worker
    assert (clone / ".git" / common.POINTER).read_text().strip() == str(worker)
    assert common._recorded(worker) == worker, "a worktree with no lake of its own inherits it"


def test_a_worktree_with_no_lake_and_no_record_falls_back_to_the_clone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The fallback is honest and terminates: no lake, no record, so the clone's own path."""
    monkeypatch.delenv("TDT_VISIBILITY_HOME", raising=False)
    clone = tmp_path / "clone"
    (clone / ".git" / "worktrees" / "lane").mkdir(parents=True)
    linked = tmp_path / "wt-lane"
    linked.mkdir()
    (linked / ".git").write_text(f"gitdir: {clone / '.git' / 'worktrees' / 'lane'}\n")

    assert common.shared_checkout(linked) == clone
    assert not (clone / ".git" / common.POINTER).exists(), "an empty checkout registers nothing"
