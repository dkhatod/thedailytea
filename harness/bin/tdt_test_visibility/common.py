"""Run identity, atomic files and per-process event append."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import threading
import time
import uuid
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

TOOL_DIR = Path(__file__).resolve().parents[1]
HEARTBEAT_SECONDS = 2.0
RUN_DIR_NAME = re.compile(r"\d{8}T\d{6}-[0-9a-f]{10}")

#: The coverage knob the harness sets on itself.
COVERAGE_ENV = "TDT_COVERAGE_NIGHTLY"

#: The spelling the **observed child** reads. `backend/app/config.py` refuses any unknown
#: `TDT_`-prefixed name (`_reject_typoed_env_vars`), and the FastAPI app is built inside those
#: children: hand it `COVERAGE_ENV` and every module that constructs `Settings` dies importing.
#: On 15 Dec that was 18 collection errors in the nightly feed, `not_run: 6569`, 0 tests
#: executed, for 4 minutes - the loop that should fill the lake could not collect, and said
#: nothing. The observer hands the child this name instead (`run_core.run_command`), so the
#: harness keeps its knob and the app keeps its contract.
#:
#: These two names live here, not in `coverage_collect`, because they are names and nothing
#: else: `run_core` hands them across the parent/child boundary, and the collector is an
#: adapter (`cli` must not load one to build a child's environment) -- 20 Dec.
CHILD_COVERAGE_ENV = "TDTOBS_COVERAGE_NIGHTLY"


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


# No intra-package import at any level: this module is loaded standalone by path
# (`test_observer.py::_common_module`) as well as as a package member, and a relative import
# here makes the standalone mode an ImportError. `run_root`'s owner is `home`; the one caller
# that needs a fresh run dir passes the root in (`new_run_dir(root)`).


def prune_runs(root: Path, keep: int = 20, protected: Iterable[Path] = ()) -> list[Path]:
    """Remove the oldest observer runs; keep pointer targets and protected paths."""
    if not root.is_dir():
        return []
    pinned = {path.resolve() for path in protected}
    for pointer in root.iterdir():
        if not pointer.is_file() or pointer.name.startswith("."):
            continue
        try:
            if pointer.stat().st_size > 4096:
                continue
            target = pointer.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError):
            continue
        if RUN_DIR_NAME.fullmatch(target):
            pinned.add((root / target).resolve())

    runs = sorted(
        (
            path
            for path in root.iterdir()
            if path.is_dir()
            and not path.is_symlink()
            and RUN_DIR_NAME.fullmatch(path.name)
            and (path / "native").is_dir()
            and (path / "logs").is_dir()
        ),
        key=lambda path: path.name,
    )
    removed: list[Path] = []
    for path in runs:
        if len(runs) - len(removed) <= keep:
            break
        if path.resolve() in pinned:
            continue
        shutil.rmtree(path)
        removed.append(path)
    return removed


def new_run_dir(root: Path) -> tuple[str, Path]:
    root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    for _ in range(100):
        run_id = f"{stamp}-{uuid.uuid4().hex[:10]}"
        path = root / run_id
        try:
            path.mkdir()
        except FileExistsError:
            continue
        (path / "native").mkdir()
        (path / "logs").mkdir()
        return run_id, path
    raise RuntimeError("could not allocate a fresh run directory")


def atomic_write_text(path: Path, text: str) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def write_json(path: Path, value: Any) -> None:
    atomic_write_text(path, canonical(value) + "\n")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class EventWriter:
    """Append events with (pid, local_sequence) identity, never a global seq."""

    def __init__(
        self,
        path: Path,
        *,
        run: str,
        stage: str,
        attempt: int,
        binding_id: str,
        source: str = "observer",
    ) -> None:
        self.path = path
        self.run = run
        self.stage = stage
        self.attempt = attempt
        self.binding_id = binding_id
        self.source = source
        self.pid = os.getpid()
        self.ppid = os.getppid()
        self.local_sequence = 0
        self._lock = threading.Lock()
        self._fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)

    def emit(
        self,
        kind: str,
        *,
        phase: str | None = None,
        payload: dict[str, Any] | None = None,
        source: str | None = None,
        phase_id: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            self.local_sequence += 1
            sequence = self.local_sequence
            event: dict[str, Any] = {
                "ts_utc": utc_now(),
                "mono_ms": int(time.monotonic() * 1000),
                "kind": kind,
                "run": self.run,
                "stage": self.stage,
                "attempt": self.attempt,
                "pid": self.pid,
                "ppid": self.ppid,
                "phase": phase,
                "phase_id": phase_id
                or (
                    f"{self.run}:{self.stage}:{self.attempt}:{self.pid}:{sequence}"
                    if phase
                    else None
                ),
                "binding_id": self.binding_id,
                "source": source or self.source,
                "local_sequence": sequence,
                "payload": payload or {},
            }
            line = canonical(event) + "\n"
            os.write(self._fd, line.encode("utf-8"))
            return event

    def close(self) -> None:
        with self._lock:
            os.close(self._fd)


def event_stream_digest(path: Path) -> str:
    """Hash first-occurrence events; an exact replay is semantically identical."""
    hasher = hashlib.sha256()
    seen: set[tuple[Any, Any]] = set()
    if not path.is_file():
        return digest_bytes(b"events_missing")
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
            identity = (event.get("pid"), event.get("local_sequence"))
            if identity in seen:
                continue
            seen.add(identity)
            hasher.update(canonical(event).encode("utf-8"))
        except (ValueError, AttributeError):
            hasher.update(line.encode("utf-8"))
        hasher.update(b"\n")
    return hasher.hexdigest()


def raw_digest(run_path: Path) -> str:
    """Hash raw observation artifacts; summary files are derived, not raw."""
    hasher = hashlib.sha256()
    hasher.update(b"events\0")
    hasher.update(event_stream_digest(run_path / "events.jsonl").encode("ascii"))
    manifest = run_path / "manifest.json"
    if manifest.is_file():
        hasher.update(b"manifest\0")
        with manifest.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                hasher.update(chunk)
        hasher.update(b"\0")
    files: list[Path] = []
    for folder in ("native", "logs"):
        directory = run_path / folder
        if directory.is_dir():
            files.extend(sorted(path for path in directory.iterdir() if path.is_file()))
    for path in files:
        if not path.is_file():
            continue
        relative = path.relative_to(run_path).as_posix()
        hasher.update(relative.encode("utf-8"))
        hasher.update(b"\0")
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                hasher.update(chunk)
        hasher.update(b"\0")
    return hasher.hexdigest()
