"""One matting attempt and its closed failure reason, separated from the model plumbing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

import numpy as np

from app.core.image_decode import decode_rgb
from app.core.matte_image import (
    Matte,
    decontaminate,
    holds_px,
    plate_bytes,
    ramp_px,
)
from app.core.subject_mask import boxed, compact

if TYPE_CHECKING:
    from app.core.matte import MatteRow

type CutoutFailure = Literal["no_subject", "inference_failed", "model_absent"]


@dataclass(frozen=True)
class CutoutAttempt:
    """One matting attempt: the plate when made, or the closed reason it was not."""

    matte: Matte | None = None
    why: CutoutFailure | None = None


def measure_plate_attempt(row: MatteRow, body: bytes) -> tuple[Matte | None, CutoutFailure | None]:
    """One picture cut by one model, and the closed reason when no plate is produced.

    The pass is the model's own forward, then three measured steps: the alpha is refined to the
    source's resolution with the image as its guide (the row's `refine`), the plate's edge is
    measured (`ramp_px`), and the old ground is unmixed out of the band (`decontaminate`). A
    model or runtime failure is `inference_failed`; only a valid alpha below the coverage row
    is `no_subject`.
    """
    from PIL import Image

    from app.core import matte

    chosen = matte.tools()
    if not matte.available(row):
        return None, "model_absent"
    picture = decode_rgb(body)
    if picture is None:
        return None, "inference_failed"
    width, height = picture.size
    if width <= 0 or height <= 0:
        return None, "inference_failed"
    plate_w = min(width, chosen.plate_max_px)
    plate_h = max(1, round(height * plate_w / width))
    import time

    started = time.perf_counter()
    try:
        alpha = matte._alpha(row, picture, (plate_w, plate_h), chosen)
    finally:
        matte.release()
    if alpha is None:
        return None, "inference_failed"
    coverage = float((alpha >= 0.5).mean())
    if coverage < chosen.min_coverage:
        return None, "no_subject"
    ramp = ramp_px(alpha)
    if ramp <= 0:
        return None, "inference_failed"
    region = boxed(alpha >= 0.5)
    if region is None:
        return None, "inference_failed"
    box, found = region
    small = picture.resize((plate_w, plate_h), Image.Resampling.LANCZOS)
    rgb = np.asarray(small, dtype=np.float32) / 255.0
    clean = decontaminate(rgb, alpha)
    return (
        Matte(
            plate=plate_bytes(clean, alpha),
            model=row.model,
            kind=row.kind,
            cut=row.cut,
            px_w=plate_w,
            px_h=plate_h,
            holds_px=holds_px(plate_w, ramp, chosen.hold_tolerance_px),
            ramp_px=round(ramp, 2),
            coverage=round(coverage, 3),
            box=box,
            figures=found,
            mask=compact(alpha >= 0.5, (plate_w, plate_h)),
            seconds=round(time.perf_counter() - started, 2),
        ),
        None,
    )


def measure_plate(row: MatteRow, body: bytes) -> Matte | None:
    """One picture cut by one model, in this process: the child half and the unit tests' seam."""
    return measure_plate_attempt(row, body)[0]


def attempt_of(row: MatteRow, body: bytes, *, timeout_s: float | None = None) -> CutoutAttempt:
    """One picture cut by one model, isolated in a child process, with its closed failure reason."""
    from app.core import matte

    if not matte.available(row):
        return CutoutAttempt(None, "model_absent")
    from app.core import matte_process

    cut, why = matte_process.run_outcome(row, body, timeout_s=timeout_s)
    if cut is not None:
        return CutoutAttempt(cut, None)
    reason: CutoutFailure = (
        why if why in ("no_subject", "inference_failed", "model_absent") else "inference_failed"
    )
    return CutoutAttempt(None, reason)


__all__ = [
    "CutoutAttempt",
    "CutoutFailure",
    "attempt_of",
    "measure_plate",
    "measure_plate_attempt",
]
