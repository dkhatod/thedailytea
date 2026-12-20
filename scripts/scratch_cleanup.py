"""Remove only this user's stale agent scratch: dead-lock pytest runs and old capacity dirs.

Dry-run is the default; --apply is the only mode that removes. A pytest run directory is removed
only when it is not pytest-current's target, its .lock names a numeric pid that is gone, it is
older than --min-age-minutes, and it is outside the newest --keep run directories. Missing,
unreadable or malformed locks are kept. Symlinks and foreign names are never followed or touched.
"""

from __future__ import annotations

import argparse
import getpass
import os
import re
import shutil
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

LOCK_NAME = ".lock"
PYTEST_RUN = re.compile(r"^pytest-[0-9]+$")
CAPACITY_PREFIX = "tdt-capacity-"
DEFAULT_KEEP = 3
DEFAULT_MIN_AGE_MINUTES = 60.0
DEFAULT_CAPACITY_MIN_AGE_MINUTES = 1440.0


@dataclass(frozen=True)
class Decision:
    path: Path
    remove: bool
    reason: str


class CleanupRefusal(ValueError):
    pass


def pytest_root_for_user(user: str | None = None) -> Path:
    return Path(tempfile.gettempdir()) / f"pytest-of-{user or getpass.getuser()}"


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except (PermissionError, OSError):
        return True
    return True


def read_lock_pid(path: Path) -> tuple[int | None, str]:
    lock = path / LOCK_NAME
    if lock.is_symlink():
        return None, "lock is symlink"
    if not lock.exists():
        return None, "no lock"
    if not lock.is_file():
        return None, "unreadable lock"
    try:
        text = lock.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None, "unreadable lock"
    if not text.isdigit() or int(text) <= 0:
        return None, "invalid lock"
    return int(text), ""


def checked_root(path: Path, *, pytest: bool) -> Path | None:
    if not path.exists() and not path.is_symlink():
        return None
    if path.is_symlink() or not path.is_dir():
        raise CleanupRefusal(f"root is not a real directory: {path}")
    resolved = path.resolve()
    if resolved.parent == resolved:
        raise CleanupRefusal(f"refusing filesystem root: {path}")
    if pytest and not path.name.startswith("pytest-of-"):
        raise CleanupRefusal(f"pytest root must be named pytest-of-<user>: {path}")
    return path


def _mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def _current_target(root: Path) -> Path | None:
    link = root / "pytest-current"
    if not link.is_symlink():
        return None
    try:
        return link.resolve(strict=False)
    except OSError:
        return None


def plan_pytest(
    root: Path,
    *,
    keep: int = DEFAULT_KEEP,
    min_age_minutes: float = DEFAULT_MIN_AGE_MINUTES,
    now: float | None = None,
    alive: Callable[[int], bool] = pid_alive,
) -> list[Decision]:
    if not root.is_dir():
        return []
    current = _current_target(root)
    entries = sorted(root.iterdir(), key=lambda path: path.name)
    runs = [path for path in entries if PYTEST_RUN.match(path.name)]
    real = [path for path in runs if not path.is_symlink() and path.is_dir()]
    ranked = sorted(real, key=lambda path: (_mtime(path), path.name), reverse=True)
    newest = set(ranked[: max(keep, 0)])
    stamp = time.time() if now is None else now
    decisions: list[Decision] = []
    for path in runs:
        if path.is_symlink():
            decisions.append(Decision(path, False, "symlink"))
            continue
        if not path.is_dir():
            decisions.append(Decision(path, False, "not a dir"))
            continue
        if current is not None and path.resolve() == current:
            decisions.append(Decision(path, False, "pytest-current"))
            continue
        if path in newest:
            decisions.append(Decision(path, False, f"newest {keep}"))
            continue
        pid, why = read_lock_pid(path)
        if pid is None:
            decisions.append(Decision(path, False, why))
            continue
        if alive(pid):
            decisions.append(Decision(path, False, f"live pid {pid}"))
            continue
        if stamp - _mtime(path) < min_age_minutes * 60.0:
            decisions.append(Decision(path, False, "young"))
            continue
        decisions.append(Decision(path, True, f"dead pid {pid}"))
    return decisions


def plan_capacity(
    root: Path,
    *,
    min_age_minutes: float = DEFAULT_CAPACITY_MIN_AGE_MINUTES,
    now: float | None = None,
) -> list[Decision]:
    if not root.is_dir():
        return []
    stamp = time.time() if now is None else now
    decisions: list[Decision] = []
    for path in sorted(root.iterdir(), key=lambda one: one.name):
        if not path.name.startswith(CAPACITY_PREFIX):
            continue
        if path.is_symlink():
            decisions.append(Decision(path, False, "symlink"))
        elif not path.is_dir():
            decisions.append(Decision(path, False, "not a dir"))
        elif stamp - _mtime(path) < min_age_minutes * 60.0:
            decisions.append(Decision(path, False, "young"))
        else:
            decisions.append(Decision(path, True, "old capacity temp"))
    return decisions


def _remove(path: Path) -> None:
    if path.is_symlink():
        raise OSError("target became a symlink")
    shutil.rmtree(path)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="remove the planned paths")
    mode.add_argument("--dry-run", action="store_true", help="print the plan only (default)")
    parser.add_argument("--pytest-root", type=Path, default=None)
    parser.add_argument("--temp-root", type=Path, action="append", default=None)
    parser.add_argument("--keep", type=int, default=DEFAULT_KEEP)
    parser.add_argument("--min-age-minutes", type=float, default=DEFAULT_MIN_AGE_MINUTES)
    parser.add_argument(
        "--capacity-min-age-minutes",
        type=float,
        default=DEFAULT_CAPACITY_MIN_AGE_MINUTES,
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.keep < 0 or args.min_age_minutes < 0 or args.capacity_min_age_minutes < 0:
        print("refused: --keep and ages must be non-negative", file=sys.stderr)
        return 2
    pytest_root = args.pytest_root or pytest_root_for_user()
    temp_roots = args.temp_root or [Path(tempfile.gettempdir())]
    try:
        checked_pytest = checked_root(pytest_root, pytest=True)
        roots = [
            checked
            for root in temp_roots
            if (checked := checked_root(root, pytest=False)) is not None
        ]
    except CleanupRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    apply = bool(args.apply)
    print(f"mode: {'apply' if apply else 'dry-run (no files removed)'}")
    decisions: list[Decision] = []
    if checked_pytest is None:
        print(f"no pytest root at {pytest_root}")
    else:
        decisions.extend(
            plan_pytest(
                checked_pytest,
                keep=args.keep,
                min_age_minutes=args.min_age_minutes,
            )
        )
    for root in roots:
        decisions.extend(plan_capacity(root, min_age_minutes=args.capacity_min_age_minutes))

    removed = 0
    failed: list[str] = []
    kept = 0
    for decision in decisions:
        if not decision.remove:
            kept += 1
            print(f"KEEP {decision.path} ({decision.reason})")
            continue
        if not apply:
            print(f"REMOVE {decision.path} ({decision.reason})")
            continue
        try:
            _remove(decision.path)
        except (OSError, shutil.Error) as exc:
            failed.append(f"{decision.path}: {exc}")
            print(f"FAILED {decision.path} ({exc})")
        else:
            removed += 1
            print(f"REMOVED {decision.path} ({decision.reason})")
    if apply:
        suffix = f", {len(failed)} failed" if failed else ""
        print(f"summary: {removed} removed, {kept} kept{suffix}")
        return 1 if failed else 0
    planned = sum(1 for decision in decisions if decision.remove)
    print(f"summary: {planned} remove, {kept} keep (dry-run)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
