"""Run-private shared production for the three night-corpus consumers.

`test_curated_watch_anime_pictures`, `test_curated_desk_page_content` and the
`_night_frames` half of `test_curated_page_parts` each compose the same four private
nights through `compose_plans(frames=("a4", "phone"))`. Three local `@cache` helpers pay
7 productions for 4 distinct semantic inputs; under `--dist loadfile` each file lands on a
different worker, so a process memo alone cannot reach the repeat.

This module is the pilot fallback: one immutable `(page_plans, facts, desks)` result per
full semantic fingerprint, in a **fresh, run-private** directory shared by workers of one
pytest run on one host. It is deliberately not a test verdict cache and it never reads a
fixed cache path: the directory is a new `mkdtemp` for a serial run, or keyed by xdist's
per-run `PYTEST_XDIST_TESTRUNUID` for one run, and is removed when its workers exit. In CI
(or with `NIGHTPILOT_SHARED=0`) the store is disabled and callers compose independently.

The fingerprint names the actual inputs: the resolved day file and measured overlay bytes,
the house style (fonts, tokens, cut rule and all other style data), the cut table derived
from it, the ordered frame tuple, the default preset and desks flag, and the content hash
of the engine stages (`scripts/edition_reel/stages.py`) plus the service/probe/store code
that shapes this result. Any change to one of those is a different key.

Safety rules, in the order a reader needs them:

- **One producer per key**: an atomically published lock file (complete metadata written
  and fsynced in a temp sibling, then hard-linked into place), every lock mutation
  (create, stale reclaim, unlock) serialized by a per-key kernel flock guard, a recheck of
  the entry after acquiring it, atomic publish (temp sibling + replace), and a bounded
  wait. A dead producer (PID not alive) or an old lock (including an old unparseable file)
  is broken; a young unparseable lock belongs to a live creator and is waited on. A
  timeout, torn entry, digest mismatch or schema failure records an anomaly and recomputes
  independently.
- **Copies on every read**: the producer's result is immutable inside the store; callers
  receive a deep copy, so a test that edits its plan or facts cannot reach a peer.
- **Never suppress a failure**: a producer exception propagates unchanged; only the store
  anomaly is recorded.
"""

from __future__ import annotations

import atexit
import contextlib
import copy
import fcntl
import hashlib
import json
import os
import pickle
import shutil
import socket
import sys
import tempfile
import time
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
from functools import cache
from pathlib import Path
from typing import Any

from app.curated.contracts.editorial import DeskPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.editor import DEFAULT_PRESET
from app.curated.flow import cuts_for
from app.curated.probes import real_cache, review
from app.curated.probes.day_source import MEASURED, measured_day
from app.curated.probes.review import one_day_edition
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans

SCHEMA = "night-shared/1"
MAGIC = b"TDT-NIGHT-SHARED-1\n"
LOCK_TIMEOUT_S = float(os.environ.get("NIGHTPILOT_LOCK_TIMEOUT", "180"))
LOCK_STALE_S = 600.0
POLL_S = 0.05

# why: one shared result names the two ordered frame plans, facts and desks · test owner
Result = tuple[dict[str, PagePlan], dict[str, ItemFacts], dict[str, DeskPlan]]

_ANOMALIES: list[str] = []
_STATS: dict[str, float] = {"hits": 0, "produces": 0, "wait_s": 0.0, "copy_s": 0.0}
_MEMO: dict[tuple[str, str], dict[str, Any]] = {}
_SERIAL_ROOT: Path | None = None
_REGISTERED: set[str] = set()


def reset_runtime_state() -> None:
    """Tests: forget the process memo, anomalies and counters (never a cross-run cache)."""
    _ANOMALIES.clear()
    for key in _STATS:
        _STATS[key] = 0 if key in {"hits", "produces"} else 0.0
    _MEMO.clear()
    _REGISTERED.clear()


def anomalies() -> tuple[str, ...]:
    return tuple(_ANOMALIES)


def stats() -> dict[str, float]:
    return dict(_STATS)


def _trace(event: str, key: str, elapsed: float = 0.0, extra: float = 0.0) -> None:
    """Diagnostic event stream when NIGHTPILOT_TRACE_FILE names a file (no content, no secrets)."""
    path = os.environ.get("NIGHTPILOT_TRACE_FILE")
    if not path:
        return
    line = json.dumps(
        {
            "event": event,
            "key": key[:16],
            "pid": os.getpid(),
            "s": round(elapsed, 4),
            "extra": round(extra, 4),
        },
        sort_keys=True,
    )
    try:
        fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600)
        try:
            os.write(fd, (line + "\n").encode())
        finally:
            os.close(fd)
    except OSError:
        pass


def _anomaly(code: str, key: str) -> None:
    line = f"{code}:{key[:16]}"
    _ANOMALIES.append(line)
    sys.stderr.write(f"night-shared anomaly {line}\n")
    sys.stderr.flush()


def _disabled() -> bool:
    off = os.environ.get("NIGHTPILOT_SHARED", "").strip().lower()
    if off in {"0", "false", "no"}:
        return True
    ci = os.environ.get("CI", "").strip().lower()
    return ci not in {"", "0", "false"}


def _release(root: Path) -> None:
    marker = root / "workers" / f"{os.getpid()}"
    with contextlib.suppress(OSError):
        marker.unlink()
    workers = root / "workers"
    with contextlib.suppress(OSError):
        for one in list(workers.iterdir()):
            if _pid_dead(one.name):
                one.unlink(missing_ok=True)
    if workers.is_dir() and not any(workers.iterdir()):
        shutil.rmtree(root, ignore_errors=True)


def _pid_dead(name: str) -> bool:
    try:
        pid = int(name)
    except ValueError:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


def _root() -> Path | None:
    if _disabled():
        return None
    override = os.environ.get("NIGHTPILOT_STORE_DIR")
    if override:
        path = Path(override)
        path.mkdir(parents=True, exist_ok=True)
        return path
    global _SERIAL_ROOT
    uid = os.environ.get("PYTEST_XDIST_TESTRUNUID")
    if uid:
        root = Path(tempfile.gettempdir()) / "tdt-night-shared" / f"run-{uid}"
    else:
        if _SERIAL_ROOT is None:
            _SERIAL_ROOT = Path(tempfile.mkdtemp(prefix="tdt-night-shared-"))
        root = _SERIAL_ROOT
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    workers = root / "workers"
    workers.mkdir(exist_ok=True)
    tag = f"{uid or 'serial'}:{os.getpid()}"
    if tag not in _REGISTERED:
        (workers / f"{os.getpid()}").touch()
        _REGISTERED.add(tag)
        atexit.register(_release, root)
    return root


def _lock_path(root: Path, key: str) -> Path:
    return root / f"{key}.lock"


def _entry_path(root: Path, key: str) -> Path:
    return root / f"{key}.pkl"


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@contextlib.contextmanager
def _path_guard(path: Path) -> Iterator[None]:
    """Kernel-held per-key guard; every create, reclaim and unlock of the lock passes here."""
    guard = path.with_name(f".{path.name}.guard")
    fd = os.open(guard, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        with contextlib.suppress(OSError):
            fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def _lock_stale(path: Path) -> bool:
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return True
    except OSError:
        return False
    try:
        info = json.loads(raw)
        pid = int(info["pid"])
        age = time.time() - float(info["created"])
    except (ValueError, KeyError, TypeError):
        try:
            age = time.time() - path.stat().st_mtime
        except OSError:
            return False
        return age > LOCK_STALE_S
    if info.get("host") != socket.gethostname():
        return age > LOCK_STALE_S
    return not _pid_alive(pid) or age > LOCK_STALE_S


def _break_lock(path: Path) -> bool:
    with _path_guard(path):
        if not _lock_stale(path):
            return False
        try:
            path.unlink()
        except FileNotFoundError:
            return False
        return True


def _try_lock(path: Path) -> bytes | None:
    body = json.dumps(
        {
            "pid": os.getpid(),
            "host": socket.gethostname(),
            "created": time.time(),
            "token": uuid.uuid4().hex,
        },
        sort_keys=True,
    ).encode()
    with _path_guard(path):
        if path.exists():
            return None
        fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(body)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.link(temporary, path)
            except FileExistsError:
                return None
        finally:
            with contextlib.suppress(OSError):
                os.unlink(temporary)
    return body


def _unlock(path: Path, token: bytes) -> None:
    with _path_guard(path), contextlib.suppress(OSError):
        if path.read_bytes() == token:
            path.unlink()


def _encode(key: str, payload: Mapping[str, Any]) -> bytes:
    body = pickle.dumps(dict(payload), protocol=pickle.HIGHEST_PROTOCOL)
    header = json.dumps(
        {
            "schema": SCHEMA,
            "key": key,
            "length": len(body),
            "sha256": hashlib.sha256(body).hexdigest(),
        },
        sort_keys=True,
    ).encode()
    return MAGIC + header + b"\n" + body


def _decode(blob: bytes, key: str, validate: Callable[[Any], bool]) -> dict[str, Any] | None:
    if not blob.startswith(MAGIC):
        return None
    rest = blob[len(MAGIC) :]
    first, sep, body = rest.partition(b"\n")
    if not sep:
        return None
    try:
        header = json.loads(first)
        if (
            header.get("schema") != SCHEMA
            or header.get("key") != key
            or header.get("length") != len(body)
            or header.get("sha256") != hashlib.sha256(body).hexdigest()
        ):
            return None
        payload = pickle.loads(body)  # noqa: S301 - run-private file we wrote, digest bound
    except (OSError, ValueError, TypeError, pickle.UnpicklingError):
        return None
    if not isinstance(payload, dict) or not validate(payload):
        return None
    return payload


def _read_entry(root: Path, key: str, validate: Callable[[Any], bool]) -> dict[str, Any] | None:
    path = _entry_path(root, key)
    if path.is_symlink() or not path.is_file():
        return None
    try:
        if path.stat().st_uid != os.getuid():
            return None
        blob = path.read_bytes()
    except OSError:
        return None
    return _decode(blob, key, validate)


def _publish(root: Path, key: str, payload: Mapping[str, Any]) -> None:
    blob = _encode(key, payload)
    target = _entry_path(root, key)
    fd, temporary = tempfile.mkstemp(prefix=f".{key}.", dir=root)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(blob)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    finally:
        with contextlib.suppress(OSError):
            os.unlink(temporary)


def _copy(payload: dict[str, Any]) -> dict[str, Any]:
    start = time.perf_counter()
    copied = copy.deepcopy(payload)
    _STATS["copy_s"] += time.perf_counter() - start
    return copied


def produce_shared(
    key: str,
    producer: Callable[[], dict[str, Any]],
    *,
    validate: Callable[[Any], bool],
    root: Path | None = None,
) -> dict[str, Any]:
    """One validated, defensively copied result for `key`, produced at most once on a hit.

    A `None` root (CI, disabled pilot or a test asking for no store) composes independently.
    """
    base = root if root is not None else _root()
    if base is None:
        start = time.perf_counter()
        result = producer()
        _trace("independent", key, time.perf_counter() - start)
        return result
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    memo_key = (str(base), key)
    cached = _MEMO.get(memo_key)
    if cached is not None:
        _STATS["hits"] += 1
        start = time.perf_counter()
        result = _copy(cached)
        _trace("memo_hit", key, time.perf_counter() - start)
        return result

    entry = _read_entry(base, key, validate)
    if entry is not None:
        _STATS["hits"] += 1
        _MEMO[memo_key] = entry
        start = time.perf_counter()
        result = _copy(entry)
        _trace("disk_hit", key, time.perf_counter() - start)
        return result
    if _entry_path(base, key).exists():
        _anomaly("corrupt_entry", key)

    lock = _lock_path(base, key)
    deadline = time.monotonic() + LOCK_TIMEOUT_S
    waited = 0.0
    token: bytes | None = None
    while token is None:
        token = _try_lock(lock)
        if token is not None:
            break
        if _break_lock(lock):
            _anomaly("stale_lock", key)
            continue
        if time.monotonic() >= deadline:
            _STATS["wait_s"] += waited
            _anomaly("lock_timeout", key)
            start = time.perf_counter()
            result = producer()
            _trace("timeout_produce", key, time.perf_counter() - start, waited)
            return result
        start = time.perf_counter()
        time.sleep(POLL_S)
        waited += time.perf_counter() - start
    _STATS["wait_s"] += waited
    try:
        rechecked = _read_entry(base, key, validate)
        if rechecked is not None:
            _STATS["hits"] += 1
            _MEMO[memo_key] = rechecked
            start = time.perf_counter()
            result = _copy(rechecked)
            if waited:
                _trace("wait", key, waited)
            _trace("recheck_hit", key, time.perf_counter() - start)
            return result
        start = time.perf_counter()
        payload = producer()
        elapsed = time.perf_counter() - start
        if not validate(payload):
            _anomaly("producer_schema", key)
            return _copy(payload)
        _STATS["produces"] += 1
        _publish(base, key, payload)
        _MEMO[memo_key] = payload
        start = time.perf_counter()
        result = _copy(payload)
        if waited:
            _trace("wait", key, waited)
        _trace("produce", key, elapsed, time.perf_counter() - start)
        return result
    finally:
        _unlock(lock, token)


def _night_frames(payload: Any, frames: Sequence[str]) -> bool:
    if set(payload) != {"page_plans", "facts", "desks"}:
        return False
    plans = payload["page_plans"]
    if not isinstance(plans, dict) or tuple(plans) != tuple(frames):
        return False
    return (
        all(isinstance(one, PagePlan) for one in plans.values())
        and isinstance(payload["facts"], dict)
        and all(isinstance(one, ItemFacts) for one in payload["facts"].values())
        and isinstance(payload["desks"], dict)
        and all(isinstance(one, DeskPlan) for one in payload["desks"].values())
    )


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@cache
def _engine_digest() -> str:
    helper = real_cache._compose_days()
    stages = helper.stages
    parts = [stages.key(name) for name in stages.STAGES]
    here = Path(__file__).resolve()
    service_file = sys.modules[compose_plans.__module__].__file__
    if service_file is None:
        raise RuntimeError("curated_compose has no file")
    owned = [here, Path(review.__file__).resolve(), Path(service_file).resolve()]
    for path in owned:
        parts.append(f"{path.name}:{_file_sha(path)}")
    return ":".join(parts)


def night_key(name: str, frames: Sequence[str] = ("a4", "phone")) -> str:
    """The full semantic fingerprint of one night's two-frame composition."""
    day_path = MEASURED / f"{name}.json"
    style = load_style()
    resolved = measured_day(day_path, MEASURED)
    style_sha = hashlib.sha256(style.model_dump_json().encode()).hexdigest()
    cuts_sha = hashlib.sha256(
        json.dumps(cuts_for(style), sort_keys=True, default=str, ensure_ascii=False).encode()
    ).hexdigest()
    document = {
        "schema": SCHEMA,
        "engine": _engine_digest(),
        "name": name,
        "day": _file_sha(day_path),
        "resolved": resolved.name,
        "resolved_sha": _file_sha(resolved),
        "style": style_sha,
        "cuts": cuts_sha,
        "desks": True,
        "preset": DEFAULT_PRESET,
        "frames": list(frames),
    }
    return hashlib.sha256(json.dumps(document, sort_keys=True).encode()).hexdigest()


def same_result(first: Any, second: Any) -> bool:
    """Exact semantic equality of two night results (ordered frames, facts and desks)."""

    def dump(value: Any) -> Any:
        if isinstance(value, PagePlan):
            return value.model_dump(mode="json")
        if isinstance(value, ItemFacts):
            return value.model_dump(mode="json")
        if isinstance(value, DeskPlan):
            return value.model_dump(mode="json")
        if isinstance(value, dict):
            if set(value) == {"page_plans", "facts", "desks"}:
                return {
                    "page_plans": [[str(k), dump(v)] for k, v in value["page_plans"].items()],
                    "facts": sorted([[str(k), dump(v)] for k, v in value["facts"].items()]),
                    "desks": sorted([[str(k), dump(v)] for k, v in value["desks"].items()]),
                }
            return sorted([[str(k), dump(v)] for k, v in value.items()])
        if isinstance(value, (list, tuple)):
            return [dump(v) for v in value]
        return value

    return dump(first) == dump(second)


def night_frames(name: str) -> Result:
    """The night's ordered `(a4, phone)` plans, facts and desks, copied for this caller."""
    frames = ("a4", "phone")
    key = night_key(name, frames)

    def produce() -> dict[str, Any]:
        one = one_day_edition(name, directory=MEASURED, desks=True, measured=MEASURED)
        facts = {item.item_id: item for item in one.pool}
        plans = compose_plans(
            style=load_style(), editorial=one.plan, facts=facts, frames=frames
        ).page_plans
        desks = {desk.desk_id: desk for desk in one.plan.desks}
        return {"page_plans": dict(plans), "facts": facts, "desks": desks}

    payload = produce_shared(key, produce, validate=lambda one: _night_frames(one, frames))
    plans, facts, desks = payload["page_plans"], payload["facts"], payload["desks"]
    return dict(plans), facts, desks
