"""Coverage that survives `git gc`: a run covers a landing only while its sha is reachable.

The failure this file prevents is the one that outlived every other rule in the instrument: a rate
built on a sha no ref reaches. `merge-base --is-ancestor` still answers for such an object, so it
covers every landing under it, and the next `git gc` deletes the object and the coverage both. A
rate that disappears is worse than `NOT MEASURED`, because someone quotes it in between.
"""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from life_sources import (  # noqa: E402  # pyrefly: ignore[missing-import]
    cover,
    reachability,
    read_flips,
    read_runs,
)
from lifefix import event, moment, page_for  # noqa: E402  # pyrefly: ignore[missing-import]

from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]

# --- the lake seam, against a real duckdb -----------------------------------


def lake_with(tmp_path: Path, observations: list[tuple[str, int, str, str]]) -> Path:
    """A lake at the path `VISIBILITY_HOME` resolves to, holding one node's outcomes."""
    duckdb = pytest.importorskip("duckdb")
    path = tmp_path / "visibility.duckdb"
    conn = duckdb.connect(str(path))
    conn.execute(
        "CREATE TABLE runs (run_id VARCHAR PRIMARY KEY, started_at TIMESTAMP, stage VARCHAR,"
        " exit_code INTEGER, verdict VARCHAR, passed INTEGER, failed INTEGER, skipped INTEGER,"
        " xfail INTEGER, host VARCHAR)"
    )
    conn.execute(
        "CREATE TABLE git_snapshots (run_id VARCHAR PRIMARY KEY, sha VARCHAR,"
        " branch VARCHAR, dirty BOOLEAN, subject VARCHAR, committed_at TIMESTAMP)"
    )
    conn.execute(
        "CREATE TABLE test_results (run_id VARCHAR, nodeid VARCHAR, file VARCHAR,"
        " line INTEGER, outcome VARCHAR, reason_code VARCHAR, signature VARCHAR)"
    )
    base = datetime(2026, 12, 14, 0, 0, tzinfo=UTC)
    for index, (node, hour, outcome, sha) in enumerate(observations):
        run_id = f"r{index}"
        failed = 1 if outcome == "failed" else 0
        conn.execute(
            "INSERT INTO runs VALUES (?, ?, 'verify-fast', 0, ?, ?, ?, 0, 0, 'h')",
            [run_id, base + timedelta(hours=hour), outcome, 1 - failed, failed],
        )
        conn.execute(
            "INSERT INTO git_snapshots VALUES (?, ?, 'lane/a', false, 's', ?)",
            [run_id, sha * 8, base + timedelta(hours=hour)],
        )
        conn.execute(
            "INSERT INTO test_results VALUES (?, ?, 't.py', 1, ?, NULL, NULL)",
            [run_id, node, outcome],
        )
    conn.close()
    return path


def test_the_lake_seam_finds_a_flip_and_refuses_a_first_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`passed` then `failed` is a regression; a node never seen green is a first red.

    The seam is `VISIBILITY_HOME`, the override the observer itself honours, so this test
    exercises the real SQL (`read_flips`) and never the real lake.
    """
    lake_with(
        tmp_path,
        [
            ("t.py::test_flip", 1, "passed", "a"),
            ("t.py::test_flip", 2, "failed", "b"),
            ("t.py::test_never_green", 2, "failed", "b"),
        ],
    )
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))

    flips, firsts = read_flips()

    assert [flip["node"] for flip in flips] == ["t.py::test_flip"]
    assert [first["node"] for first in firsts] == ["t.py::test_never_green"]


def test_a_gate_run_that_failed_is_not_a_lane_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The lane's green is a run that passed; a red run at the same branch is not one."""
    lake_with(tmp_path, [("t.py::test_x", 1, "failed", "a")])
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))

    runs = read_runs()

    assert [run["green"] for run in runs] == [False]


# --- coverage that survives `git gc` ----------------------------------------
#
# The failure this block prevents is the one that outlived every other rule here: a rate built on
# a sha no ref reaches. `merge-base --is-ancestor` still answers for such an object, so it covers
# every landing under it, and the next `git gc` deletes the object and the coverage both. A rate
# that disappears is worse than NOT MEASURED, because someone quotes it in between.


def git_in(tree: Path, *args: str) -> str:
    """One git call in a fixture repo: real objects, so reachability is measured, not mocked."""
    return str(
        proc_run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=tree,
            env={"PATH": os.environ.get("PATH", ""), "HOME": str(tree)},
            timeout=60,
        ).stdout
    )


def repo_with(tmp_path: Path, count: int) -> tuple[Path, list[str]]:
    """A real repository of `count` linear commits, and their shas in order."""
    tree = tmp_path / "repo"
    tree.mkdir()
    git_in(tree, "init", "-q")
    shas = []
    for index in range(count):
        (tree / "f.txt").write_text(str(index), encoding="utf-8")
        git_in(tree, "add", "f.txt")
        git_in(tree, "commit", "-q", "-m", f"c{index}")
        shas.append(git_in(tree, "rev-parse", "HEAD").strip())
    return tree, shas


def test_reachability_separates_a_live_sha_from_a_deleted_one(tmp_path: Path) -> None:
    """Three states, because a wrong sha and a collected object are different failures."""
    tree, (live, dropped) = repo_with(tmp_path, 2)
    git_in(tree, "reset", "-q", "--hard", live)

    fate = reachability(tree, [live, dropped, "f" * 40])

    assert fate[live] == "reachable"
    assert fate[dropped] == "unreachable"  # still in the object database: ancestry answers for it
    assert fate["f" * 40] == "absent"  # what the same sha becomes after `git gc`


def test_a_gate_run_at_the_landing_is_gate_and_a_later_run_is_lake(tmp_path: Path) -> None:
    """The two rules, named apart: a run *at* the merge sha is stronger than a run above it."""
    tree, (first, second) = repo_with(tmp_path, 2)
    at = datetime(2026, 12, 14, 0, 0, tzinfo=UTC)
    merges = [
        {"merge_sha": first, "ts": at.timestamp(), "subject": "land(lane/a): one — 1 commit"},
        {"merge_sha": second, "ts": at.timestamp(), "subject": "land(lane/b): two — 1 commit"},
    ]
    later = [{"sha": second, "started_at": at + timedelta(hours=1)}]

    graded = cover(merges, later, {second: "reachable"}, tree)

    assert [item["covered_by"] for item in graded] == ["lake", "gate"]


@pytest.mark.parametrize("fate", ["unreachable", "absent"])
def test_a_run_the_next_gc_deletes_covers_nothing(tmp_path: Path, fate: str) -> None:
    """Coverage that names a disappearing object is not coverage; the landing stays unknown."""
    tree, (first, second) = repo_with(tmp_path, 2)
    at = datetime(2026, 12, 14, 0, 0, tzinfo=UTC)
    merges = [
        {"merge_sha": first, "ts": at.timestamp(), "subject": "land(lane/a): one — 1 commit"},
        {"merge_sha": second, "ts": at.timestamp(), "subject": "land(lane/b): two — 1 commit"},
    ]
    later = [{"sha": second, "started_at": at + timedelta(hours=1)}]

    graded = cover(merges, later, {second: fate}, tree)

    assert [item["covered"] for item in graded] == [False, False]
    assert [item["covered_by"] for item in graded] == [None, None]
    assert [item["vanished"] for item in graded] == [True, True]


def test_a_covered_landing_whose_run_was_red_is_counted_not_hidden(tmp_path: Path) -> None:
    """`0 regressions / N covered` over red runs reads as a healthy tree; count it instead."""
    covered = [
        {
            "merge_sha": "9" * 8,
            "ts": moment(ago_hours=5).timestamp(),
            "subject": "land(lane/a): x — 1 commit",
            "covered": True,
            "covered_by": "gate",
            "covered_green": False,
        }
    ]
    row = event("landing.merged", moment(ago_hours=5), lane="a", merge_sha="9" * 8, branch="lane/a")

    text = "\n".join(page_for([row], covered=covered, tmp_path=tmp_path))

    assert "observed red 1" in text
