"""Falsifiers for the blob set a run records: the one column three instruments read.

`run_blobs` held no row for any real run until this lane measured which step stopped: the probe
runs on every observed run, but it records only paths whose worktree content *differs from HEAD*,
so a clean run's honest answer is the empty set and the lake writes nothing -- and nothing on
screen said so. These pin the case that must write, the case that must stay absent, the cap, and
the printed line. Split from `test_visibility_lake.py` when that file reached its size budget.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TOOL_DIR = ROOT / "tools"
sys.path.insert(0, str(ROOT))

from tools.test_visibility import lake, runner_common, worktree_blobs  # noqa: E402

# pyrefly: ignore[missing-import] - a sibling test module, resolved by pytest's package import
from tools.test_visibility.tests.test_visibility_lake import query_one, seed_run  # noqa: E402


@pytest.fixture()
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A private lake per test, the same fixture `test_visibility_lake.py` uses."""
    runs = tmp_path / "runs"
    monkeypatch.setenv("VISIBILITY_HOME", str(runs))
    return runs


def _git_repo(path: Path) -> Path:
    """A one-commit repository, so the git probes answer real ids instead of nothing."""
    path.mkdir(parents=True)
    (path / "a.txt").write_text("base\n", encoding="utf-8")
    for args in (
        ["git", "init", "-q"],
        ["git", "add", "-A"],
        [
            "git",
            "-c",
            "user.email=pilot@example.invalid",
            "-c",
            "user.name=Pilot",
            "commit",
            "-qm",
            "base subject",
        ],
    ):
        subprocess.run(args, cwd=path, check=True, capture_output=True)
    return path


def _recorded_run(base: Path, run_id: str, blobs: dict[str, str | None] | None) -> Path:
    """`seed_run` whose snapshot records (or records nothing about) worktree content."""
    run_dir = seed_run(base, run_id)
    snapshot = json.loads((run_dir / "snapshot.json").read_text(encoding="utf-8"))
    if blobs is not None:
        snapshot["git"]["dirty"] = True
        snapshot["git"]["worktree_blobs"] = blobs
    (run_dir / "snapshot.json").write_text(json.dumps(snapshot), encoding="utf-8")
    return run_dir


def test_a_run_that_recorded_worktree_content_writes_one_row_per_path(
    tmp_path: Path, home: Path
) -> None:
    edited = "1" * 40
    run_dir = _recorded_run(
        tmp_path / "recorded",
        "20260103T100000-0000c001",
        {"tests/test_a.py": edited, "src/gone.py": None},
    )
    assert lake.ingest_run(run_dir) == "20260103T100000-0000c001"
    conn = lake.connect(read_only=True)
    try:
        assert sorted(conn.execute("SELECT path, blob FROM run_blobs").fetchall()) == [
            ("src/gone.py", None),
            ("tests/test_a.py", edited),
        ]
        # The edge all three instruments join on: an executed file, by content.
        edges = query_one(
            conn,
            "SELECT COUNT(DISTINCT b.path) FROM run_blobs b"
            " JOIN test_results t ON t.run_id = b.run_id AND t.file = b.path",
        )
        assert edges[0] == 1
    finally:
        conn.close()


def test_a_run_that_recorded_nothing_writes_no_blob_rows(tmp_path: Path, home: Path) -> None:
    """Absence must stay absence: a pre-ADR-0192 run's silence is `unknown`, not `clean`."""
    run_dir = _recorded_run(tmp_path / "absent", "20260103T100000-0000c002", None)
    assert lake.ingest_run(run_dir) == "20260103T100000-0000c002"
    conn = lake.connect(read_only=True)
    try:
        assert query_one(conn, "SELECT COUNT(*) FROM run_blobs")[0] == 0
        # ...and the run itself is still in the lake, so the silence is one run's, not a miss.
        assert query_one(conn, "SELECT COUNT(*) FROM runs")[0] == 1
    finally:
        conn.close()


def test_a_clean_tree_records_an_empty_overlay_and_the_run_line_says_so(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path / "clean")
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    snapshot = runner_common.write_snapshot(run_dir, cwd=repo)
    assert snapshot["git"]["worktree_blobs"] == {}
    assert runner_common.blobs_note(run_dir) == "blobs: 0 recorded (clean tree)"


def test_the_overlay_names_the_edit_and_its_blob_is_the_worktree_content(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path / "dirty")
    (repo / "a.txt").write_text("edited\n", encoding="utf-8")
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    snapshot = runner_common.write_snapshot(run_dir, cwd=repo)
    recorded = snapshot["git"]["worktree_blobs"]
    assert isinstance(recorded, dict) and list(recorded) == ["a.txt"]
    hashed = subprocess.run(
        ["git", "-C", str(repo), "hash-object", "a.txt"], capture_output=True, text=True, check=True
    ).stdout.strip()
    assert recorded["a.txt"] == hashed
    assert runner_common.blobs_note(run_dir) == "blobs: 1 recorded"


def test_the_blob_set_is_capped_and_an_over_cap_tree_records_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Over the cap the overlay is `None`, never the pairs that fitted: a truncated overlay
    would let `verdict_lake.measured_paths` fall back to the run's sha for a path the run had
    edited, which is the gate blessing a tree nobody has."""
    repo = _git_repo(tmp_path / "big")
    monkeypatch.setattr(worktree_blobs, "MAX_WORKTREE_BLOBS", 1)
    (repo / "a.txt").write_text("changed\n", encoding="utf-8")
    (repo / "b.txt").write_text("new\n", encoding="utf-8")
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    snapshot = runner_common.write_snapshot(run_dir, cwd=repo)
    assert snapshot["git"]["worktree_blobs"] is None
    assert snapshot["git"]["worktree_blobs_over_cap"] == 2
    assert runner_common.blobs_note(run_dir) == "blobs: none (2 paths differ, over the cap of 1)"


def test_the_run_line_carries_the_blob_clause_and_unknown_is_never_zero(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    summary = {"verdict": "green", "wall_ms": 1234}
    assert runner_common.run_line("rid", summary, run_dir) == "rid green 1234ms blobs: unknown"
    (run_dir / "snapshot.json").write_text(
        json.dumps({"git": {"worktree_blobs": {"tests/a.py": "1" * 40}}}), encoding="utf-8"
    )
    assert runner_common.run_line("rid", summary, run_dir) == "rid green 1234ms blobs: 1 recorded"
    # A snapshot from before the field, a truncated one, and a git that could not answer all
    # answer `unknown`: none of them is a clean tree.
    (run_dir / "snapshot.json").write_text(json.dumps({"git": {"dirty": True}}), encoding="utf-8")
    assert runner_common.blobs_note(run_dir) == "blobs: unknown"
    (run_dir / "snapshot.json").write_text(json.dumps({"git": {"worktree_blobs": None}}))
    assert runner_common.blobs_note(run_dir) == "blobs: unknown"
