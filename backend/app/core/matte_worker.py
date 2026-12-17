"""The child half of `matte_process`: read one row and one picture, cut it, write the plate.

Run as `python -m app.core.matte_worker` by `matte_process.run`. It is a fresh process per plate,
so the model's 13.6 GB of activations leave with the process. `MATTE_FAKE_MODEL=1` swaps the
model for a synthetic plate (same pipe, same kill, same memory release) so the isolation is
testable without a 1 GB weight file; `MATTE_FAKE_MB` and `MATTE_FAKE_SLEEP_S` make the child
allocate and pause so the parent-side proofs can see the memory leave and the timeout bite.
"""

from __future__ import annotations

import io
import json
import os
import struct
import sys
import time

LENGTH = struct.Struct(">Q")


def _read_exact(stream: object, count: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < count:
        chunk = stream.read(count - len(chunks))  # type: ignore[attr-defined]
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


def _fake(row: object, body: bytes) -> object | None:
    """A synthetic plate from the picture's own pixels: no model file, same measured arithmetic."""
    import numpy as np
    from PIL import Image

    from app.core import matte_image
    from app.core.subject_mask import Figure

    megabytes = int(os.environ.get("MATTE_FAKE_MB") or 0)
    hold = np.ones(megabytes * 1024 * 1024 // 8, dtype=np.float64) if megabytes > 0 else None
    pause = float(os.environ.get("MATTE_FAKE_SLEEP_S") or 0.0)
    if pause > 0:
        time.sleep(pause)
    try:
        with Image.open(io.BytesIO(body)) as opened:
            picture = opened.convert("RGB")
    except (OSError, ValueError):
        return None
    width, height = picture.size
    if width <= 0 or height <= 0:
        return None
    plate_w = min(width, 256)
    plate_h = max(1, round(height * plate_w / width))
    rgb = np.asarray(picture.resize((plate_w, plate_h)), dtype=np.float32) / 255.0
    alpha = np.zeros((plate_h, plate_w), dtype=np.float32)
    alpha[plate_h // 4 : 3 * plate_h // 4, plate_w // 4 : 3 * plate_w // 4] = 1.0
    if hold is not None:
        hold[0] = 0.0
    coverage = float((alpha >= 0.5).mean())
    ramp = matte_image.ramp_px(alpha)
    box = (0.25, 0.25, 0.75, 0.75)
    return matte_image.Matte(
        plate=matte_image.plate_bytes(rgb, alpha),
        model=str(getattr(row, "model", "fake")),
        kind=str(getattr(row, "kind", "photo")),
        cut=str(getattr(row, "cut", "general")),
        px_w=plate_w,
        px_h=plate_h,
        holds_px=matte_image.holds_px(plate_w, ramp, 5.0),
        ramp_px=round(ramp, 2),
        coverage=round(coverage, 3),
        box=box,
        figures=(Figure(box=box, coverage=round(coverage, 3)),),
        mask="fake",
        seconds=0.0,
    )


def main() -> int:
    stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
    raw_length = _read_exact(stdin, LENGTH.size)
    if len(raw_length) < LENGTH.size:
        return 2
    (header_len,) = LENGTH.unpack(raw_length)
    header = json.loads(_read_exact(stdin, header_len))
    body = _read_exact(stdin, int(header["body_len"]))
    from app.core import matte, matte_process

    raw_row = header["row"]
    row = matte.MatteRow(
        **{
            **raw_row,
            "mean": tuple(raw_row["mean"]),
            "std": tuple(raw_row["std"]),
            "hosts": tuple(raw_row.get("hosts") or ()),
            "picture_kinds": tuple(raw_row.get("picture_kinds") or ()),
        }
    )
    cut = _fake(row, body) if os.environ.get("MATTE_FAKE_MODEL") else matte.measure_plate(row, body)
    peak = round(_peak_rss_mb(), 1)
    if cut is None:
        reply = json.dumps({"ok": False, "reason": "no_subject", "peak_rss_mb": peak}).encode()
        plate = b""
    else:
        reply = json.dumps(
            {
                "ok": True,
                "matte": matte_process.matte_header(cut),  # type: ignore[arg-type]
                "peak_rss_mb": peak,
            }
        ).encode()
        plate = cut.plate  # type: ignore[attr-defined]
    stdout.write(LENGTH.pack(len(reply)))
    stdout.write(reply)
    stdout.write(plate)
    stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
