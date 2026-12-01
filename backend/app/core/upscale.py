"""Enlarging a picture for print, bounded: a poster's art is often smaller than the page.

Measured tonight: every AniList cover tops out at 460x652 (`cover/extraLarge` is 404 on four URL
forms), and a full-bleed A4 plate needs about 1600 px on its long edge. The owner chose a local
upscaler over a new picture source, so this is the fact a poster rung reads: a picture states that
it was enlarged, from what size, by which model, and **its sharpness is measured after the
enlargement, on the crop the poster prints** — an enlarged picture still has to earn its size, and
enlarging never turns a soft frame into a sharp one.

The model is Real-ESRGAN's `realesr-general-x4v3` through onnxruntime on the CPU: 4.9 MB, 0.63 s
for a 460x652 cover to 1840x2608, measured here (the anime_6B variant is 18.4 MB and 4.56 s for a
softer result on this art; the comparison is in ADR-0094 amendment 04). Tiles are 256 px with a
16 px overlap so a big cover never needs the whole tensor in memory at once.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

MODEL = Path(__file__).resolve().parent / "models" / "realesr-general-x4v3.onnx"

#: What the model states: a 4x scale on each axis.
SCALE = 4

#: The tile an inference runs on, and the overlap that hides the seam between two tiles.
TILE = 256
OVERLAP = 16

#: The long edge a full-bleed A4 plate needs (2x A4's 1123 px at 96 dpi). A picture below it is a
#: poster candidate; the style's rungs decide what it earns afterwards.
FULL_BLEED_LONG_EDGE = 1600

#: How many pictures one run may enlarge. 0.63 s each, and a 460x652 cover's 4x result is a 14 MB
#: bitmap in memory: a whole-day run at four was killed at 1.5 GB under memguard (measured
#: 2026-12-01), so the product budget is two a run and a tool that measures a whole day passes
#: `--no-enlarge`.
MAX_ENLARGED_PER_RUN = 2


@dataclass(frozen=True)
class Enlarged:
    """One enlarged picture: its new size, the size it came from, and what it cost."""

    width: int
    height: int
    from_width: int
    from_height: int


@lru_cache(maxsize=1)
def _session() -> object:
    """The model, loaded once per process (2 ms of the 632)."""
    import onnxruntime

    return onnxruntime.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])


def available() -> bool:
    """Whether the model and its runtime are here; a deployment may carry neither."""
    try:
        import onnxruntime  # noqa: F401
    except ImportError:
        return False
    return MODEL.is_file()


#: The long edge a picture MUST be under to be a poster candidate. A 1280 px plate already fills a
#: half page, so enlarging it wastes a second and returns a softer plate (measured: a 1280x720 still
#: enlarged to 5120x2880 scored 0.455 on its print crop, below the key-art floor of 0.45).
CANDIDATE_LONG_EDGE = 1000


def should_enlarge(
    width: int | None, height: int | None, *, long_edge: int = CANDIDATE_LONG_EDGE
) -> bool:
    """Whether a picture is a poster candidate: smaller than half a page, and not tiny.

    A picture that already fills a half page is not enlarged (an upscaled plate is a worse plate); a
    picture under the smallest rung is not either (a 60 px avatar four times up is still an avatar,
    and the fact would then claim a size the material cannot carry).
    """
    if not width or not height:
        return False
    longest = max(width, height)
    return 300 <= longest < long_edge


class EnlargeBudget:
    """One run's allowance of enlargements, counted like the other picture budgets."""

    def __init__(self, max_reads: int = MAX_ENLARGED_PER_RUN) -> None:
        self._max = max(0, max_reads)
        self.reads = 0

    def admit(self) -> bool:
        """Whether this run may spend one enlargement."""
        if self.reads >= self._max:
            return False
        self.reads += 1
        return True

    def stats(self) -> dict[str, int]:
        return {"enlarged": self.reads}


def enlarge(body: bytes) -> bytes | None:
    """The picture four times larger, or `None` when the bytes are not a picture we can read."""
    from PIL import Image

    try:
        with Image.open(io.BytesIO(body)) as opened:
            image = opened.convert("RGB")
    except (OSError, ValueError):
        return None
    width, height = image.size
    if width <= 0 or height <= 0:
        return None
    session = _session()
    name = session.get_inputs()[0].name  # type: ignore[attr-defined]
    out = Image.new("RGB", (width * SCALE, height * SCALE))
    step = TILE - OVERLAP
    for y in range(0, max(1, height - OVERLAP), step):
        for x in range(0, max(1, width - OVERLAP), step):
            tile = image.crop((x, y, min(x + TILE, width), min(y + TILE, height)))
            tile_width, tile_height = tile.size
            padded = Image.new("RGB", (max(tile_width, 8), max(tile_height, 8)), (0, 0, 0))
            padded.paste(tile, (0, 0))
            array = np.asarray(padded, dtype=np.float32) / 255.0
            tensor = array.transpose(2, 0, 1)[None]
            result = session.run(None, {name: tensor})[0][0]  # type: ignore[attr-defined]
            result = np.clip(result, 0.0, 1.0).transpose(1, 2, 0)
            scaled = Image.fromarray((result * 255).round().astype(np.uint8))
            scaled = scaled.crop((0, 0, tile_width * SCALE, tile_height * SCALE))
            out.paste(scaled, (x * SCALE, y * SCALE))
    buffer = io.BytesIO()
    out.save(buffer, format="PNG")
    return buffer.getvalue()


def crop_of(
    body: bytes, box: tuple[float, float, float, float] | None
) -> tuple[bytes, tuple[int, int, int, int]] | None:
    """The crop a poster prints, as bytes and as pixels: the subject's box, or the whole frame.

    Sharpness is measured on this crop, never on the whole file: a 4x upscale of a whole cover is
    sharp at its edges and soft where the figure is, and the figure is what prints large.
    """
    from PIL import Image

    try:
        with Image.open(io.BytesIO(body)) as opened:
            image = opened.convert("RGB")
    except (OSError, ValueError):
        return None
    width, height = image.size
    if box is None:
        box = (0.0, 0.0, 1.0, 1.0)
    x0, y0, x1, y1 = box
    pixels = (
        max(0, round(x0 * width)),
        max(0, round(y0 * height)),
        min(width, round(x1 * width)),
        min(height, round(y1 * height)),
    )
    if pixels[2] <= pixels[0] or pixels[3] <= pixels[1]:
        return None
    buffer = io.BytesIO()
    image.crop(pixels).save(buffer, format="PNG")
    return buffer.getvalue(), pixels
