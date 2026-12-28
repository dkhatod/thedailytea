"""Bounded retention and explicit clearing for the local compose cache.

The cache holds content-keyed units under `harness-local/cache/compose`: one directory per
bundle key, `plans/*.pkl` plan pickles and `nights/*.pkl` night fixtures. Nothing here changes
how a miss or a torn entry is read: removing a unit only turns its key into a miss, and every
removal happens under a maintenance lock with attention to adjacent producer locks, temporary
sibling files and recent activity.

`prune` is a dry-run unless `--apply` is passed; `clear` is also a dry-run unless `--apply` is
passed. Policy defaults are fourteen days and two gibibytes, overridable by flags or by
`COMPOSE_CACHE_TTL_DAYS`, `COMPOSE_CACHE_MAX_BYTES` and
`COMPOSE_CACHE_ACTIVE_GRACE_SECONDS`.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import os
import shutil
import sys
import time
import uuid
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_CACHE_DIR = REPO / "harness-local" / "cache" / "compose"
DEFAULT_TTL_DAYS = 14.0
DEFAULT_MAX_BYTES = 2 * 1024**3
DEFAULT_ACTIVE_GRACE_SECONDS = 300.0
ENV_TTL_DAYS = "COMPOSE_CACHE_TTL_DAYS"
ENV_MAX_BYTES = "COMPOSE_CACHE_MAX_BYTES"
ENV_ACTIVE_GRACE_SECONDS = "COMPOSE_CACHE_ACTIVE_GRACE_SECONDS"
LOCK_NAME = ".retention.lock"
HEX = frozenset("0123456789abcdef")
DAY_SECONDS = 86_400.0


@dataclass(frozen=True)
class Policy:
    ttl_days: float
    max_bytes: int
    active_grace_seconds: float


@dataclass(frozen=True)
class Unit:
    path: Path
    label: str
    kind: str
    size: int
    mtime: float
    active: str


@dataclass(frozen=True)
class Decision:
    unit: Unit
    remove: bool
    reason: str


class BusyError(RuntimeError):
    pass


def _positive_float(name: str, raw: str | None, default: float) -> float:
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f"{name} must be a positive number, got {raw!r}") from None
    if value <= 0 or value != value or value == float("inf"):
        raise ValueError(f"{name} must be a positive number, got {raw!r}")
    return value


def _nonnegative_float(name: str, raw: str | None, default: float) -> float:
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f"{name} must be a non-negative number, got {raw!r}") from None
    if value < 0 or value != value or value == float("inf"):
        raise ValueError(f"{name} must be a non-negative number, got {raw!r}")
    return value


def _positive_int(name: str, raw: str | None, default: int) -> int:
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        raise ValueError(f"{name} must be a positive integer, got {raw!r}") from None
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer, got {raw!r}")
    return value


def policy_from_env() -> Policy:
    """The retention policy from the environment, refusing malformed values."""
    return Policy(
        ttl_days=_positive_float(ENV_TTL_DAYS, os.environ.get(ENV_TTL_DAYS), DEFAULT_TTL_DAYS),
        max_bytes=_positive_int(ENV_MAX_BYTES, os.environ.get(ENV_MAX_BYTES), DEFAULT_MAX_BYTES),
        active_grace_seconds=_nonnegative_float(
            ENV_ACTIVE_GRACE_SECONDS,
            os.environ.get(ENV_ACTIVE_GRACE_SECONDS),
            DEFAULT_ACTIVE_GRACE_SECONDS,
        ),
    )


def _is_key(name: str) -> bool:
    return len(name) == 64 and all(char in HEX for char in name)


def _temp_siblings(path: Path, kind: str, grace: float, now: float) -> bool:
    for sibling in path.parent.iterdir():
        name = sibling.name
        if not name.startswith("."):
            continue
        if kind == "night":
            if name == f".{path.stem}.lock.guard":
                continue
            matches = name.startswith(f".{path.stem}.") or name.startswith(f".{path.name}.")
        else:
            matches = name.startswith(f".{path.name}.") or name.startswith(f".{path.stem}.")
        if not matches:
            continue
        if grace <= 0:
            return True
        try:
            stamp = sibling.lstat().st_mtime
        except OSError:
            continue
        if now - stamp < max(grace, DAY_SECONDS):
            return True
    return False


def _entry_facts(path: Path) -> tuple[int, float, str]:
    size = 0
    latest = path.lstat().st_mtime
    flags: list[str] = []
    try:
        for directory, dirnames, filenames in os.walk(path, followlinks=False):
            base = Path(directory)
            for name in [*dirnames, *filenames]:
                child = base / name
                try:
                    info = child.lstat()
                except OSError:
                    flags.append("unreadable entry")
                    continue
                latest = max(latest, info.st_mtime)
                if child.is_symlink():
                    flags.append("symlink inside")
                elif name.startswith("."):
                    flags.append("temporary file present")
                elif child.is_dir():
                    continue
                elif child.is_file():
                    size += info.st_size
                else:
                    flags.append("special file inside")
    except OSError:
        flags.append("unreadable entry")
    latest = max(latest, path.lstat().st_mtime)
    return size, latest, "; ".join(dict.fromkeys(flags))


def _file_facts(path: Path) -> tuple[int, float, str]:
    if path.is_symlink():
        info = path.lstat()
        return 0, info.st_mtime, "symlink; never followed"
    try:
        info = path.lstat()
    except OSError:
        return 0, 0.0, "unreadable entry"
    if not path.is_file():
        return 0, info.st_mtime, "not a regular file"
    return info.st_size, info.st_mtime, ""


def _active_reason(
    kind: str, path: Path, extra: str, mtime: float, now: float, grace: float
) -> str:
    reasons: list[str] = []
    if extra:
        reasons.extend(part for part in extra.split("; ") if part)
    if kind == "night" and (path.parent / f"{path.stem}.lock").exists():
        reasons.append("adjacent lock present")
    if (
        kind in {"plan", "night"}
        and not path.is_symlink()
        and _temp_siblings(path, kind, grace, now)
    ):
        reasons.append("temporary sibling present")
    if grace > 0 and now - mtime < grace:
        reasons.append("recent activity")
    return "; ".join(dict.fromkeys(reasons))


def _unit(root: Path, path: Path, kind: str, now: float, grace: float) -> Unit:
    if kind == "entry":
        if path.is_symlink():
            info = path.lstat()
            size, mtime, extra = 0, info.st_mtime, "symlink; never followed"
        else:
            size, mtime, extra = _entry_facts(path)
    else:
        size, mtime, extra = _file_facts(path)
        if extra == "symlink; never followed":
            kind = "symlink"
    active = _active_reason(kind, path, extra, mtime, now, grace)
    return Unit(
        path=path,
        label=path.relative_to(root).as_posix(),
        kind=kind,
        size=size,
        mtime=mtime,
        active=active,
    )


def scan(root: Path, *, policy: Policy, now: float | None = None) -> tuple[Unit, ...]:
    """Every managed compose-cache unit with its size, mtime and active reason."""
    stamp = time.time() if now is None else now
    if not root.is_dir():
        return ()
    units: list[Unit] = []
    for top in sorted(root.iterdir(), key=lambda one: one.name):
        if top.name.startswith("."):
            continue
        if top.name in {"plans", "nights"}:
            if top.is_symlink() or not top.is_dir():
                continue
            suffix = ".pkl"
            kind = "plan" if top.name == "plans" else "night"
            for child in sorted(top.iterdir(), key=lambda one: one.name):
                if not child.name.endswith(suffix):
                    continue
                if not _is_key(child.name.removesuffix(suffix)):
                    continue
                if child.is_symlink() or child.is_file():
                    units.append(_unit(root, child, kind, stamp, policy.active_grace_seconds))
            continue
        if _is_key(top.name) and (top.is_dir() or top.is_symlink()):
            units.append(_unit(root, top, "entry", stamp, policy.active_grace_seconds))
    return tuple(units)


def prune_decisions(units: Sequence[Unit], policy: Policy, now: float) -> tuple[Decision, ...]:
    """TTL first, then oldest-mtime eviction until the byte bound holds; active never removed."""
    decisions: list[Decision] = []
    for unit in sorted(units, key=lambda one: one.label):
        if unit.active:
            decisions.append(Decision(unit, False, unit.active))
        elif (now - unit.mtime) / DAY_SECONDS > policy.ttl_days:
            decisions.append(Decision(unit, True, f"older than {policy.ttl_days:g} days"))
        else:
            decisions.append(Decision(unit, False, f"within {policy.ttl_days:g} days"))
    kept = sum(item.unit.size for item in decisions if not item.remove)
    if kept > policy.max_bytes:
        candidates = sorted(
            (item for item in decisions if not item.remove and not item.unit.active),
            key=lambda item: (item.unit.mtime, item.unit.label),
        )
        replaced = {item.unit.label: item for item in decisions}
        for item in candidates:
            if kept <= policy.max_bytes:
                break
            replaced[item.unit.label] = Decision(item.unit, True, "over size bound by LRU")
            kept -= item.unit.size
        decisions = [replaced[item.unit.label] for item in decisions]
    return tuple(sorted(decisions, key=lambda item: item.unit.label))


def clear_decisions(units: Sequence[Unit]) -> tuple[Decision, ...]:
    """Every inactive managed unit is a clearing candidate; active units are kept."""
    return tuple(
        Decision(unit, not unit.active, unit.active or "clear")
        for unit in sorted(units, key=lambda one: one.label)
    )


def _format_bytes(value: int) -> str:
    if value >= 1024**3:
        return f"{value / 1024**3:.2f} GiB"
    if value >= 1024**2:
        return f"{value / 1024**2:.1f} MiB"
    if value >= 1024:
        return f"{value / 1024:.1f} KiB"
    return f"{value} B"


@contextlib.contextmanager
def maintenance_lock(root: Path) -> Iterator[None]:
    """One maintenance operation at a time; a held lock refuses rather than racing."""
    handle = os.open(root / LOCK_NAME, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise BusyError(f"another cache maintenance holds {root / LOCK_NAME}") from None
        yield
    finally:
        with contextlib.suppress(OSError):
            fcntl.flock(handle, fcntl.LOCK_UN)
        os.close(handle)


def _remove_unit(unit: Unit) -> bool:
    if unit.kind == "entry":
        tombstone = unit.path.parent / f".retired-{unit.path.name}-{uuid.uuid4().hex}"
        try:
            os.replace(unit.path, tombstone)
        except FileNotFoundError:
            return True
        shutil.rmtree(tombstone)
        return True
    try:
        unit.path.unlink()
    except FileNotFoundError:
        return True
    return True


def _render(
    command: str,
    root: Path,
    decisions: Sequence[Decision],
    policy: Policy,
    *,
    applied: bool,
) -> str:
    mode = "applied" if applied else "dry-run (pass --apply to remove)"
    lines = [f"compose-cache {command}: {mode} root={root}"]
    if command == "prune":
        lines[0] += (
            f" ttl={policy.ttl_days:g}d max={_format_bytes(policy.max_bytes)}"
            f" grace={policy.active_grace_seconds:g}s"
        )
    else:
        lines[0] += f" grace={policy.active_grace_seconds:g}s"
    for item in decisions:
        verb = "REMOVE" if item.remove else "KEEP"
        lines.append(
            f"{verb} {_format_bytes(item.unit.size):>10} {item.unit.label} ({item.reason})"
        )
    removed = [item for item in decisions if item.remove]
    kept = [item for item in decisions if not item.remove]
    freed = sum(item.unit.size for item in removed)
    kept_bytes = sum(item.unit.size for item in kept)
    if applied:
        lines.append(
            f"summary: removed {len(removed)}, kept {len(kept)}, freed"
            f" {_format_bytes(freed)}, kept {_format_bytes(kept_bytes)} (applied)"
        )
    else:
        lines.append(
            f"summary: would remove {len(removed)}, keep {len(kept)}, free"
            f" {_format_bytes(freed)}, keep {_format_bytes(kept_bytes)} (dry-run)"
        )
    return "\n".join(lines)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cache_retention.py",
        description="Report or remove old compose-cache units with a bounded TTL and byte cap.",
    )
    parser.add_argument("command", choices=("prune", "clear"))
    parser.add_argument("--apply", action="store_true", help="perform removals; default is dry-run")
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    parser.add_argument("--ttl-days", type=float, default=None)
    parser.add_argument("--max-bytes", type=int, default=None)
    parser.add_argument("--active-grace-seconds", type=float, default=None)
    return parser


def _resolved_policy(args: argparse.Namespace) -> Policy:
    base = policy_from_env()
    ttl = base.ttl_days if args.ttl_days is None else args.ttl_days
    max_bytes = base.max_bytes if args.max_bytes is None else args.max_bytes
    grace = (
        base.active_grace_seconds
        if args.active_grace_seconds is None
        else args.active_grace_seconds
    )
    if ttl <= 0 or ttl != ttl or ttl == float("inf"):
        raise ValueError(f"--ttl-days must be a positive number, got {ttl!r}")
    if max_bytes <= 0:
        raise ValueError(f"--max-bytes must be a positive integer, got {max_bytes!r}")
    if grace < 0 or grace != grace or grace == float("inf"):
        raise ValueError(f"--active-grace-seconds must be a non-negative number, got {grace!r}")
    return Policy(ttl_days=ttl, max_bytes=max_bytes, active_grace_seconds=grace)


def main(argv: Sequence[str] | None = None) -> int:
    try:
        args = _parser().parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        code = exc.code
        return code if isinstance(code, int) else 2
    try:
        policy = _resolved_policy(args)
    except ValueError as exc:
        print(f"compose-cache: {exc}", file=sys.stderr)
        return 2
    root = args.cache_dir
    if not root.exists():
        print(_render(args.command, root, (), policy, applied=args.apply))
        return 0
    if not root.is_dir():
        print(f"compose-cache: cache root is not a directory: {root}", file=sys.stderr)
        return 2

    def decide() -> tuple[Decision, ...]:
        units = scan(root, policy=policy, now=time.time())
        if args.command == "prune":
            return prune_decisions(units, policy, time.time())
        return clear_decisions(units)

    failed: dict[str, str] = {}
    if args.apply:
        try:
            with maintenance_lock(root):
                decisions = decide()
                for item in decisions:
                    if not item.remove:
                        continue
                    try:
                        _remove_unit(item.unit)
                    except OSError as exc:
                        failed[item.unit.label] = str(exc)
        except BusyError as exc:
            print(f"compose-cache: {exc}", file=sys.stderr)
            return 2
        if failed:
            decisions = tuple(
                Decision(item.unit, False, f"remove failed: {failed[item.unit.label]}")
                if item.unit.label in failed
                else item
                for item in decisions
            )
    else:
        decisions = decide()
    print(_render(args.command, root, decisions, policy, applied=args.apply))
    for label, error in failed.items():
        print(f"compose-cache: remove failed: {label}: {error}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
