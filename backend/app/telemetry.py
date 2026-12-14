"""Local performance recorder: one store, two span kinds.

`span` records a job pipeline stage (the worker); `http_span` records one HTTP
request (the API). Both land as fixed-shape rows in the same private DuckDB
file, so `observe ingest` copies them into the visibility lake and the canned
reports answer "what is slow, and did this change make it worse?" from data.
A request span answers what a reader feels: which route (template, never a raw
path), how long it took, how many queries it needed, how many rows came back.

Only fixed fields enter the store. The database owner answers fixed reports over
an owner-only Unix socket; other processes never open the active DuckDB file.
A soft retention budget is experimental; do not enable in production yet.
"""

from __future__ import annotations

import errno
import hashlib
import json
import logging
import os
import queue
import re
import shutil
import socket
import stat
import threading
import time
import uuid
from contextlib import suppress
from pathlib import Path

import duckdb
import psutil

from app.telemetry_retention import acquire_lease, maintenance_lock, prune_inactive

logger = logging.getLogger("app.telemetry")
_SOURCE_STAGES = frozenset({"source", "fetch", "store"})
_ALLOWED = frozenset({"refresh", "pictures", "compose", "persist", "job"}) | _SOURCE_STAGES
_OUTCOMES = frozenset({"ok", "partial", "skipped", "failed", "cancelled"})
_QUEUE_SIZE = 2048
# Request spans outnumber job stages by orders of magnitude; a bounded queue
# plus `dropped` keeps a traffic spike from becoming unbounded memory.
_PRODUCT_QUEUE_SIZE = 8192
_PRODUCT_METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"})
# A route template as FastAPI writes it. Anything else (a raw path with an id,
# a client-chosen string) is refused: cardinality is a contract here.
_ROUTE = re.compile(r"/[A-Za-z0-9_{}/.\-<>:]*")
_MAX_BYTES = 64 * 1024 * 1024
_SEGMENT_BYTES = 8 * 1024 * 1024
_MIN_FREE_BYTES = 256 * 1024 * 1024
_RETENTION_SECONDS = 7 * 24 * 60 * 60
_SAMPLE_INTERVAL_SECONDS = 2.0


def _create_tables(conn: duckdb.DuckDBPyConnection) -> None:
    """Create the fixed tables; called once per segment, including on rotation."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS spans "
        "(job_id VARCHAR, stage VARCHAR, duration_ms BIGINT, outcome VARCHAR, "
        "source_id VARCHAR, ended_unix_ms BIGINT)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS product_spans "
        "(span_id VARCHAR, method VARCHAR, route VARCHAR, status INTEGER, "
        "duration_ms DOUBLE, query_count BIGINT, rows_returned BIGINT, "
        "response_bytes BIGINT, ended_unix_ms BIGINT, "
        "PRIMARY KEY (span_id, ended_unix_ms))"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS resource_samples "
        "(unix_ms BIGINT, rss_bytes BIGINT, cpu_percent DOUBLE, window_ms BIGINT)"
    )


class PerformanceRecorder:
    """A best-effort recorder; errors and overload never escape to the caller."""

    def __init__(self, directory: Path, *, worker_id: str) -> None:
        self.directory = directory
        name = hashlib.sha256(worker_id.encode()).hexdigest()[:16]
        self.database_path = directory / f"{name}.duckdb"
        self.socket_path = directory / f"{name}.sock"
        self._queue: queue.Queue[tuple[str, str, int, str, str | None, int]] = queue.Queue(
            _QUEUE_SIZE
        )
        self._product_queue: queue.Queue[tuple[str, str, str, int, float, int, int, int, int]] = (
            queue.Queue(_PRODUCT_QUEUE_SIZE)
        )
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._thread: threading.Thread | None = None
        self.dropped = 0

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="performance-recorder", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=2)

    def span(
        self,
        job_id: str,
        stage: str,
        duration_ms: int,
        outcome: str,
        *,
        source_id: str | None = None,
    ) -> None:
        if stage not in _ALLOWED or outcome not in _OUTCOMES:
            self.dropped += 1
            return
        # Jobs use integer IDs; reject arbitrary strings to avoid storing content.
        if not job_id.isascii() or not job_id.isdecimal() or len(job_id) > 20:
            self.dropped += 1
            return
        if (stage in _SOURCE_STAGES) != (source_id is not None):
            self.dropped += 1
            return
        if source_id is not None:
            try:
                source_id = str(uuid.UUID(source_id))
            except (ValueError, TypeError, AttributeError):
                self.dropped += 1
                return
        try:
            self._queue.put_nowait(
                (
                    job_id,
                    stage,
                    max(0, int(duration_ms)),
                    outcome,
                    source_id,
                    time.time_ns() // 1_000_000,
                )
            )
        except queue.Full:
            self.dropped += 1

    def http_span(
        self,
        *,
        method: str,
        route: str,
        status: int,
        duration_ms: float,
        query_count: int,
        rows_returned: int,
        response_bytes: int,
    ) -> None:
        """Record one HTTP request; anything off the fixed shape is dropped.

        The id is ours and random: it makes the row unique for the lake's
        dedupe and carries nothing a client chose.
        """
        if (
            method not in _PRODUCT_METHODS
            or not isinstance(route, str)
            or len(route) > 200
            or _ROUTE.fullmatch(route) is None
            or not isinstance(status, int)
            or not 0 <= status <= 599
        ):
            self.dropped += 1
            return
        try:
            self._product_queue.put_nowait(
                (
                    uuid.uuid4().hex,
                    method,
                    route,
                    status,
                    max(0.0, float(duration_ms)),
                    max(0, int(query_count)),
                    max(0, int(rows_returned)),
                    max(0, int(response_bytes)),
                    time.time_ns() // 1_000_000,
                )
            )
        except queue.Full:
            self.dropped += 1

    def close(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    def _run(self) -> None:
        server = None
        conn = None
        lease = None
        bound = False
        try:
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            info = self.directory.lstat()
            if self.directory.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise PermissionError("telemetry directory must be private and owned by the worker")
            prune_inactive(
                self.directory,
                older_than=time.time() - _RETENTION_SECONDS,
                max_bytes=_MAX_BYTES // 2,
            )
            with maintenance_lock(self.directory):
                lease = acquire_lease(self.directory, self.database_path.stem)
            server = socket.socket(socket.AF_UNIX)
            # A crashed owner may leave its socket behind. The lease excludes another
            # cooperating worker; only remove an actual socket that refuses connections.
            if self.socket_path.exists() and stat.S_ISSOCK(self.socket_path.lstat().st_mode):
                with socket.socket(socket.AF_UNIX) as probe:
                    probe.settimeout(0.2)
                    if probe.connect_ex(str(self.socket_path)) == errno.ECONNREFUSED:
                        self.socket_path.unlink()
            server.bind(str(self.socket_path))
            bound = True
            os.chmod(self.socket_path, 0o600)
            conn = duckdb.connect(str(self.database_path))
            _create_tables(conn)
            server.listen(4)
            server.settimeout(0.1)
            self._ready.set()
            process = psutil.Process()
            process.cpu_percent(interval=None)  # prime the non-blocking process sampler
            with maintenance_lock(self.directory):
                archived = sorted(
                    (
                        path
                        for path in self.directory.glob("*.duckdb")
                        if path != self.database_path
                        and not path.is_symlink()
                        and re.fullmatch(r"[0-9a-f]{16}\.duckdb", path.name)
                    ),
                    key=lambda path: path.stat().st_mtime,
                )
            history_lost = len(archived) > 32
            archived = archived[-32:]
            cpu_sampled_at = time.monotonic()
            next_sample = cpu_sampled_at + _SAMPLE_INTERVAL_SECONDS
            latest_cpu = None
            cpu_window_ms = 0
            next_prune = cpu_sampled_at + 60

            def within_budget() -> bool:
                size = sum(
                    p.stat().st_size
                    for p in self.directory.iterdir()
                    if p.is_file() and not p.is_symlink()
                )
                return (
                    size < _MAX_BYTES and shutil.disk_usage(self.directory).free >= _MIN_FREE_BYTES
                )

            while (
                not self._stop.is_set()
                or not self._queue.empty()
                or not self._product_queue.empty()
            ):
                wrote = False
                now = time.monotonic()
                if now >= next_prune:
                    prune_inactive(
                        self.directory,
                        older_than=time.time() - _RETENTION_SECONDS,
                        max_bytes=_MAX_BYTES // 2,
                    )
                    next_prune = now + 60
                if now >= next_sample:
                    cpu_window_ms = round((now - cpu_sampled_at) * 1000)
                    cpu_sampled_at = now
                    latest_cpu = process.cpu_percent(interval=None)
                    if within_budget():
                        conn.execute(
                            "INSERT INTO resource_samples VALUES (?, ?, ?, ?)",
                            [
                                time.time_ns() // 1_000_000,
                                process.memory_info().rss,
                                latest_cpu,
                                cpu_window_ms,
                            ],
                        )
                        wrote = True
                    else:
                        self.dropped += 1
                    next_sample = now + _SAMPLE_INTERVAL_SECONDS
                batch = []
                while len(batch) < 100:
                    try:
                        batch.append(self._queue.get_nowait())
                    except queue.Empty:
                        break
                product_batch = []
                while len(product_batch) < 100:
                    try:
                        product_batch.append(self._product_queue.get_nowait())
                    except queue.Empty:
                        break
                if batch or product_batch:
                    if not within_budget():
                        self.dropped += len(batch) + len(product_batch)
                    else:
                        if batch:
                            conn.executemany("INSERT INTO spans VALUES (?, ?, ?, ?, ?, ?)", batch)
                        if product_batch:
                            conn.executemany(
                                "INSERT INTO product_spans (span_id, method, route, status,"
                                " duration_ms, query_count, rows_returned, response_bytes,"
                                " ended_unix_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                product_batch,
                            )
                        wrote = True
                if wrote:
                    segment_size = sum(
                        p.stat().st_size for p in self.directory.glob(self.database_path.name + "*")
                    )
                    if segment_size >= _SEGMENT_BYTES:
                        conn.close()
                        conn = None
                        archived.append(self.database_path)
                        if len(archived) > 32:
                            archived.pop(0)
                            history_lost = True
                        lease.close()
                        lease = None
                        new_name = hashlib.sha256(uuid.uuid4().bytes).hexdigest()[:16]
                        self.database_path = self.directory / f"{new_name}.duckdb"
                        with maintenance_lock(self.directory):
                            lease = acquire_lease(self.directory, new_name)
                        conn = duckdb.connect(str(self.database_path))
                        _create_tables(conn)
                try:
                    client, _ = server.accept()
                except TimeoutError:
                    continue
                with client:
                    client.settimeout(0.2)
                    try:
                        data = client.recv(4096)
                        query = json.loads(data)
                        if not isinstance(query, dict):
                            query = {}
                        job = query.get("job_id", "")
                        if (
                            query.get("command") != "report"
                            or not isinstance(job, str)
                            or len(job) > 64
                        ):
                            result = {"error": "unsupported_command"}
                        else:
                            rows = conn.execute(
                                "SELECT stage, duration_ms, outcome, source_id, ended_unix_ms "
                                "FROM spans WHERE job_id = ? LIMIT 500",
                                [job],
                            ).fetchall()
                            samples = conn.execute(
                                "SELECT unix_ms, rss_bytes, cpu_percent, window_ms "
                                "FROM resource_samples ORDER BY unix_ms DESC LIMIT 120"
                            ).fetchall()
                            with maintenance_lock(self.directory):
                                for path in reversed(archived):
                                    archive_lease = None
                                    archive = None
                                    try:
                                        archive_lease = acquire_lease(self.directory, path.stem)
                                        if not path.exists():
                                            history_lost = True
                                            continue
                                        archive = duckdb.connect(str(path), read_only=True)
                                        rows.extend(
                                            archive.execute(
                                                "SELECT stage, duration_ms, outcome, source_id, "
                                                "ended_unix_ms FROM spans "
                                                "WHERE job_id = ? LIMIT 500",
                                                [job],
                                            ).fetchall()
                                        )
                                        samples.extend(
                                            archive.execute(
                                                "SELECT unix_ms, rss_bytes, cpu_percent, window_ms "
                                                "FROM resource_samples "
                                                "ORDER BY unix_ms DESC LIMIT 120"
                                            ).fetchall()
                                        )
                                    except (OSError, duckdb.Error):
                                        history_lost = True
                                    finally:
                                        if archive is not None:
                                            archive.close()
                                        if archive_lease is not None:
                                            archive_lease.close()
                            rows = rows[:500]
                            samples = sorted(samples, key=lambda sample: sample[0], reverse=True)[
                                :120
                            ]
                            result = {
                                "spans": [
                                    {
                                        "stage": r[0],
                                        "duration_ms": r[1],
                                        "outcome": r[2],
                                        "source_id": r[3],
                                        "ended_unix_ms": r[4],
                                    }
                                    for r in rows
                                ],
                                "dropped": self.dropped,
                                "history_lost": history_lost,
                                "resource_scope": "worker_process",
                                "worker_rss_bytes": process.memory_info().rss,
                                "worker_cpu_percent": latest_cpu,
                                "cpu_window_ms": cpu_window_ms,
                                "resource_samples": [
                                    {
                                        "unix_ms": sample[0],
                                        "rss_bytes": sample[1],
                                        "cpu_percent": sample[2],
                                        "window_ms": sample[3],
                                    }
                                    for sample in samples
                                ],
                            }
                        client.sendall(json.dumps(result, separators=(",", ":")).encode() + b"\n")
                    except (OSError, ValueError, TypeError):
                        pass
        except Exception as exc:
            logger.warning("performance recorder unavailable: %s", type(exc).__name__)
        finally:
            self._ready.set()
            if server:
                server.close()
                if bound:
                    with suppress(OSError):
                        self.socket_path.unlink(missing_ok=True)
            if conn:
                conn.close()
            if lease:
                lease.close()
