"""Run the matting model in a child process: the plate in, the plate out, the memory gone.

The forward is 7-10 s and **13.6 GB resident RSS** for `birefnet-portrait` (measured 2026-12-17).
Run in the worker process, that memory stays resident after the session is cleared (the allocator
keeps the arena), and a second picture in the same process measured 18.1 GB. A child process
returns every byte to the OS at exit (ArchiveBox/PhotoPrism's precedent: PhotoPrism runs
`pdftoppm` as a subprocess for exactly this reason), and a hung model is a killed child process
rather than a dead worker.

The wire is framed binary, not base64: a big-endian u64 header length, the JSON header, then the
raw bytes — the picture on the way in, the plate on the way out. Failure (a non-zero child, a
missing plate, a timeout) is `None`, the same answer an in-process refusal gave the caller.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import signal
import struct
import subprocess
import sys
import threading
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import psutil

from app.core.matte import MatteRow
from app.core.matte_image import Matte
from app.core.subject_mask import Figure

logger = logging.getLogger("app.pictures")

#: Header framing shared with the child: a big-endian unsigned 64-bit length.
LENGTH = struct.Struct(">Q")

#: How long a killed child is given to be reaped before the parent gives up on `communicate`.
REAP_S = 5.0

WORKER_HEADROOM_MB = 3072

MEMORY_POLL_S = 0.05


def backend_root() -> Path:
    """The `backend/` directory holding the `app` package, so the child can import it."""
    return Path(__file__).resolve().parents[2]


def child_env() -> dict[str, str]:
    """The child's environment: this process's, with `backend/` first on `PYTHONPATH`."""
    env = dict(os.environ)
    root = str(backend_root())
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{root}{os.pathsep}{existing}" if existing else root
    return env


def row_payload(row: MatteRow) -> dict[str, Any]:
    """One `MatteRow` as the pipe's JSON header spells it (every field, tuples as lists)."""
    return {
        "kind": row.kind,
        "cut": row.cut,
        "model": row.model,
        "file": row.file,
        "md5": row.md5,
        "bytes": row.bytes,
        "licence": row.licence,
        "url": row.url,
        "input_px": row.input_px,
        "mean": list(row.mean),
        "std": list(row.std),
        "sigmoid": row.sigmoid,
        "hosts": list(row.hosts),
        "picture_kinds": list(row.picture_kinds),
        "min_px": row.min_px,
        "lead_px": row.lead_px,
        "peak_mb": row.peak_mb,
        "max_per_run": row.max_per_run,
    }


def row_from_payload(data: Mapping[str, Any]) -> MatteRow:
    """The `MatteRow` a header's JSON spells, with its tuple fields restored."""
    return MatteRow(
        kind=str(data["kind"]),
        cut=str(data["cut"]),
        model=str(data["model"]),
        file=str(data["file"]),
        md5=str(data["md5"]),
        bytes=int(data["bytes"]),
        licence=str(data["licence"]),
        url=str(data["url"]),
        input_px=int(data["input_px"]),
        mean=(float(data["mean"][0]), float(data["mean"][1]), float(data["mean"][2])),
        std=(float(data["std"][0]), float(data["std"][1]), float(data["std"][2])),
        sigmoid=bool(data["sigmoid"]),
        hosts=tuple(str(v) for v in data.get("hosts", ())),
        picture_kinds=tuple(str(v) for v in data.get("picture_kinds", ())),
        min_px=int(data["min_px"]),
        lead_px=int(data["lead_px"]),
        peak_mb=int(data["peak_mb"]),
        max_per_run=int(data["max_per_run"]),
    )


def matte_header(cut: Matte) -> dict[str, Any]:
    """One `Matte` as the JSON header the child writes, without the plate bytes."""
    return {
        "model": cut.model,
        "kind": cut.kind,
        "cut": cut.cut,
        "px_w": cut.px_w,
        "px_h": cut.px_h,
        "holds_px": cut.holds_px,
        "ramp_px": cut.ramp_px,
        "coverage": cut.coverage,
        "box": [float(value) for value in cut.box],
        "figures": [
            {"box": [float(v) for v in figure.box], "coverage": float(figure.coverage)}
            for figure in cut.figures
        ],
        "mask": cut.mask,
        "seconds": cut.seconds,
    }


def matte_from_header(header: Mapping[str, Any], plate: bytes) -> Matte:
    """The `Matte` a child's JSON header and plate bytes spell."""
    box = header["box"]
    figures = tuple(
        Figure(
            box=(float(f["box"][0]), float(f["box"][1]), float(f["box"][2]), float(f["box"][3])),
            coverage=float(f["coverage"]),
        )
        for f in header.get("figures", [])
    )
    return Matte(
        plate=plate,
        model=str(header["model"]),
        kind=str(header["kind"]),
        cut=str(header["cut"]),
        px_w=int(header["px_w"]),
        px_h=int(header["px_h"]),
        holds_px=int(header["holds_px"]),
        ramp_px=float(header["ramp_px"]),
        coverage=float(header["coverage"]),
        box=(float(box[0]), float(box[1]), float(box[2]), float(box[3])),
        figures=figures,
        mask=str(header["mask"]),
        seconds=float(header["seconds"]),
    )


def _timeout(timeout_s: float | None) -> float:
    if timeout_s is not None:
        return max(0.1, float(timeout_s))
    from app.core import matte

    return float(matte.tools().max_seconds)


def _watch_memory(
    proc: subprocess.Popen[bytes],
    limit_mb: float,
    exceeded: threading.Event,
    stop: threading.Event,
) -> None:
    try:
        child = psutil.Process(proc.pid)
        created = child.create_time()
    except psutil.Error:
        return
    cap = limit_mb * 1024 * 1024
    while not stop.is_set():
        if proc.poll() is not None:
            return
        try:
            if child.memory_info().rss > cap:
                if psutil.Process(proc.pid).create_time() != created:
                    return
                exceeded.set()
                with contextlib.suppress(OSError, ProcessLookupError, PermissionError):
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                return
        except psutil.Error:
            return
        stop.wait(MEMORY_POLL_S)


def _kill(proc: subprocess.Popen[bytes]) -> None:
    """Kill the child's whole process group (it is its own session) and reap it: no orphan."""
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except (OSError, ProcessLookupError, PermissionError):
        with contextlib.suppress(OSError):
            proc.kill()
    try:
        proc.communicate(timeout=REAP_S)
    except (subprocess.TimeoutExpired, ValueError, OSError):
        try:
            proc.wait(timeout=REAP_S)
        except subprocess.TimeoutExpired:
            logger.warning("matte child did not reap after kill pid=%s", proc.pid)


def run_outcome(
    row: MatteRow, body: bytes, *, timeout_s: float | None = None
) -> tuple[Matte | None, str | None]:
    """One picture cut in a child process, or the closed failure reason it produced.

    A timeout, memory kill, non-zero exit or malformed reply is `inference_failed`; a worker
    that answered `no_subject` keeps that distinction.
    """
    request = json.dumps({"row": row_payload(row), "body_len": len(body)}).encode()
    payload = LENGTH.pack(len(request)) + request + body
    limit = _timeout(timeout_s)
    cap = float(max(1, row.peak_mb + WORKER_HEADROOM_MB))
    proc = subprocess.Popen(
        [sys.executable, "-m", "app.core.matte_worker"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=child_env(),
        start_new_session=True,
    )
    exceeded = threading.Event()
    stop = threading.Event()
    watcher = threading.Thread(target=_watch_memory, args=(proc, cap, exceeded, stop), daemon=True)
    watcher.start()
    try:
        out, _ = proc.communicate(payload, timeout=limit)
    except subprocess.TimeoutExpired:
        _kill(proc)
        logger.warning("matte child timed out after %.0fs pid=%s", limit, proc.pid)
        return None, "inference_failed"
    except BaseException:
        _kill(proc)
        raise
    finally:
        stop.set()
        watcher.join(timeout=REAP_S)
    if exceeded.is_set():
        _kill(proc)
        logger.warning("matte child exceeded %.0f MB pid=%s", cap, proc.pid)
        return None, "inference_failed"
    if proc.returncode != 0 or len(out) < LENGTH.size:
        logger.warning("matte child failed rc=%s pid=%s", proc.returncode, proc.pid)
        return None, "inference_failed"
    (header_len,) = LENGTH.unpack(out[: LENGTH.size])
    rest = out[LENGTH.size :]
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
        return None, reason if reason in (
            "no_subject",
            "inference_failed",
            "model_absent",
        ) else "inference_failed"
    return matte_from_header(header["matte"], rest[header_len:]), None


def run(row: MatteRow, body: bytes, *, timeout_s: float | None = None) -> Matte | None:
    """One picture cut in a child process, or `None` when the child refuses, fails or times out."""
    return run_outcome(row, body, timeout_s=timeout_s)[0]


__all__ = [
    "LENGTH",
    "backend_root",
    "child_env",
    "matte_from_header",
    "matte_header",
    "row_from_payload",
    "row_payload",
    "run",
    "run_outcome",
]
