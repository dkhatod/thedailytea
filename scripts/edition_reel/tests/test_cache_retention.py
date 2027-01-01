"""Retention and clearing for scripts/edition_reel/cache_retention.py: TTL, LRU, active safety, idempotence."""

from __future__ import annotations

import fcntl
import os
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import cache_retention as cr  # noqa: E402  # pyrefly: ignore[missing-import]

DAY = 86_400.0
KEY_A = "a" * 64
KEY_B = "b" * 64
KEY_C = "c" * 64
KEY_D = "d" * 64
KEY_E = "e" * 64


def age(path: Path, days: float) -> None:
    stamp = time.time() - days * DAY
    os.utime(path, (stamp, stamp))


def plan(root: Path, key: str, *, days: float, size: int = 64) -> Path:
    target = root / "plans" / f"{key}.pkl"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"p" * size)
    age(target, days)
    return target


def night(root: Path, key: str, *, days: float, size: int = 64) -> Path:
    target = root / "nights" / f"{key}.pkl"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"n" * size)
    age(target, days)
    return target


def entry(root: Path, key: str, *, days: float, size: int = 64) -> Path:
    folder = root / key
    folder.mkdir(parents=True, exist_ok=True)
    payload = folder / "day-2026-11-28.json"
    payload.write_bytes(b"e" * size)
    age(payload, days)
    age(folder, days)
    return folder


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str]:
    code = cr.main(list(args))
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def test_default_policy_is_bounded_and_env_configurable(monkeypatch: pytest.MonkeyPatch) -> None:
    assert cr.DEFAULT_TTL_DAYS == 14.0
    assert cr.DEFAULT_MAX_BYTES == 2 * 1024**3
    monkeypatch.setenv("COMPOSE_CACHE_TTL_DAYS", "3")
    monkeypatch.setenv("COMPOSE_CACHE_MAX_BYTES", "4096")
    assert cr.policy_from_env().ttl_days == 3.0
    assert cr.policy_from_env().max_bytes == 4096
    monkeypatch.setenv("COMPOSE_CACHE_TTL_DAYS", "nonsense")
    with pytest.raises(ValueError):
        cr.policy_from_env()


def test_prune_dry_run_reports_ttl_keep_and_remove_without_deleting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "compose"
    old = entry(root, KEY_A, days=20, size=128)
    fresh = plan(root, KEY_B, days=1, size=64)

    code, out = run(capsys, "prune", "--cache-dir", str(root))

    assert code == 0
    assert "dry-run" in out
    assert "REMOVE" in out and KEY_A in out
    assert "KEEP" in out and KEY_B in out
    assert old.is_dir() and fresh.is_file()
    assert "would remove 1" in out and "keep 1" in out and "free 128 B" in out


def test_prune_apply_removes_expired_and_keeps_fresh_with_clear_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "compose"
    old = entry(root, KEY_A, days=21, size=96)
    fresh = plan(root, KEY_B, days=2, size=48)

    code, out = run(capsys, "prune", "--apply", "--cache-dir", str(root))

    assert code == 0
    assert not old.exists()
    assert fresh.is_file() and fresh.read_bytes() == b"p" * 48
    assert "applied" in out
    assert "removed 1, kept 1" in out
    assert "freed 96 B" in out
    assert "kept 48 B" in out


def test_size_bound_evicts_oldest_by_mtime_lru(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "compose"
    oldest = plan(root, KEY_A, days=30, size=100)
    middle = plan(root, KEY_B, days=20, size=100)
    newest = plan(root, KEY_C, days=10, size=100)

    code, out = run(
        capsys,
        "prune",
        "--apply",
        "--ttl-days",
        "100",
        "--max-bytes",
        "200",
        "--active-grace-seconds",
        "0",
        "--cache-dir",
        str(root),
    )

    assert code == 0
    assert not oldest.exists()
    assert middle.is_file() and newest.is_file()
    assert "removed 1, kept 2" in out
    assert "LRU" in out


def test_active_unit_survives_size_pressure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "compose"
    fresh = entry(root, KEY_A, days=0, size=64)

    code, out = run(
        capsys,
        "prune",
        "--apply",
        "--ttl-days",
        "100",
        "--max-bytes",
        "32",
        "--active-grace-seconds",
        "3600",
        "--cache-dir",
        str(root),
    )

    assert code == 0
    assert fresh.is_dir()
    assert "removed 0, kept 1" in out
    assert "recent activity" in out


def test_env_policy_changes_prune_decision(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "compose"
    target = entry(root, KEY_A, days=2, size=32)
    monkeypatch.setenv("COMPOSE_CACHE_TTL_DAYS", "1")
    monkeypatch.setenv("COMPOSE_CACHE_ACTIVE_GRACE_SECONDS", "0")

    code, out = run(capsys, "prune", "--apply", "--cache-dir", str(root))

    assert code == 0
    assert not target.exists()
    assert "removed 1" in out and "ttl=1d" in out


def test_invalid_env_fails_closed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "compose"
    root.mkdir()
    monkeypatch.setenv("COMPOSE_CACHE_MAX_BYTES", "not-a-number")

    code, out = run(capsys, "prune", "--cache-dir", str(root))

    assert code == 2
    assert "COMPOSE_CACHE_MAX_BYTES" in out


def test_active_units_are_never_removed_by_prune_or_clear(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "compose"
    normal = entry(root, KEY_A, days=40, size=32)
    locked = night(root, KEY_B, days=40, size=32)
    lock = root / "nights" / f"{KEY_B}.lock"
    lock.write_text("{}")
    temp_entry = entry(root, KEY_C, days=40, size=32)
    temp = temp_entry / ".day-2026-11-28.json.tmp"
    temp.write_bytes(b"")
    fresh = entry(root, KEY_D, days=0, size=32)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_text("keep")
    linked = root / KEY_E
    os.symlink(outside, linked)
    foreign = root / "README.txt"
    foreign.write_text("foreign")

    code, out = run(
        capsys,
        "clear",
        "--apply",
        "--active-grace-seconds",
        "3600",
        "--cache-dir",
        str(root),
    )

    assert code == 0
    assert not normal.exists()
    assert locked.is_file() and lock.is_file()
    assert temp_entry.is_dir() and temp.is_file()
    assert fresh.is_dir()
    assert linked.is_symlink() and (outside / "keep.txt").is_file()
    assert foreign.is_file()
    assert "removed 1" in out and "kept 4" in out
    assert "lock" in out and "temporary" in out and "recent" in out


def test_rename_lock_refuses_concurrent_apply(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "compose"
    target = entry(root, KEY_A, days=40, size=32)
    root.mkdir(parents=True, exist_ok=True)
    with open(root / cr.LOCK_NAME, "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        code, out = run(
            capsys,
            "prune",
            "--apply",
            "--active-grace-seconds",
            "0",
            "--cache-dir",
            str(root),
        )
    assert code == 2
    assert target.is_dir()
    assert "lock" in out.lower()


def test_clear_dry_run_then_apply_and_idempotence(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "compose"
    first = entry(root, KEY_A, days=30, size=40)
    second = plan(root, KEY_B, days=30, size=40)
    locked = night(root, KEY_C, days=30, size=40)
    (root / "nights" / f"{KEY_C}.lock").write_text("{}")

    code, dry = run(capsys, "clear", "--cache-dir", str(root))
    assert code == 0 and "dry-run" in dry
    assert first.is_dir() and second.is_file() and locked.is_file()

    code, applied = run(
        capsys, "clear", "--apply", "--active-grace-seconds", "0", "--cache-dir", str(root)
    )
    assert code == 0
    assert not first.exists() and not second.exists() and locked.is_file()
    assert "removed 2, kept 1" in applied

    code, again = run(
        capsys, "clear", "--apply", "--active-grace-seconds", "0", "--cache-dir", str(root)
    )
    assert code == 0
    assert "removed 0, kept 1" in again
    assert locked.is_file()
    assert not list(root.glob(".retired-*"))


def test_prune_is_idempotent_and_leaves_survivors_byte_identical(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "compose"
    old = entry(root, KEY_A, days=20, size=40)
    survivor = entry(root, KEY_B, days=1, size=40)
    before = (survivor / "day-2026-11-28.json").read_bytes()

    code, first = run(
        capsys, "prune", "--apply", "--active-grace-seconds", "0", "--cache-dir", str(root)
    )
    assert code == 0 and "removed 1, kept 1" in first
    assert not old.exists()

    code, second = run(
        capsys, "prune", "--apply", "--active-grace-seconds", "0", "--cache-dir", str(root)
    )
    assert code == 0 and "removed 0, kept 1" in second
    assert (survivor / "day-2026-11-28.json").read_bytes() == before
    assert not list(root.glob(".retired-*"))


def test_missing_cache_root_is_a_clean_no_op(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "absent"
    code, out = run(capsys, "prune", "--apply", "--cache-dir", str(root))
    assert code == 0
    assert "removed 0, kept 0" in out
    assert not root.exists()
