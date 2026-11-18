"""What a picture is, measured from its pixels: size, sharpness, contrast, colour, subject.

A newspaper picture desk does not ask a photograph for its dimensions and stop. It asks
whether the negative is sharp, whether it has range, what colour it will put on the page,
and **where the subject is**, so that a crop keeps the face and never cuts it. This module
is that desk: one decode of the file, five measurements, no network, standard Pillow only
(a declared dependency, `pyproject.toml`), and no site's name anywhere.

Every number is a stated fact, never a guess:

- **size** — the file's own `(width, height)`, which closes the gap a header read cannot
  (a JPEG states its size in a header, but a picture the ingest only ever saw 64 kB of was
  never decoded, so a page could be asked for a 300 px file it did not have);
- **sharpness** — the variance of the Laplacian of a grey copy, downscaled to
  `ANALYSIS_PX` on the long side so the number does not depend on the file's size. `1.0`
  is a crisp photograph, `0.0` a blur; `reference_sharpness` states the calibration;
- **contrast** — the grey copy's standard deviation over `CONTRAST_FULL_AT`, so a flat
  file is near `0.0` and a full-range one near `1.0`;
- **colour** — the dominant colour of a small copy, as a hex string, which is the edition
  colour a lead can draw;
- **focus** — the centroid of edge energy, `(x, y)` in `0..1` of the frame. A photograph's
  subject is where the detail is (that is what a crop tool like smartcrop measures), and a
  crop that keeps that point keeps the subject.

Nothing here raises for bytes it cannot read: `measure` answers `None`, the way
`core.image_size.size_of` does, because one broken picture must not fail a source.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from io import BytesIO

#: The long side a picture is analysed at: smaller is faster and coarser, larger is noise.
ANALYSIS_PX = 256

#: The Laplacian variance that puts a picture at 0.63 of the scale. Calibrated on five real
#: corpus photographs (DK0402, `crops/` and `judge.txt`): a sharp file measures a variance
#: near 1000 (0.81), a Gaussian blur of 4 drops it to about 550 (0.60) and a soft frame with
#: a flat sky to 300 (0.39). The first calibration, 220, saturated every real photograph at
#: 0.9 and could not tell a blur from a sharp file at all.
SHARPNESS_REF = 600.0

#: The grey standard deviation that counts as full contrast.
CONTRAST_FULL_AT = 64.0

#: The grey spread below which a frame reads as a void: one tone, no range, nothing to see.
#: Calibrated on the private corpus (live and fullstory 2026-11-16, plain and `-refetched`,
#: 256 unique pictures measured with this desk): three read below the floor — a pale terminal
#: screenshot at 0.120, a flat map capture at 0.217 and a dark rocket still at 0.240 — and
#: every one of the other 253 reads 0.304 or more. The floor sits in that gap. A void is not
#: a missing picture: the file is there and decodes, so the fact is its contrast, and the
#: consumer decides whether it may lead. (The owner's rule, 17 November: a box drawn empty is
#: a defect; the survey is `harness-local/agent-workflow/evidence/dk0402/void-survey.txt`.)
VOID_CONTRAST_AT = 0.28

#: The side of the colour thumbnail; the dominant colour is a fact about the whole frame.
COLOUR_PX = 32

#: How many quantised colours the dominant-colour search considers.
COLOUR_LEVELS = 16

#: A colour this close to white or black is paper or shadow, not the picture's colour.
COLOUR_FLOOR = 24
COLOUR_CEILING = 231

#: The Laplacian kernel, as Pillow's 3x3 convolution wants it. The offset of 128 keeps the
#: sign: a negative response would otherwise be clipped to zero, and a bright edge would read
#: as detail while a dark one disappeared — which moves the centroid off the subject.
_LAPLACIAN = (0, 1, 0, 1, -4, 1, 0, 1, 0)
_LAPLACIAN_OFFSET = 128

#: The rim the subject search skips: the kernel's own edge response, not the photograph.
_RIM = 2


@dataclass(frozen=True)
class Quality:
    """What one picture states about itself, all measured from its own pixels."""

    px_w: int
    px_h: int
    sharpness: float
    contrast: float
    colour: str | None
    focus_x: float
    focus_y: float


def measure(body: bytes) -> Quality | None:
    """The picture's measurements, or `None` for bytes that are not a picture Pillow reads."""
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(BytesIO(body)) as opened:
            opened.load()
            image = opened.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None
    width, height = image.size
    if width <= 0 or height <= 0:
        return None
    grey = _grey(image)
    sharpness, focus = _sharpness_and_focus(grey)
    return Quality(
        px_w=width,
        px_h=height,
        sharpness=sharpness,
        contrast=_contrast(grey),
        colour=_dominant_colour(image),
        focus_x=focus[0],
        focus_y=focus[1],
    )


def is_void(quality: Quality) -> bool:
    """Whether a measured frame is a void: a plate that reads as paper or as shadow.

    One fact, and a calibrated one: a frame with no range carries no photograph, so it cannot
    hold a page. It is not `missing` — the bytes are there and decode — so the picture keeps
    its place in the facts and the page decides whether it may lead.
    """
    return too_flat(quality.contrast)


def too_flat(contrast: float | None) -> bool:
    """`is_void` for a fact that carries the number alone, which is what the page has.

    A consumer reads `Picture.contrast` from the facts, not a `Quality`: the same rule, so
    the desk's verdict and the page's refusal cannot drift apart.
    """
    return contrast is not None and contrast < VOID_CONTRAST_AT


def _grey(image: object) -> object:
    """A grey copy at `ANALYSIS_PX` on its long side: the measure is scale-free."""
    from PIL import Image

    grey = image.convert("L")  # type: ignore[attr-defined]
    long_side = max(grey.size)
    if long_side <= ANALYSIS_PX:
        return grey
    ratio = ANALYSIS_PX / long_side
    size = (max(1, round(grey.width * ratio)), max(1, round(grey.height * ratio)))
    return grey.resize(size, Image.Resampling.BILINEAR)


def _sharpness_and_focus(grey: object) -> tuple[float, tuple[float, float]]:
    """(sharpness 0..1, edge-energy centroid 0..1). One convolution, two facts."""
    from PIL import ImageFilter

    edges = grey.filter(  # type: ignore[attr-defined]
        ImageFilter.Kernel((3, 3), _LAPLACIAN, scale=1, offset=_LAPLACIAN_OFFSET)
    )
    # "L" mode: one byte a pixel, and the offset puts zero at 128, so the sign survives.
    values = [abs(value - _LAPLACIAN_OFFSET) for value in edges.tobytes()]
    if not values:
        return 0.0, (0.5, 0.5)
    width, height = edges.size  # type: ignore[attr-defined]
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    sharpness = 1.0 - math.exp(-variance / SHARPNESS_REF)
    # The frame's own rim answers a convolution too, and a bright ring round the picture pulls
    # the centroid to the middle whatever the photograph is of: the subject is searched for
    # inside a rim the kernel cannot reach.
    total = x = y = 0.0
    for row in range(_RIM, height - _RIM):
        base = row * width
        for column in range(_RIM, width - _RIM):
            value = values[base + column]
            if value == 0:
                continue
            total += value
            x += value * (column + 0.5)
            y += value * (row + 0.5)
    if total <= 0:
        return sharpness, (0.5, 0.5)
    centre = (min(1.0, max(0.0, x / total / width)), min(1.0, max(0.0, y / total / height)))
    return sharpness, centre


def _contrast(grey: object) -> float:
    """The grey copy's spread, scaled so an ordinary photograph fills most of the range."""
    values = list(grey.tobytes())  # type: ignore[attr-defined]
    if not values:
        return 0.0
    mean = sum(values) / len(values)
    spread = math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))
    return min(1.0, spread / CONTRAST_FULL_AT)


def _dominant_colour(image: object) -> str | None:
    """The most common colour that is neither paper nor shadow, as `#rrggbb`."""
    from PIL import Image

    small = image.resize((COLOUR_PX, COLOUR_PX), Image.Resampling.BILINEAR)  # type: ignore[attr-defined]
    counted: dict[tuple[int, int, int], int] = {}
    pixels = small.tobytes()  # type: ignore[attr-defined]  # three bytes per pixel, mode "RGB"
    for index in range(0, len(pixels), 3):
        red, green, blue = pixels[index], pixels[index + 1], pixels[index + 2]
        if min(red, green, blue) >= COLOUR_CEILING or max(red, green, blue) <= COLOUR_FLOOR:
            continue
        key = (red // 16 * 16, green // 16 * 16, blue // 16 * 16)
        counted[key] = counted.get(key, 0) + 1
    if not counted:
        return None
    red, green, blue = max(counted.items(), key=lambda item: item[1])[0]
    return f"#{red:02x}{green:02x}{blue:02x}"
