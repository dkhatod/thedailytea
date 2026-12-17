"""The matte's own measured arithmetic: the plate, its edge, its hold, its decontaminated pixels.

Split out of `matte.py` when that module reached its 546-line budget (the child-process isolation
needed room there): nothing here runs a model, loads a weight file or reads the tools file. Every
function is a pure function of arrays and bytes, which is what lets the child process
(`matte_worker`) reuse the same plate arithmetic as the in-process path.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

import numpy as np

from app.core.subject_mask import Box, Figure

#: The plate's format. Lossless: a lossy alpha would fray every hair the model found.
PLATE_FORMAT = "WEBP"


@dataclass(frozen=True)
class Matte:
    """One measured cut-out: the plate's bytes and every number a page may ask of it."""

    plate: bytes
    model: str
    kind: str
    cut: str
    px_w: int
    px_h: int
    holds_px: int
    ramp_px: float
    coverage: float
    box: Box
    figures: tuple[Figure, ...]
    mask: str
    seconds: float


def ramp_px(alpha: np.ndarray, lo: float = 0.2, hi: float = 0.8) -> float:
    """The typical width of the alpha's outside-to-inside crossing, in px (the edge's own ramp).

    A run of partial alpha counts only when it leaves a real outside and reaches a real inside:
    one crossing of the silhouette, along a row and along a column. A 1 px anti-aliased edge reads
    1-2; a 32-column mask resampled to a cover reads 8-14; the median is the typical edge, so one
    soft corner cannot speak for the whole plate (measured, BRIEF-MK1: today's mask 17-56 px).
    """
    widths: list[int] = []
    for grid in (alpha, alpha.T):
        rows, columns = grid.shape
        for y in range(rows):
            row = grid[y]
            middle = (row > lo) & (row < hi)
            if not middle.any():
                continue
            edges = np.flatnonzero(np.diff(np.concatenate(([0], middle.astype(np.int8), [0]))))
            for start, end in zip(edges[0::2], edges[1::2], strict=True):
                before = row[start - 1] if start > 0 else 0.0
                after = row[end] if end < columns else 0.0
                if (before <= lo and after >= hi) or (before >= hi and after <= lo):
                    widths.append(int(end - start))
    if not widths:
        return 0.0
    return float(np.median(np.asarray(widths, dtype=np.float32)))


def holds_px(px_w: int, ramp: float, tolerance_px: float) -> int:
    """The print width this edge holds: a ramp wider than the tolerance holds a smaller size.

    Scale-invariant by construction: the ramp and the plate's width scale together, so upscaling a
    soft matte never raises its hold. Never above 1:1: a cut-out printed bigger than its pixels is
    interpolated, and FD1 states the same rule for every plate.
    """
    if ramp <= 0:
        return 0
    return int(min(px_w, round(px_w * tolerance_px / ramp)))


def decontaminate(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """Unmix the old ground out of the soft edge: `F = C + ((1-a)/a)(C - B)`.

    A matte states *where* the figure is; the pixels in its band are still a blend of figure and
    the ground the photograph was taken against. Composited on another ground, that blend is the
    halo. `B` is estimated from the pixels the matte calls background (a normalised blur, so it
    follows a gradient instead of assuming one colour) and the blend is solved for the figure.
    """
    from PIL import Image, ImageFilter

    radius = 8.0
    mask = (alpha <= 0.05).astype(np.float32)
    weight = (
        np.asarray(
            Image.fromarray((mask * 255).astype("uint8"), "L").filter(
                ImageFilter.GaussianBlur(radius)
            ),
            np.float32,
        )
        / 255.0
    )
    ground = np.zeros_like(rgb)
    for channel in range(3):
        blurred = Image.fromarray((rgb[..., channel] * mask * 255).astype("uint8"), "L").filter(
            ImageFilter.GaussianBlur(radius)
        )
        ground[..., channel] = np.asarray(blurred, np.float32) / 255.0 / np.maximum(weight, 1e-3)
    share = alpha[..., None]
    lifted = rgb + ((1.0 - share) / np.maximum(share, 0.08)) * (rgb - ground)
    return np.clip(lifted, 0.0, 1.0)


def guided_filter(guide: np.ndarray, source: np.ndarray, radius: int, eps: float) -> np.ndarray:
    """He, Sun & Tang's guided filter: the source's edge snapped to the guide's own structure.

    Shipped as a row (`refine.method`), not as the default: measured on the 12 pictures at 2x
    (BRIEF-MK1), it softens more than it sharpens (Jensen's 5 px crossing became 6-8), because a
    1024-native alpha upscaled to 2040 carries no detail for a 2x guide to find. A 4x or 8x
    upscale is the case it wins; the row is how that case is chosen, with no code.
    """
    channels = guide[None] if guide.ndim == 2 else guide.transpose(2, 0, 1)
    mean_p = _box(source, radius)
    total = np.zeros_like(source)
    for channel in channels:
        mean_i = _box(channel, radius)
        variance_i = _box(channel * channel, radius) - mean_i * mean_i
        covariance = _box(channel * source, radius) - mean_i * mean_p
        a = covariance / (variance_i + eps)
        b = mean_p - a * mean_i
        total += _box(a, radius) * channel + _box(b, radius)
    refined = np.clip(total / len(channels), 0.0, 1.0)
    # The certain regions stay certain: a guide's texture inside a flat skin area must never
    # punch a hole in the figure (measured: 1e-6 eps speckled a face at r=1).
    refined = np.where(source >= 0.98, 1.0, np.where(source <= 0.02, 0.0, refined))
    return refined


def _box(values: np.ndarray, radius: int) -> np.ndarray:
    """Mean over a (2r+1) square window, from an integral image: O(n), any radius."""
    padded = np.pad(values, radius, mode="edge")
    cumulative = np.pad(padded.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    side = 2 * radius + 1
    rows, columns = values.shape
    total = (
        cumulative[side : side + rows, side : side + columns]
        - cumulative[0:rows, side : side + columns]
        - cumulative[side : side + rows, 0:columns]
        + cumulative[0:rows, 0:columns]
    )
    return total / (side * side)


def plate_bytes(rgb: np.ndarray, alpha: np.ndarray) -> bytes:
    """The plate: the figure's own pixels with the matte's alpha, lossless."""
    from PIL import Image

    image = Image.fromarray(
        (np.dstack([np.clip(rgb, 0.0, 1.0), alpha]) * 255).astype("uint8"), "RGBA"
    )
    buffer = io.BytesIO()
    image.save(buffer, format=PLATE_FORMAT, lossless=True, quality=100, method=4)
    return buffer.getvalue()


__all__ = [
    "PLATE_FORMAT",
    "Matte",
    "decontaminate",
    "guided_filter",
    "holds_px",
    "plate_bytes",
    "ramp_px",
]
