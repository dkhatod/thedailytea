"""A claim whose lane died: what `--prune` takes, what it keeps, and the witnesses it needs.

`make lanes --check evidence/recovery/MAP.md` printed "claimed by recovery since 12:13" for a lane
the watchdog had killed, because `owner()` records the nearest non-wrapper ancestor and every
subagent of one session records the *same* harness pid. The pid was alive; the lane was not. So a
prune needs witnesses, prints the age of every claim it takes, and prints its reasoning for every
claim it keeps. Fixtures are `lanes_harness`'s: one ledger-in-a-tmp-repo and one `run()`.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))
sys.path.insert(0, str(SCRIPTS / "tests"))  # the shared fixture, not a package

import lanes_ledger as ledger  # noqa: E402  # pyrefly: ignore[missing-import]
from lanes_harness import (  # noqa: E402  # pyrefly: ignore[missing-import]
    FOREIGN,
    X,
    Y,
    git,
    ledger_dir,
    repo,
    run,
    write_claim,
)

# --- 4. it forgets ----------------------------------------------------------


def dead_lane(
    root: Path, lane: str = "recovery", minutes_ago: float = 62, pid: int = 9_999_999
) -> Path:
    return write_claim(root, lane, (X,), minutes_ago=minutes_ago, pid=pid)


def test_an_expired_claim_frees_the_path_and_prune_removes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), minutes_ago=ledger.DEFAULT_TTL_MIN + 10)

    code, out, _ = run(capsys, "--check", X)
    pruned, prune_out, _ = run(capsys, "--prune")
    listed, list_out, _ = run(capsys)

    assert code == 0, "an expired claim does not hold the path"
    assert "free:" in out and "stale claim by lane-b" in out
    assert "make lanes ARGS=--prune" in out, "the free answer says how to tidy it"
    assert pruned == 0 and "pruned lane-b: 100 min, age over the 90 min TTL" in prune_out
    assert "pruned 1 stale claim(s)" in prune_out
    assert not (ledger_dir(root) / "lane-b.json").exists()
    assert listed == 0 and list_out.strip().endswith("no claims")


def test_a_claim_whose_session_is_gone_reads_stale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), pid=9_999_999)  # no such process
    write_claim(root, "lane-c", (Y,), pid=9_999_999, host="another-machine")

    dead, dead_out, _ = run(capsys, "--check", X)
    foreign, foreign_out, _ = run(capsys, "--check", Y)

    assert dead == 0 and "stale claim by lane-b" in dead_out
    assert "pid 9999999 gone" in dead_out, "the reason a claim is stale, not only that it is"
    assert foreign == 1, "another machine's claim cannot be judged from this one"
    assert "lane-c" in foreign_out


def test_a_claim_just_under_the_ttl_still_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), minutes_ago=ledger.DEFAULT_TTL_MIN - 5, pid=FOREIGN)
    write_claim(root, "lane-c", (Y,), pid=FOREIGN)

    code, out, _ = run(capsys, "--check", X)

    assert code == 1 and "claimed by lane-b" in out


def test_the_ttl_is_a_choice_not_a_constant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), minutes_ago=10, pid=FOREIGN)

    code, out, _ = run(capsys, "--check", X, "--ttl", "5")

    assert code == 0 and "stale claim by lane-b" in out


# --- 7. pruning a lane that died (measured 14 Dec: 1 h 2 min after the watchdog) ------------


def test_prune_prints_the_briefs_62_minute_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The measured case, reproduced: a dead lane, 62 minutes, both witnesses named."""
    root = repo(tmp_path, monkeypatch)
    dead_lane(root)

    code, out, _ = run(capsys, "--prune")

    assert code == 0
    assert "pruned recovery: 62 min, no process, no commit" in out, out
    assert "pruned 1 stale claim(s)" in out
    assert not (ledger_dir(root) / "recovery.json").exists()


def test_a_dry_run_prints_would_prune_and_removes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    dead_lane(root)

    code, out, _ = run(capsys, "--prune", "--dry-run")

    assert code == 0
    assert "would prune recovery: 62 min, no process, no commit" in out, out
    assert "pruned " not in out.replace("would prune ", "")
    assert "dry run: nothing removed" in out
    assert (ledger_dir(root) / "recovery.json").exists(), "a dry run is a promise, not a deletion"


def test_a_shared_pid_alone_is_not_a_death_and_the_budget_decides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every subagent of one session records the same harness pid, so it proves nothing.

    Sixteen claims shared pid 89513 on 14 Dec, and `alive(89513)` was true hours after those lanes
    died. A lane in its first hour therefore keeps its claim: silence must last the whole budget.
    """
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "recovery", (X,), minutes_ago=62, pid=os.getpid())
    write_claim(root, "capacity", (Y,), minutes_ago=62, pid=os.getpid())

    default_code, default_out, _ = run(capsys, "--prune", "--dry-run")
    lower_code, lower_out, _ = run(capsys, "--prune", "--window", "60", "--dry-run")

    assert default_code == 0 and "would prune" not in default_out, (
        "a lane quiet for 62 of its 90 minutes is still inside the budget"
    )
    assert "younger than the 90 min budget" in default_out, default_out
    assert lower_code == 0
    assert "would prune recovery: 62 min, no process of its own, no commit" in lower_out, lower_out


def test_an_expired_clock_is_enough_and_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    dead_lane(root, minutes_ago=ledger.DEFAULT_TTL_MIN + 10)

    code, out, _ = run(capsys, "--prune")

    assert code == 0 and "pruned recovery: 100 min, age over the 90 min TTL" in out, out


def test_prune_keeps_a_lane_that_committed_inside_the_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    dead_lane(root)
    (root / X).write_text("work\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "the lane was writing, not dead")

    code, out, _ = run(capsys, "--prune")

    assert code == 0 and "would prune" not in out and "pruned recovery" not in out
    assert "commit" in out, "the lane stayed because a commit proves it was working"
    assert (ledger_dir(root) / "recovery.json").exists()


def test_prune_never_removes_the_lane_that_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    dead_lane(root, lane="mine")
    dead_lane(root, lane="theirs")

    code, out, _ = run(capsys, "--prune", "--lane", "mine")

    assert code == 0
    assert "pruned theirs" in out and "pruned mine" not in out
    assert (ledger_dir(root) / "mine.json").exists()
    assert not (ledger_dir(root) / "theirs.json").exists()
