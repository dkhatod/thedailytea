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


def git_dir(root: Path | None = None) -> Path | None:
    """The clone's shared git dir, from either kind of checkout, without running git.

    In the main checkout `.git` is a directory; in a linked worktree it is a one-line pointer
    file. Everything one-per-clone (the claim ledger, the friction inbox, the shared-checkout
    pointer this module writes) hangs off this directory, which is the only place two worktrees
    of the same clone can both reach without versioning anything.
    """
    here = root if root is not None else TOOL_DIR.parents[1]
    marker = here / ".git"
    try:
        if marker.is_dir():
            return marker
        if marker.is_file():
            text = marker.read_text(encoding="utf-8").strip()
            if text.startswith("gitdir:"):
                shared = Path(text.split(":", 1)[1].strip())
                return shared if shared.is_absolute() else (here / shared).resolve()
    except OSError:
        return None
    return None


def shared_git_dir(root: Path | None = None) -> Path | None:
    """The git dir EVERY worktree of this clone reaches: `<clone>/.git`, never `.../worktrees/x`."""
    found = git_dir(root)
    if found is not None and found.parent.name == "worktrees":
        return found.parent.parent
    return found


def clone_root(root: Path | None = None) -> Path:
    """The main checkout of the clone this one belongs to: `<clone>/.git -> <clone>`."""
    here = root if root is not None else TOOL_DIR.parents[1]
    shared = shared_git_dir(here)
    return shared.parent if shared is not None and shared.name == ".git" else here


POINTER = "tea-shared-checkout"


def _lake(checkout: Path) -> bool:
    """Whether this checkout has ingested a lake, i.e. is the one the lanes actually read."""
    return (checkout / ".cache" / "tdt-visibility" / "visibility.duckdb").is_file()


def _recorded(here: Path) -> Path | None:
    """The checkout a previous lane registered in `<git-dir>/tea-shared-checkout`."""
    shared = shared_git_dir(here)
    if shared is None:
        return None
    try:
        found = Path((shared / POINTER).read_text(encoding="utf-8").strip())
    except OSError:
        return None
    return found if found.is_dir() else None


def _remember(checkout: Path) -> None:
    """Register the checkout that holds the lake, once, for every worktree made after it."""
    shared = shared_git_dir(checkout)
    if shared is None or (shared / POINTER).exists():
        return
    try:
        (shared / POINTER).write_text(str(checkout) + "\n", encoding="utf-8")
    except OSError:  # a read-only .git is not an error: the fallbacks still resolve
        pass


def shared_checkout(root: Path | None = None) -> Path:
    """The checkout whose `.cache` and `harness-local/` every worktree of this clone shares.

    `git coworktree add` carries `.worktreeinclude` and not `.cache`, so a linked worktree
    starts with an empty lake and a COPY of the evidence dir: every run it makes lands where
    nobody reads it, and its `RESULT.md` goes into a worktree that will be deleted (measured
    cost, 14 Dec: three minutes and six `NOT MEASURED` rows in one page; one nearly-lost work
    log). The clone's main checkout is not the answer on a machine with many lanes -- the lakes
    are wherever the lanes work -- so the first checkout that HAS a lake records itself in the
    shared git dir, which is where `tea-lanes` and `tea-friction` already live. One file, no
    versioned state, removed by `rm`.

    Order: this checkout when it has the lake; else the recorded one; else the clone's own.
    """
    here = root if root is not None else TOOL_DIR.parents[1]
    if _lake(here):
        _remember(here)
        return here
    recorded = _recorded(here)
    if recorded is not None:
        return recorded
    return clone_root(here)


def run_root() -> Path:
    """Every run dir the observer writes and reads: `TDT_VISIBILITY_HOME`, else the shared one."""
    override = os.environ.get("TDT_VISIBILITY_HOME")
    if override:
        return Path(override).resolve()
    return shared_checkout() / ".cache" / "tdt-visibility" / "runs"


# 20 keeps enough local history for current and last-stage comparison without
# unbounded growth; older runs are removed oldest-first by directory name.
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


def new_run_dir() -> tuple[str, Path]:
    root = run_root()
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
