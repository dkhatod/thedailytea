"""The child half of `matte_process`: read one row and one picture, cut it, write the plate.

Run as `python -m app.core.matte_worker` by `matte_process.run`. It is a fresh process per plate,
so the model's 13.6 GB of activations leave with the process. `MATTE_FAKE_MODEL=1` swaps the
model for a synthetic plate (same pipe, same kill, same memory release) so the isolation is
testable without a 1 GB weight file; `MATTE_FAKE_MB` and `MATTE_FAKE_SLEEP_S` make the child
allocate and pause so the parent-side proofs can see the memory leave and the timeout bite.
"""

from __future__ import annotations

import json
import os
import struct
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from app.core.matte_fake import _fake as _fake

if TYPE_CHECKING:
    from app.core.matte_image import Matte

LENGTH = struct.Struct(">Q")


def _read_exact(stream: Any, count: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < count:
        chunk = stream.read(count - len(chunks))
        if not chunk:
            break
        chunks.extend(chunk)
    return bytes(chunks)


def _peak_rss_mb() -> float:
    """This process's own high-water RSS in MB (the parent reads it to prove the child paid it)."""
    import resource

    raw = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    # macOS reports bytes; Linux reports kilobytes.
    return raw / (1024 * 1024) if sys.platform == "darwin" else raw / 1024.0


def main() -> int:
    stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
    raw_length = _read_exact(stdin, LENGTH.size)
    if len(raw_length) < LENGTH.size:
        return 2
    (header_len,) = LENGTH.unpack(raw_length)
    header = json.loads(_read_exact(stdin, header_len))
    body = _read_exact(stdin, int(header["body_len"]))
    from app.core import matte, matte_process

    row = matte_process.row_from_payload(header["row"])
    cut: Matte | None
    why: str | None
    if os.environ.get("MATTE_FAKE_MODEL"):
        cut = _fake(row, body)
        why = "inference_failed" if cut is None else None
    else:
        cut, why = matte.measure_plate_attempt(row, body)
    report = os.environ.get("MATTE_WORKER_REPORT")
    if report:
        Path(report).write_text(json.dumps({"peak_rss_mb": round(_peak_rss_mb(), 1)}))
    peak = round(_peak_rss_mb(), 1)
    if cut is None:
        reply = json.dumps(
            {"ok": False, "reason": why or "inference_failed", "peak_rss_mb": peak}
        ).encode()
        plate = b""
    else:
        reply = json.dumps(
            {
                "ok": True,
                "matte": matte_process.matte_header(cut),
                "peak_rss_mb": peak,
            }
        ).encode()
        plate = cut.plate
    stdout.write(LENGTH.pack(len(reply)))
    stdout.write(reply)
    stdout.write(plate)
    stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
