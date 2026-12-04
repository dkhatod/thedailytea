"""Safe cleanup of closed local DuckDB telemetry files on POSIX hosts."""

from __future__ import annotations

import fcntl
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO

_NAME = re.compile(r"^[0-9a-f]{16}\.duckdb$")


@contextmanager
def maintenance_lock(directory: Path) -> Iterator[None]:
    """Serialize cleanup and worker lease acquisition within a local volume."""
    path = directory / ".maintenance.lock"
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)


def acquire_lease(directory: Path, name: str) -> IO[bytes]:
    """Acquire a worker's lease while the caller holds the maintenance lock."""
    path = directory / f"{name}.lease"
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return os.fdopen(descriptor, "r+b")
    except BaseException:
        os.close(descriptor)
        raise


def prune_inactive(directory: Path, *, older_than: float, max_bytes: int | None = None) -> None:
    """Delete only recognized old or over-budget databases with no active owner."""
    with maintenance_lock(directory):
        files = [
            path
            for path in directory.glob("*.duckdb")
            if _NAME.fullmatch(path.name) and not path.is_symlink()
        ]
        files.sort(key=lambda path: path.stat().st_mtime)

        def size(path: Path) -> int:
            total = path.stat().st_size
            wal = Path(str(path) + ".wal")
            if wal.exists() and not wal.is_symlink():
                total += wal.stat().st_size
            return total

        total = sum(size(path) for path in files)
        for path in files:
            try:
                current_size = size(path)
                if path.stat().st_mtime >= older_than and (max_bytes is None or total <= max_bytes):
                    continue
                lease = acquire_lease(directory, path.stem)
            except (BlockingIOError, FileNotFoundError):
                continue
            try:
                Path(str(path) + ".wal").unlink(missing_ok=True)
                path.unlink(missing_ok=True)
                total -= current_size
            finally:
                lease.close()
