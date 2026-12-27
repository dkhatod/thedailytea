"""One matting child process run: the framed plate out, or a closed failure reason."""

from __future__ import annotations

import json
import subprocess
import sys
import threading
from typing import TYPE_CHECKING

from app.core.matte_image import Matte

if TYPE_CHECKING:
    from app.core.matte import MatteRow


def run_outcome(
    row: MatteRow, body: bytes, *, timeout_s: float | None = None
) -> tuple[Matte | None, str | None]:
    """One picture cut in a child process, or the closed failure reason it produced.

    A timeout, memory kill, non-zero exit or malformed reply is `inference_failed`; a worker
    that answered `no_subject` keeps that distinction.
    """
    from app.core import matte_process as process

    request = json.dumps({"row": process.row_payload(row), "body_len": len(body)}).encode()
    payload = process.LENGTH.pack(len(request)) + request + body
    limit = process._timeout(timeout_s)
    cap = float(max(1, row.peak_mb + process.WORKER_HEADROOM_MB))
    proc = subprocess.Popen(
        [sys.executable, "-m", "app.core.matte_worker"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=process.child_env(),
        start_new_session=True,
    )
    exceeded = threading.Event()
    stop = threading.Event()
    watcher = threading.Thread(
        target=process._watch_memory, args=(proc, cap, exceeded, stop), daemon=True
    )
    watcher.start()
    try:
        out, _ = proc.communicate(payload, timeout=limit)
    except subprocess.TimeoutExpired:
        process._kill(proc)
        process.logger.warning("matte child timed out after %.0fs pid=%s", limit, proc.pid)
        return None, "inference_failed"
    except BaseException:
        process._kill(proc)
        raise
    finally:
        stop.set()
        watcher.join(timeout=process.REAP_S)
    if exceeded.is_set():
        process._kill(proc)
        process.logger.warning("matte child exceeded %.0f MB pid=%s", cap, proc.pid)
        return None, "inference_failed"
    if proc.returncode != 0 or len(out) < process.LENGTH.size:
        process.logger.warning("matte child failed rc=%s pid=%s", proc.returncode, proc.pid)
        return None, "inference_failed"
    (header_len,) = process.LENGTH.unpack(out[: process.LENGTH.size])
    rest = out[process.LENGTH.size :]
    if len(rest) < header_len:
        return None, "inference_failed"
    try:
        header = json.loads(rest[:header_len])
    except ValueError:
        return None, "inference_failed"
    if not isinstance(header, dict):
        return None, "inference_failed"
    if not header.get("ok"):
        reason = header.get("reason")
        return None, (
            reason
            if reason in ("no_subject", "inference_failed", "model_absent")
            else "inference_failed"
        )
    return process.matte_from_header(header["matte"], rest[header_len:]), None


def run(row: MatteRow, body: bytes, *, timeout_s: float | None = None) -> Matte | None:
    """One picture cut in a child process, or `None` when the child refuses, fails or times out."""
    return run_outcome(row, body, timeout_s=timeout_s)[0]


__all__ = ["run", "run_outcome"]
