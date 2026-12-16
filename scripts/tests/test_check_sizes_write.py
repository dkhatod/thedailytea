"""`--write` records a split or a shrink, refuses a raise: `landing-6` wrote `pieces.py`
694 -> 701 into the budget, so a raise is now non-zero, nothing written, numbers named.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after SCRIPTS

NO_CLAIM = "no claim was made in this checkout"
# sha256 of the sorted recorded and written >= 50 names; a split or a new >= 50 file moves these
PINNED_ROWS_50 = "d34097cc716a3205a7c68f367ce324b18081d281676568c447cd4a5b7f0e02a0"
PINNED_WRITTEN_50 = "51fd1bdb9f07e7c05de3aa9c9a3fac386bdc2243a373d4e3f63474bdb3440f4a"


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

    # Directory filter: other_lane 120 over recorded 80 is a raise, refused; tiny (<50) gets none.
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
    """The legitimate shape: a split lowers the original, adds the new file, replaces stale <50."""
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

    # A recorded row under 50 is stale by rule, not a ceiling: --write replaces it.
    stale = "backend/tests/stale.py"
    write(repo, stale, 52)
    check_sizes.BUDGETS.write_text(json.dumps({**split, stale: 38}), encoding="utf-8")
    assert check_sizes.main(["--write", stale]) == 0
    assert budgets() == {**split, stale: 52}


def test_a_write_dry_run_on_the_real_tree_raises_no_recorded_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scratch only: the recorded delta is empty and both >= 50 name sets are pinned."""
    real = SCRIPTS / "size_budgets.json"
    recorded = json.loads(real.read_text())
    scratch = tmp_path / "size_budgets.json"
    scratch.write_text(real.read_text(), encoding="utf-8")
    monkeypatch.setattr(check_sizes, "BUDGETS", scratch)

    assert check_sizes.main(["--write"]) == 0
    written = json.loads(scratch.read_text())
    small = check_sizes.SMALL_FILE_LINES
    changed = {
        r: (o, written.get(r)) for r, o in recorded.items() if o >= small and written.get(r) != o
    }
    assert changed == {}  # no recorded >= 50 row raised, dropped, or lowered
    names = sorted(r for r, n in recorded.items() if n >= small)
    assert hashlib.sha256("\n".join(names).encode()).hexdigest() == PINNED_ROWS_50
    names = sorted(r for r, n in written.items() if n >= small)
    assert hashlib.sha256("\n".join(names).encode()).hexdigest() == PINNED_WRITTEN_50
