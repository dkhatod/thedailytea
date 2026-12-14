"""A claim whose lane died, and the two spellings a claim may now use.

Split out of `test_lanes.py` when that file passed its 700-line budget: these two sections are the
ones that answer "is this claim alive?" and "what does this directory spell?", and both grew on
14 Dec from a measured defect. The fixtures are `test_lanes.py`'s, imported rather than copied, so
there is one ledger-in-a-tmp-repo and one `run()`.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))
SCRIPTS = TESTS.parent
sys.path.insert(0, str(SCRIPTS))

import lanes  # noqa: E402  # pyrefly: ignore[missing-import]
from test_lanes import (  # noqa: E402  # pyrefly: ignore[missing-import] - sibling fixture
    BASELINE_DATE,
    X,
    Y,
    git,
    ledger,
    repo,
    run,
    write_claim,
)

# --- 8. pruning a lane that died (measured 14 Dec: 1 h 2 min after the watchdog) -----------
#
# `make lanes --check evidence/recovery/MAP.md` printed "claimed by recovery since 12:13" for a
# lane the watchdog had killed, because `owner()` records the nearest non-wrapper ancestor and
# every subagent of one session records the *same* harness pid. The pid was alive; the lane was
# not. So a claim now needs witnesses before it is pruned, and every prune prints its age.


def dead_lane(root: Path, lane: str = "recovery", minutes_ago: float = 62, pid: int = 9_999_999) -> Path:
    return write_claim(root, lane, (X,), minutes_ago=minutes_ago, pid=pid)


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
    assert not (ledger(root) / "recovery.json").exists()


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
    assert (ledger(root) / "recovery.json").exists(), "a dry run is a promise, not a deletion"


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
    dead_lane(root, minutes_ago=lanes.DEFAULT_TTL_MIN + 10)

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
    assert (ledger(root) / "recovery.json").exists()


def test_prune_never_removes_the_lane_that_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    dead_lane(root, lane="mine")
    dead_lane(root, lane="theirs")

    code, out, _ = run(capsys, "--prune", "--lane", "mine")

    assert code == 0
    assert "pruned theirs" in out and "pruned mine" not in out
    assert (ledger(root) / "mine.json").exists()
    assert not (ledger(root) / "theirs.json").exists()


# --- 9. a directory and a glob claim what they name (three briefs were unfollowable) --------


def test_a_directory_claim_expands_to_its_files_and_prints_the_claim_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    (root / "backend" / "tests" / "test_one.py").write_text("")
    (root / "backend" / "tests" / "test_two.py").write_text("")

    code, out, err = run(capsys, "--claim", "backend/tests", "--lane", "lane-a")

    assert code == 0, err
    assert 'CLAIM="backend/tests/test_one.py backend/tests/test_two.py"' in out, out
    recorded = json.loads((ledger(root) / "lane-a.json").read_text())
    assert recorded["paths"] == ["backend/tests/test_one.py", "backend/tests/test_two.py"]


def test_a_glob_claim_expands_and_prints_what_matched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    (root / "backend" / "tests" / "test_three.py").write_text("")

    code, out, err = run(capsys, "--claim", "backend/tests/*.py", "--lane", "lane-a")

    assert code == 0, err
    assert 'CLAIM="backend/tests/test_three.py"' in out, out
    assert json.loads((ledger(root) / "lane-a.json").read_text())["paths"] == [
        "backend/tests/test_three.py"
    ]


def test_a_glob_that_matches_nothing_is_refused_with_the_pattern(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    code, _, err = run(capsys, "--claim", "backend/*.nope", "--lane", "lane-a")

    assert code == 2 and "matches no file" in err
    assert not ledger(root).exists()


def test_a_directory_over_the_cap_names_the_five_to_keep_and_the_overflow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    for index in range(7):
        (root / "backend" / "tests" / f"test_{index}.py").write_text("")

    code, _, err = run(capsys, "--claim", "backend/tests", "--lane", "lane-a")

    assert code == 2
    assert "2 over" in err, err
    assert "keep these 5:" in err
    assert "over the limit: backend/tests/test_5.py backend/tests/test_6.py" in err
    assert not ledger(root).exists(), "a refused claim writes nothing"
