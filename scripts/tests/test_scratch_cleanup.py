"""The scratch cleanup helper and its pytest retention contract.

Fixtures are real temp trees only; no test ever points the helper at the machine's temp root.
"""

from __future__ import annotations

import os
import sys
import time
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import scratch_cleanup  # noqa: E402  # pyrefly: ignore[missing-import]

DEAD_PID = 9_999_999
HOUR = 3600.0


def make_run(root: Path, name: str, pid: int | None, *, age: float = 3 * HOUR) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    path = root / name
    path.mkdir()
    if pid is not None:
        (path / ".lock").write_text(str(pid))
    stamp = time.time() - age
    os.utime(path, (stamp, stamp))
    if (path / ".lock").is_file():
        os.utime(path / ".lock", (stamp, stamp))
    return path


def call(
    capsys: pytest.CaptureFixture[str],
    root: Path,
    temp: Path,
    *args: str,
) -> tuple[int, str]:
    code = scratch_cleanup.main(["--pytest-root", str(root), "--temp-root", str(temp), *args])
    out, err = capsys.readouterr()
    return code, out + err


def test_pyproject_retains_only_failed_tmp_paths_with_count_three() -> None:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    ini = config["tool"]["pytest"]["ini_options"]
    assert ini["tmp_path_retention_policy"] == "failed"
    assert ini["tmp_path_retention_count"] == 3


def test_dead_locks_remove_oldest_beyond_newest_three_only_after_apply(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "pytest-of-tester"
    temp = tmp_path / "temp"
    temp.mkdir()
    runs = [
        make_run(root, f"pytest-{number}", DEAD_PID, age=age * HOUR)
        for number, age in zip((100, 101, 102, 103, 104), (5, 4, 3, 2, 1), strict=True)
    ]

    code, out = call(capsys, root, temp)
    assert code == 0
    assert "dry-run" in out
    assert "REMOVE" in out and "pytest-100" in out and "pytest-101" in out
    assert "2 remove, 3 keep" in out
    assert all(path.is_dir() for path in runs)

    code, out = call(capsys, root, temp, "--dry-run")
    assert code == 0
    assert all(path.is_dir() for path in runs)

    code, out = call(capsys, root, temp, "--apply")
    assert code == 0
    assert not runs[0].exists() and not runs[1].exists()
    assert all(path.is_dir() for path in runs[2:])
    assert "2 removed, 3 kept" in out


def test_current_target_and_live_pid_are_kept_even_when_old(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "pytest-of-tester"
    temp = tmp_path / "temp"
    temp.mkdir()
    current = make_run(root, "pytest-100", DEAD_PID, age=6 * HOUR)
    removable = make_run(root, "pytest-101", DEAD_PID, age=5 * HOUR)
    make_run(root, "pytest-102", DEAD_PID, age=3 * HOUR)
    make_run(root, "pytest-103", DEAD_PID, age=2 * HOUR)
    make_run(root, "pytest-104", DEAD_PID, age=1 * HOUR)
    live = make_run(root, "pytest-105", os.getpid(), age=7 * HOUR)
    os.symlink(current, root / "pytest-current")

    code, out = call(capsys, root, temp, "--apply")

    assert code == 0
    assert current.is_dir(), "pytest-current's target is live by definition"
    assert live.is_dir(), "a lock naming this running process is alive"
    assert not removable.exists()
    assert "pytest-current" in out and "live pid" in out
    assert (root / "pytest-current").is_symlink()


def test_young_dead_dirs_outside_the_keep_set_are_not_touched(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "pytest-of-tester"
    temp = tmp_path / "temp"
    temp.mkdir()
    runs = [
        make_run(root, f"pytest-{number}", DEAD_PID, age=minutes * 60.0)
        for number, minutes in zip((100, 101, 102, 103), (10, 9, 8, 7), strict=True)
    ]

    code, out = call(capsys, root, temp, "--apply")

    assert code == 0
    assert "0 removed, 4 kept" in out
    assert all(path.is_dir() for path in runs)
    assert "young" in out


def test_foreign_entries_symlinks_and_missing_or_partial_locks_are_untouched(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "pytest-of-tester"
    temp = tmp_path / "temp"
    temp.mkdir()
    for number, age in zip((102, 103, 104), (3, 2, 1), strict=True):
        make_run(root, f"pytest-{number}", DEAD_PID, age=age * HOUR)
    notes = root / "notes"
    notes.mkdir()
    (notes / "keep.txt").write_text("keep")
    file_entry = root / "pytest-999"
    file_entry.write_text("not a dir")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_text("keep")
    symlink = root / "pytest-888"
    os.symlink(outside, symlink)
    lock_dir = make_run(root, "pytest-777", None, age=4 * HOUR)
    (lock_dir / ".lock").mkdir()
    empty_lock = make_run(root, "pytest-666", None, age=5 * HOUR)
    (empty_lock / ".lock").write_text("")
    bad_lock = make_run(root, "pytest-555", None, age=6 * HOUR)
    (bad_lock / ".lock").write_text("12x")
    no_lock = make_run(root, "pytest-444", None, age=7 * HOUR)
    for path in (lock_dir, empty_lock, bad_lock):
        stamp = time.time() - {"pytest-777": 4, "pytest-666": 5, "pytest-555": 6}[path.name] * HOUR
        os.utime(path, (stamp, stamp))

    code, out = call(capsys, root, temp, "--apply")

    assert code == 0
    assert "0 removed" in out
    for path in (notes, file_entry, symlink, outside, lock_dir, empty_lock, bad_lock, no_lock):
        assert path.exists(), path
    assert (outside / "keep.txt").read_text() == "keep"
    assert "unreadable lock" in out and "invalid lock" in out and "no lock" in out
    assert "symlink" in out


def test_exception_on_one_removal_does_not_abort_the_rest(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "pytest-of-tester"
    temp = tmp_path / "temp"
    temp.mkdir()
    runs = [
        make_run(root, f"pytest-{number}", DEAD_PID, age=age * HOUR)
        for number, age in zip((100, 101, 102, 103, 104), (5, 4, 3, 2, 1), strict=True)
    ]
    real_rmtree = scratch_cleanup.shutil.rmtree

    def flaky_rmtree(path: object, *args: object, **kwargs: object) -> None:
        if Path(str(path)).name == "pytest-100":
            raise PermissionError("locked")
        real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(scratch_cleanup.shutil, "rmtree", flaky_rmtree)

    code, out = call(capsys, root, temp, "--apply")

    assert code == 1
    assert runs[0].is_dir(), "the failed removal stays for a retry"
    assert not runs[1].exists(), "a later removal still runs"
    assert "FAILED" in out and "1 removed" in out and "1 failed" in out


def test_capacity_temp_dirs_are_age_gated_and_foreign_names_untouched(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "pytest-of-tester"
    root.mkdir()
    temp = tmp_path / "temp"
    temp.mkdir()
    old = temp / "tdt-capacity-old"
    old.mkdir()
    stamp = time.time() - 2 * 24 * HOUR
    os.utime(old, (stamp, stamp))
    young = temp / "tdt-capacity-young"
    young.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_text("keep")
    symlink = temp / "tdt-capacity-link"
    os.symlink(outside, symlink)
    other = temp / "notes"
    other.mkdir()
    os.utime(other, (stamp, stamp))
    file_entry = temp / "tdt-capacity-file"
    file_entry.write_text("not a dir")

    code, out = call(capsys, root, temp, "--apply")

    assert code == 0
    assert not old.exists()
    for path in (young, symlink, outside, other, file_entry):
        assert path.exists(), path
    assert "1 removed" in out


def test_pytest_root_not_named_for_pytest_refuses_before_writing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "somewhere-else"
    temp = tmp_path / "temp"
    temp.mkdir()
    run = make_run(root, "pytest-100", DEAD_PID, age=5 * HOUR)

    code, out = call(capsys, root, temp, "--apply")

    assert code == 2
    assert "refused" in out
    assert run.is_dir()
