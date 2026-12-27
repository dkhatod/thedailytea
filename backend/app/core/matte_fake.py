"""The synthetic matte plate for worker isolation tests, with no model file."""

from __future__ import annotations

import os
import time
from typing import TYPE_CHECKING

import numpy as np

from app.core import matte_image
from app.core.image_decode import decode_rgb
from app.core.subject_mask import Figure

if TYPE_CHECKING:
    from app.core.matte_image import Matte


def _fake(row: object, body: bytes) -> Matte | None:
    """A synthetic plate from the picture's own pixels: no model file, same measured arithmetic."""
    megabytes = int(os.environ.get("MATTE_FAKE_MB") or 0)
    hold = np.ones(megabytes * 1024 * 1024 // 8, dtype=np.float64) if megabytes > 0 else None
    pause = float(os.environ.get("MATTE_FAKE_SLEEP_S") or 0.0)
    if pause > 0:
        time.sleep(pause)
    picture = decode_rgb(body)
    if picture is None:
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


__all__ = ["_fake"]
