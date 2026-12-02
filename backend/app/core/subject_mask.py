"""Where the subject is in a picture, measured once at ingest by a local saliency model.

Why a fact and not a layout decision: the poster puts the numeral and the title *behind* the figure
and a scrim *around* it (`docs/art-direction.md` §5, "Nothing hides the subject"), and the opener
keeps its lead whole. Both need to know where the fig-ure is before they draw anything.

The model is U-2-Net's small variant (`u2netp`, 4.6 MB, Apache-2.0) run through onnxruntime on the
CPU: one 320x320 forward pass per picture, ~100 ms measured on this machine. It ships in the tree
(`core/models/u2netp.onnx`) so a decode is offline and the image is self-contained; the licence note
is beside it.

Three facts come out of one pass, and the mask itself is kept small enough to store:

- **`box`** — the subject's rectangle, normalised. A crop keeps it whole; a scrim avoids it.
- **`coverage`** — the share of the frame the subject covers. A wide, empty frame has a small one.
- **`mask`** — the mask itself at a stated small size (`MASK_COLUMNS` wide), PNG, base64. Not a
  full-resolution alpha: the page needs a shape to draw behind, not a cut-out.

Nothing here guesses: a picture the model cannot read states no subject, and a subject below
`MIN_COVERAGE` is not stated at all (a speck is not a figure).
"""

from __future__ import annotations

import base64
import io
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

MODEL = Path(__file__).resolve().parent / "models" / "u2netp.onnx"

#: The size the model reads. U-2-Net states 320x320, and the mask is resized back to the file.
MODEL_PX = 320

#: The mask a picture stores: this many columns, the rows its own shape asks for.
MASK_COLUMNS = 32

#: How many figures one picture may state. A poster layers type behind *the* figure; more than four
#: is a crowd, and a crowd is a ground, not a subject.
MAX_FIGURES = 4

#: A figure's own share of the frame. A component under this is a speck (a button, a logo, a bird),
#: not a figure the crop must keep whole.
MIN_FIGURE_SHARE = 0.002

#: The width the components are labelled at. The model answers at 320; labelling at 160 is four
#: times fewer cells for boxes accurate to a third of a percent, and a pass is a few milliseconds.
LABEL_PX = 160

#: A subject under this share of the frame is not stated: a speck is not a figure. 0.003, not 1%:
#: measured on Kusuriya's banner, a 1900x400 landscape whose figure is a real 0.4% of the frame. The
#: box is right, and a poster must be able to read it to choose the cover for its hero instead.
MIN_COVERAGE = 0.003

#: The model's normalisation, as U-2-Net's training stated it.
_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


@dataclass(frozen=True)
class Figure:
    """One figure in the picture: its own box and its share of the frame."""

    box: tuple[float, float, float, float]
    coverage: float


#: A subject's rectangle in the frame, normalised `(x0, y0, x1, y1)`.
Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class Subject:
    """One picture's subjects: the union box, the figures, the share, and the mask.

    `box` is the union of every figure, so a crop that keeps it whole cuts no figure; `figures` are
    the separate components, largest first, so a poster can layer behind the dominant one and a crop
    that cannot hold the union can at least keep the dominant whole and not cut a second mid-body.
    A matting model's alpha states the same record (`core/matte`), through `boxed` and `compact`.
    """

    box: tuple[float, float, float, float]
    coverage: float
    mask: str
    figures: tuple[Figure, ...] = ()


@lru_cache(maxsize=1)
def _session() -> object:
    """The model, loaded once per process. A load is 20 ms and an inference is 100."""
    import onnxruntime

    return onnxruntime.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])


def available() -> bool:
    """Whether the model and its runtime are both here; a deployment may carry neither."""
    try:
        import onnxruntime  # noqa: F401
    except ImportError:
        return False
    return MODEL.is_file()


def subject_of(body: bytes) -> Subject | None:
    """The subject of one picture, or `None` when the model cannot read it.

    `body` is the whole file, as the decode already holds it. The mask is measured on the
    model's own 320 px copy and the box is stated as a share, so the facts do not move with the
    file's resolution.
    """
    from PIL import Image

    try:
        with Image.open(io.BytesIO(body)) as opened:
            rgb = opened.convert("RGB")
    except (OSError, ValueError):
        return None
    width, height = rgb.size
    if width <= 0 or height <= 0:
        return None
    small = rgb.resize((MODEL_PX, MODEL_PX), Image.Resampling.BILINEAR)
    array = np.asarray(small, dtype=np.float32) / 255.0
    array = (array - _MEAN) / _STD
    tensor = array.transpose(2, 0, 1)[None]
    session = _session()
    try:
        output = session.run(  # type: ignore[attr-defined]
            None,
            {session.get_inputs()[0].name: tensor},  # type: ignore[attr-defined]
        )[0]
    except (ValueError, RuntimeError):  # pragma: no cover - a broken model file, not a picture
        return None
    prediction = np.asarray(output[0, 0], dtype=np.float32)
    low, high = float(prediction.min()), float(prediction.max())
    if high - low < 1e-6:
        return None
    prediction = (prediction - low) / (high - low)
    covered = prediction >= 0.5
    coverage = float(covered.mean())
    if coverage < MIN_COVERAGE:
        return None
    region = boxed(covered)
    if region is None:
        return None
    box, figures = region
    return Subject(
        box=box,
        coverage=round(coverage, 3),
        mask=compact(covered, (width, height)),
        figures=figures,
    )


def boxed(covered: object) -> tuple[Box, tuple[Figure, ...]] | None:
    """One binary mask's union box and its separate figures, in shares of its own shape.

    The one rule both passes state a subject by (`core/matte` measures the same question from a
    matting model's alpha): the box is the envelope of the figures a page can also read, so a
    crop can never disagree with the fact beside it. `None` is a mask that holds no cell.
    """
    grid = np.asarray(covered, dtype=bool)
    rows = np.where(grid.any(axis=1))[0]
    columns = np.where(grid.any(axis=0))[0]
    if rows.size == 0 or columns.size == 0:
        return None
    height, width = grid.shape
    box: Box = (
        round(float(columns[0]) / width, 3),
        round(float(rows[0]) / height, 3),
        round(float(columns[-1] + 1) / width, 3),
        round(float(rows[-1] + 1) / height, 3),
    )
    found = figures(grid)
    # The union is the figures' union, not the pixels': a page reads one box that is exactly the
    # envelope of the boxes it can also read, so a crop can never disagree with the fact beside it.
    if found:
        box = (
            min(figure.box[0] for figure in found),
            min(figure.box[1] for figure in found),
            max(figure.box[2] for figure in found),
            max(figure.box[3] for figure in found),
        )
    return box, found


def figures(covered: object) -> tuple[Figure, ...]:
    """The mask's connected components, largest first, each boxed and above `MIN_FIGURE_SHARE`.

    The salient-object model answers one dominant subject, so a cover with two characters loses the
    second (Kusuriya: Jinshi, right, missed). The mask itself carries both, so the components are
    what the fact states: a crop keeps the union when it fits, else the dominant whole and the
    second uncut. Labelled at `LABEL_PX`; a component under the floor is a speck, not a figure.
    """
    from PIL import Image

    grid = np.asarray(covered, dtype=np.uint8)
    side = max(1, min(grid.shape))
    height, width = grid.shape
    scale = LABEL_PX / max(1, side)
    grid = np.asarray(
        Image.fromarray(grid * 255, mode="L").resize(
            (max(1, round(width * scale)), max(1, round(height * scale))),
            Image.Resampling.NEAREST,
        )
    )
    hot = grid > 127
    rows, columns = hot.shape
    seen = np.zeros_like(hot, dtype=bool)
    found: list[Figure] = []
    for y in range(rows):
        for x in range(columns):
            if not hot[y, x] or seen[y, x]:
                continue
            stack = [(y, x)]
            seen[y, x] = True
            cells = 0
            y0 = y1 = y
            x0 = x1 = x
            while stack:
                cy, cx = stack.pop()
                cells += 1
                y0, y1 = min(y0, cy), max(y1, cy)
                x0, x1 = min(x0, cx), max(x1, cx)
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < rows and 0 <= nx < columns and hot[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
            share = cells / (rows * columns)
            if share < MIN_FIGURE_SHARE:
                continue
            found.append(
                Figure(
                    box=(
                        round(x0 / columns, 3),
                        round(y0 / rows, 3),
                        round((x1 + 1) / columns, 3),
                        round((y1 + 1) / rows, 3),
                    ),
                    coverage=round(share, 3),
                )
            )
    found.sort(key=lambda figure: figure.coverage, reverse=True)
    return tuple(found[:MAX_FIGURES])


def compact(mask: object, frame: tuple[int, int], long_side: int = MASK_COLUMNS) -> str:
    """The mask as a small PNG, base64: a shape to draw behind, not a cut-out.

    The stored copy carries the FILE's shape, and `long_side` is its SHORTER edge: a 460x652 cover
    states 32x45 and a 1900x400 banner 152x32. The shorter edge is the one that carries vertical
    detail, and the model answers on a square, so both the aspect resize and this choice were found
    by looking at the build-5 plate (a 32x32 square first, then a 32x7 dash).
    """
    from PIL import Image

    covered = np.asarray(mask, dtype=np.uint8) * 255
    file_width, file_height = frame
    scale = long_side / max(1, min(file_width, file_height))
    size = (max(1, round(file_width * scale)), max(1, round(file_height * scale)))
    image = Image.fromarray(covered, mode="L").resize(size, Image.Resampling.BILINEAR)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return base64.b64encode(buffer.getvalue()).decode("ascii")
