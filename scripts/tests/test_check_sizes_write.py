"""`--write` records a split or a shrink, and refuses to raise a recorded budget.

`landing-6` wrote `pieces.py` 694 -> 701 into the budget, so growth read as named debt; a raise
is now refused mechanically: non-zero, nothing written, the file and both numbers named.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after SCRIPTS

NO_CLAIM = "no claim was made in this checkout"


def git(repo: Path, *args: str) -> None:
    done = proc.run(("git", "-c", "user.email=t@t", "-c", "user.name=t", *args), cwd=repo)
    assert done.ok, f"git {' '.join(args)} failed: {done.output}"


def make_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real git repository, wired in as the script's root, with no recorded budgets."""
    repo = tmp_path / "repo"
    (repo / "backend" / "tests").mkdir(parents=True)
    (repo / "scripts").mkdir()  # --write records into it, as in the real tree
    git(repo, "init", "-q")
    git(repo, "commit", "--allow-empty", "-qm", "init")
    monkeypatch.setattr(check_sizes, "ROOT", repo)
    monkeypatch.setattr(check_sizes, "BUDGETS", repo / "scripts" / "size_budgets.json")
    monkeypatch.setattr(check_sizes, "ledger_base", lambda: (None, NO_CLAIM))
    return repo


def write(repo: Path, rel: str, count: int) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"x{index} = {index}\n" for index in range(count)))


def budgets() -> dict[str, int]:
    return json.loads(check_sizes.BUDGETS.read_text())


def test_write_with_a_path_filter_leaves_other_budgets_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Re-recording one file must not absorb another lane's in-flight growth."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/mine.py", 60)
    write(repo, "backend/tests/other_lane.py", 120)
    check_sizes.BUDGETS.write_text(
        json.dumps({"backend/tests/other_lane.py": 80}), encoding="utf-8"
    )
    both = {"backend/tests/mine.py": 60, "backend/tests/other_lane.py": 80}

    assert check_sizes.main(["--write", "backend/tests/mine.py"]) == 0
    assert "1 file(s)" in capsys.readouterr().out  # the other lane's number, untouched
    assert budgets() == both

    # A directory names every file under it, so covering other_lane.py's 120 over the recorded
    # 80 is a raise and refused; back at 80 it records the rest, and a file under 50 lines is
    # named by it but still gets no budget.
    write(repo, "backend/tests/tiny.py", 20)
    with pytest.raises(SystemExit) as exit_info:
        check_sizes.main(["--write", "backend/tests"])
    assert exit_info.value.code != 0
    assert budgets() == both
    write(repo, "backend/tests/other_lane.py", 80)
    assert check_sizes.main(["--write", "backend/tests"]) == 0
    assert budgets() == both


def test_write_with_a_path_it_cannot_measure_fails_loudly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A typo in the filter must not record nothing and read as success."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "docs/note.md", 2)
    with pytest.raises(SystemExit) as exit_info:
        check_sizes.main(["--write", "docs"])
    assert "no file in scope" in str(exit_info.value)
    assert not check_sizes.BUDGETS.exists()


def test_write_refuses_to_raise_a_recorded_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The convention `landing-6` broke is now a guard: raise refused, file/old/new named."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/mine.py", 61)
    write(repo, "backend/tests/theirs.py", 120)
    check_sizes.BUDGETS.write_text(
        json.dumps({"backend/tests/mine.py": 60, "backend/tests/theirs.py": 80}),
        encoding="utf-8",
    )
    original = check_sizes.BUDGETS.read_text()
    with pytest.raises(SystemExit) as exit_info:
        check_sizes.main(["--write", "backend/tests/mine.py"])
    assert exit_info.value.code != 0
    assert "backend/tests/mine.py: recorded budget 60, now 61 lines" in capsys.readouterr().err
    assert check_sizes.BUDGETS.read_text() == original  # nothing was written

    # The whole-tree form checks every covered file, so another lane's raise refuses too.
    with pytest.raises(SystemExit) as exit_info:
        check_sizes.main(["--write"])
    assert exit_info.value.code != 0
    assert "backend/tests/theirs.py: recorded budget 80, now 120 lines" in capsys.readouterr().err
    assert "records a split or a shrink, never growth" in str(exit_info.value)
    assert check_sizes.BUDGETS.read_text() == original


def test_write_records_a_split_that_lowers_the_original_and_adds_the_new_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The legitimate shape: the original goes down, the new file gets its own size."""
    repo = make_repo(tmp_path, monkeypatch)
    nightly, lake = "backend/tests/nightly.py", "backend/tests/nightly_lake.py"
    write(repo, nightly, 782)
    write(repo, lake, 215)
    check_sizes.BUDGETS.write_text(json.dumps({nightly: 973}), encoding="utf-8")
    split = {nightly: 782, lake: 215}

    assert check_sizes.main(["--write", nightly, lake]) == 0
    assert budgets() == split
    # Equal to the recorded budget is accepted too; only a raise is refused.
    assert check_sizes.main(["--write", lake]) == 0
    assert budgets() == split


def test_a_write_dry_run_on_the_real_tree_raises_no_recorded_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The real table obeys the guard; the dry run writes only a scratch copy.

    The whole recorded -> written delta is asserted, not the rows the guard filters on:
    filtering with the implementation's own predicate (`old >= SMALL_FILE_LINES`) is a test
    that agrees with the code it checks. Under `SMALL_FILE_LINES` a recorded number is ignored
    by the gate (`check_sizes.py` falls back to the ceiling), so `--write` replaces a stale
    sub-50 row rather than ratcheting it, and refusing there would let one stale tiny entry
    block a whole-tree write. This tree's whole delta is pinned empty below: a stale sub-50
    row re-recorded past the rule's line, or any other increase, reds with both numbers named.
    The pin is exact, so no second increase can hide as "raises nothing".
    """
    real = SCRIPTS / "size_budgets.json"
    recorded = json.loads(real.read_text())
    scratch = tmp_path / "size_budgets.json"
    scratch.write_text(real.read_text(), encoding="utf-8")
    monkeypatch.setattr(check_sizes, "BUDGETS", scratch)

    assert check_sizes.main(["--write"]) == 0
    written = json.loads(scratch.read_text())
    increased = {r: (o, written[r]) for r, o in recorded.items() if written.get(r, 0) > o}
    # The whole delta is empty: 52 and 165 are recorded, so no recorded budget moved up.
    # A stale sub-50 row re-recorded at its measured size — past the rule's line, a live
    # ratchet the gate now counts — or any other increase names both numbers here and reds.
    # Nothing is filtered out of this assertion: the recorded -> written delta is compared whole.
    assert increased == {}
