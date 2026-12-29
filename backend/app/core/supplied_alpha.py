"""The supplied alpha measured by the matte's own arithmetic: same frame, same plate, same hold.

A pack supplies an authorised same-frame alpha (RGBA with an alpha channel, or a grayscale mask)
beside its source picture. This module reads that asset deterministically, checks that the alpha
and the source share the source frame, and builds the canonical lossless WebP plate from the
source's own pixels and the supplied alpha, measuring `ramp_px` and `holds_px` exactly as the
matting path does. Corrupt or unusable inputs refuse; no model runs here.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image

from app.core.image_decode import ImageDecodeError, decode_image
from app.core.matte_image import Matte, holds_px, plate_bytes, ramp_px
from app.core.subject_mask import boxed, compact


class AlphaUnreadable(ValueError):
    """Supplied alpha bytes that are not a readable RGBA-alpha image or grayscale mask."""


CRISP_EDGE_MIN_PX = 1.0


@dataclass(frozen=True)
class SuppliedAlpha:
    """One decoded supplied alpha at its own frame, as values from 0 to 1."""

    px_w: int
    px_h: int
    alpha: np.ndarray


def _grayscale_palette(image: Image.Image) -> bool:
    palette = image.getpalette() or []
    entries = [palette[index : index + 3] for index in range(0, len(palette), 3)]
    return bool(entries) and all(len(rgb) == 3 and rgb[0] == rgb[1] == rgb[2] for rgb in entries)


def read_alpha(body: bytes) -> SuppliedAlpha:
    """Read one supplied alpha asset, or raise `AlphaUnreadable` without guessing."""
    try:
        with decode_image(body) as image:
            width, height = image.size
            if width <= 0 or height <= 0:
                raise AlphaUnreadable("supplied alpha has no pixels")
            if image.mode == "P":
                if "transparency" in image.info:
                    channel = image.convert("RGBA").getchannel("A")
                elif _grayscale_palette(image):
                    channel = image.convert("L")
                else:
                    raise AlphaUnreadable(
                        "indexed supplied alpha needs a grayscale palette or transparency"
                    )
            elif image.mode in ("L", "1"):
                channel = image.convert("L")
            elif "A" in image.getbands():
                channel = image.convert("RGBA").getchannel("A")
            else:
                raise AlphaUnreadable(
                    "supplied alpha must be an RGBA PNG/WebP with alpha or a grayscale mask"
                )
            alpha = np.asarray(channel, dtype=np.float32) / 255.0
    except ImageDecodeError as error:
        raise AlphaUnreadable(str(error)) from error
    return SuppliedAlpha(px_w=width, px_h=height, alpha=alpha)


def measure_supplied(
    source_body: bytes,
    alpha_body: bytes,
    *,
    model: str,
    kind: str,
    cut: str,
    frame_px: tuple[int, int] | None = None,
) -> tuple[Matte | None, str | None]:
    """One supplied alpha as a measured plate, or the closed reason it cannot be one."""
    from app.core.matte import tools

    try:
        with decode_image(source_body) as source:
            picture = source.convert("RGB")
    except ImageDecodeError:
        return None, "provenance_inconsistent"
    try:
        supplied = read_alpha(alpha_body)
    except AlphaUnreadable:
        return None, "provenance_inconsistent"
    if (picture.width, picture.height) != (supplied.px_w, supplied.px_h):
        return None, "alignment_mismatch"
    if frame_px is not None and (supplied.px_w, supplied.px_h) != frame_px:
        return None, "alignment_mismatch"
    if float(supplied.alpha.min()) >= 1.0 or float(supplied.alpha.max()) <= 0.0:
        return None, "no_subject"
    chosen = tools()
    alpha = supplied.alpha
    plate_w = min(picture.width, chosen.plate_max_px)
    plate_h = max(1, round(picture.height * plate_w / picture.width))
    if (plate_w, plate_h) != (picture.width, picture.height):
        picture = picture.resize((plate_w, plate_h), Image.Resampling.LANCZOS)
        channel = Image.fromarray((alpha * 255.0).astype("uint8"), mode="L")
        resized = channel.resize((plate_w, plate_h), Image.Resampling.LANCZOS)
        alpha = np.asarray(resized, dtype=np.float32) / 255.0
    coverage = float((alpha >= 0.5).mean())
    if coverage < chosen.min_coverage:
        return None, "no_subject"
    region = boxed(alpha >= 0.5)
    if region is None:
        return None, "no_subject"
    box, figures = region
    ramp = ramp_px(alpha)
    hold = holds_px(plate_w, max(ramp, CRISP_EDGE_MIN_PX), chosen.hold_tolerance_px)
    if hold <= 0:
        return None, "no_subject"
    rgb = np.asarray(picture, dtype=np.float32) / 255.0
    plate = plate_bytes(rgb, alpha)
    return (
        Matte(
            plate=plate,
            model=model,
            kind=kind,
            cut=cut,
            px_w=plate_w,
            px_h=plate_h,
            holds_px=hold,
            ramp_px=round(ramp, 2),
            coverage=round(coverage, 3),
            box=box,
            figures=figures,
            mask=compact(alpha >= 0.5, (plate_w, plate_h)),
            seconds=0.0,
        ),
        None,
    )


__all__ = [
    "CRISP_EDGE_MIN_PX",
    "AlphaUnreadable",
    "SuppliedAlpha",
    "measure_supplied",
    "read_alpha",
]
