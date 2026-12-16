"""Answer the recorder's one fixed report request over its owner-only socket.

Split out of `app/telemetry.py` so the recorder stays under its size budget:
the recorder owns its DuckDB connection and this module performs the bounded
read-only report, including the closed segments rotated earlier.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb

from app.telemetry_retention import acquire_lease, maintenance_lock


def answer(
    client: Any,
    *,
    conn: Any,
    archived: list[Path],
    directory: Path,
    dropped: int,
    history_lost: bool,
    process: Any,
    latest_cpu: float | None,
    cpu_window_ms: int,
) -> bool:
    """Send one fixed report over ``client``; returns the updated history_lost."""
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
            with maintenance_lock(directory):
                for path in reversed(archived):
                    archive_lease = None
                    archive = None
                    try:
                        archive_lease = acquire_lease(directory, path.stem)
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
            samples = sorted(samples, key=lambda sample: sample[0], reverse=True)[:120]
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
                "dropped": dropped,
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
    return history_lost
