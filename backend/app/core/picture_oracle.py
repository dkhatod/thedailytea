"""Independent decode, size and quality measurements for a candidate picture."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass(frozen=True)
class ImageMetrics:
    """Luma SSIM, PSNR, relative gradient error and alpha MAE of a decoded candidate."""

    ssim: float
    psnr: float
    edge: float
    alpha_mae: float | None = None


def _luma(image: Any) -> np.ndarray:
    if image.mode in ("RGBA", "LA", "P"):
        if image.mode != "RGBA":
            image = image.convert("RGBA")
        from PIL import Image

        background = Image.new("RGBA", image.size, (255, 255, 255, 255))
        image = Image.alpha_composite(background, image).convert("RGB")
    else:
        image = image.convert("RGB")
    pixels = np.asarray(image, dtype=np.float32)
    return pixels[..., 0] * 0.2126 + pixels[..., 1] * 0.7152 + pixels[..., 2] * 0.0722


def _box_mean(values: np.ndarray, window: int) -> np.ndarray:
    height, width = values.shape
    integral = np.zeros((height + 1, width + 1), dtype=np.float64)
    integral[1:, 1:] = np.cumsum(np.cumsum(values, axis=0), axis=1)
    rows = np.arange(height - window + 1)
    cols = np.arange(width - window + 1)
    total = (
        integral[rows[:, None] + window, cols[None, :] + window]
        - integral[rows[:, None], cols[None, :] + window]
        - integral[rows[:, None] + window, cols[None, :]]
        + integral[rows[:, None], cols[None, :]]
    )
    return total / (window * window)


def ssim_luma(reference: np.ndarray, candidate: np.ndarray, window: int = 8) -> float:
    if reference.shape != candidate.shape:
        return 0.0
    height, width = reference.shape
    window = min(window, height, width)
    if window < 1:
        return 1.0 if np.array_equal(reference, candidate) else 0.0
    first = reference.astype(np.float64)
    second = candidate.astype(np.float64)
    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2
    mu1 = _box_mean(first, window)
    mu2 = _box_mean(second, window)
    sigma1 = _box_mean(first * first, window) - mu1 * mu1
    sigma2 = _box_mean(second * second, window) - mu2 * mu2
    sigma12 = _box_mean(first * second, window) - mu1 * mu2
    score = ((2 * mu1 * mu2 + c1) * (2 * sigma12 + c2)) / (
        (mu1 * mu1 + mu2 * mu2 + c1) * (sigma1 + sigma2 + c2)
    )
    return float(np.mean(score))


def psnr(reference: np.ndarray, candidate: np.ndarray) -> float:
    if reference.shape != candidate.shape:
        return 0.0
    error = float(np.mean((reference - candidate) ** 2))
    if error <= 1e-9:
        return 99.0
    return float(10 * math.log10(255 * 255 / error))


def edge_error(reference: np.ndarray, candidate: np.ndarray) -> float:
    if reference.shape != candidate.shape:
        return 1.0

    def gradient(values: np.ndarray) -> np.ndarray:
        vertical = np.pad(np.diff(values, axis=0), ((0, 1), (0, 0)))
        horizontal = np.pad(np.diff(values, axis=1), ((0, 0), (0, 1)))
        return np.sqrt(horizontal * horizontal + vertical * vertical)

    first = gradient(reference)
    second = gradient(candidate)
    return float(np.mean(np.abs(first - second)) / (np.mean(first) + 1e-6))


def alpha_error(reference: Any, candidate: Any) -> float | None:
    if not ("A" in reference.getbands() or reference.mode in ("LA", "PA")):
        return None
    first = np.asarray(reference.convert("RGBA"), dtype=np.float32)[..., 3]
    second = np.asarray(candidate.convert("RGBA"), dtype=np.float32)[..., 3]
    if first.shape != second.shape:
        return 255.0
    return float(np.mean(np.abs(first - second)))


def compare(reference: Any, candidate: Any) -> ImageMetrics:
    """Measure a decoded candidate against the LANCZOS reference at the target width."""
    if reference.size != candidate.size:
        return ImageMetrics(
            ssim=0.0, psnr=0.0, edge=1.0, alpha_mae=alpha_error(reference, candidate)
        )
    first = _luma(reference)
    second = _luma(candidate)
    return ImageMetrics(
        ssim=ssim_luma(first, second),
        psnr=psnr(first, second),
        edge=edge_error(first, second),
        alpha_mae=alpha_error(reference, candidate),
    )


__all__ = ["ImageMetrics", "alpha_error", "compare", "edge_error", "psnr", "ssim_luma"]
