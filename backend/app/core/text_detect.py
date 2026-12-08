"""Where the type is drawn in a picture, found by a local text-detection model.

Why a measured fact and not a guess: the poster and the still crops must keep clear of lettering
that is burned into the pixels — a drawn title, a logo, a caption strip
(`docs/picture-facts.md` §7). A crop that cuts "DARK MACHINE" in half prints a title it did not
write, and a name set over a face is the same error from the other side. Both need to know where the
lettering is before they draw.

The model is PP-OCR's DB detector (the mobile `ch_PP-OCRv4` det weights, 4.7 MB, Apache-2.0) run
through onnxruntime on the CPU: one forward pass at `READ_PX` long side, measured at ~15 ms a
picture on this machine against a 1 ms hand measure that found less than half the lettering.
Detection only:
nothing here reads the letters, and a box is never a claim about the words. It ships in the tree
(`core/models/ppocr-v4-det.onnx`) so a decode is offline and an image is self-contained; the licence
note is beside it.

Two numpy-only post-processes replace PaddleOCR's OpenCV ones, because this tree holds no cv2, no
scipy and no pyclipper:

- **components** — a run-based union-find over the probability map's rows, which costs milliseconds
  where a per-pixel flood fill costs a second.
- **unclip** — DB shrinks each text region while training, so a box is grown back by
  `area * UNCLIP / perimeter`, the offset its own paper states, computed from the rectangle.

The measure's precision and recall on a 28-picture labelled set are in `docs/picture-facts.md` §7:
every box that matters found on every picture but one, no false box among them, and a small in-scene
mark may still be stated — the fact says where a crop should look, never that no lettering exists.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

MODEL = Path(__file__).resolve().parent / "models" / "ppocr-v4-det.onnx"

#: The long side the detector reads. PaddleOCR's det default is 960; measured here, 736 found the
#: same mattering boxes on the labelled set for a fifth less time, and a caption at 480 px is small
#: enough to keep the detail. The model rounds the short side to a multiple of 32.
READ_PX = 736

#: The probability a pixel is lettering, and the mean score a component must keep: PaddleOCR's det
#: defaults, the numbers its training stated.
THRESH = 0.3
BOX_THRESH = 0.6

#: DB's shrink/unclip ratio: a box grown by `area * UNCLIP / perimeter` puts the rectangle back
#: around the glyphs' outer stroke instead of their middle.
UNCLIP = 1.6

#: The shortest side of a stated box, in model pixels, and its own share of the frame. A speck is
#: not a title: 0.2 % of a 2400 px photograph is a 50 px mark, which prints at no rung.
MIN_SIDE = 3
MIN_SHARE = 0.002

#: How many boxes one picture may state: the fact contract's own cap
#: (`contracts/picture_facts.py`, `baked_text`). The largest boxes are kept, because a title is big
#: and a texture of signs is not, then they are stated top to bottom the way the page reads.
MAX_BOXES = 8

#: The model's normalisation, as PaddleOCR's detection training stated it.
_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


@lru_cache(maxsize=1)
def _session() -> object:
    """The model, loaded once per process: a load is 40 ms and a pass is 15."""
    import onnxruntime

    return onnxruntime.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])


def available() -> bool:
    """Whether the model and its runtime are both here; a deployment may carry neither."""
    try:
        import onnxruntime  # noqa: F401
    except ImportError:
        return False
    return MODEL.is_file()


def _components(mask: np.ndarray) -> list[tuple[int, int, int, int, int]]:
    """4-connected components of a boolean mask, as `(y0, y1, x0, x1, area)`.

    Runs of a row are labelled, and each run unions with the runs it overlaps in the row above, so
    the whole map is labelled in one pass over the rows.
    """
    parent: list[int] = []

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(one: int, other: int) -> None:
        one, other = find(one), find(other)
        if one != other:
            parent[other] = one

    spans: list[list[tuple[int, int, int]]] = []
    for y in range(mask.shape[0]):
        row = mask[y]
        if not row.any():
            spans.append([])
            continue
        change = np.diff(np.concatenate(([False], row, [False])).astype(np.int8))
        starts = np.flatnonzero(change == 1)
        ends = np.flatnonzero(change == -1)
        here: list[tuple[int, int, int]] = []
        for x0, x1 in zip(starts, ends, strict=True):
            label = len(parent)
            parent.append(label)
            here.append((int(x0), int(x1), label))
            for previous_x0, previous_x1, previous_label in spans[-1] if spans else ():
                if previous_x0 < x1 and x0 < previous_x1:
                    union(label, previous_label)
        spans.append(here)

    boxes: dict[int, list[int]] = {}
    for y, here in enumerate(spans):
        for x0, x1, label in here:
            root = find(label)
            current = boxes.get(root)
            if current is None:
                boxes[root] = [x0, y, x1, y + 1, x1 - x0]
            else:
                current[0] = min(current[0], x0)
                current[1] = min(current[1], y)
                current[2] = max(current[2], x1)
                current[3] = max(current[3], y + 1)
                current[4] += x1 - x0
    return [(box[1], box[3], box[0], box[2], box[4]) for box in boxes.values()]


def boxes_of(image: object) -> tuple[tuple[float, float, float, float], ...]:
    """The boxes that carry burned-in lettering, `(x0, y0, x1, y1)` shares, top to bottom.

    `image` is the decode's own RGB copy. Nothing is guessed: a frame whose lettering the model does
    not see states no box, and an empty tuple means "no lettering measured", never "none exists".
    """
    from PIL import Image

    if not available():
        return ()
    rgb = image.convert("RGB")  # type: ignore[attr-defined]
    width, height = rgb.size
    if width <= 0 or height <= 0:
        return ()
    scale = min(1.0, READ_PX / max(width, height))
    read_w = min(READ_PX, max(32, round(width * scale / 32) * 32))
    read_h = min(READ_PX, max(32, round(height * scale / 32) * 32))
    small = rgb.resize((read_w, read_h), Image.Resampling.BILINEAR)
    array = np.asarray(small, dtype=np.float32) / 255.0
    tensor = np.ascontiguousarray(((array - _MEAN) / _STD).transpose(2, 0, 1)[None])
    session = _session()
    probability = session.run(  # type: ignore[attr-defined]
        None,
        {session.get_inputs()[0].name: tensor},  # type: ignore[attr-defined]
    )[0][0, 0]
    mask = probability > THRESH
    found: list[tuple[float, float, float, float, float]] = []
    for y0, y1, x0, x1, area in _components(mask):
        if area < 16:
            continue
        score = float(probability[y0:y1, x0:x1][mask[y0:y1, x0:x1]].mean())
        if score < BOX_THRESH:
            continue
        box_w, box_h = x1 - x0, y1 - y0
        if min(box_w, box_h) < MIN_SIDE:
            continue
        offset = area * UNCLIP / max(1.0, 2.0 * (box_w + box_h))
        left = max(0.0, x0 - offset)
        top = max(0.0, y0 - offset)
        right = min(float(read_w), x1 + offset)
        bottom = min(float(read_h), y1 + offset)
        share = (right - left) * (bottom - top) / (read_w * read_h)
        if share < MIN_SHARE:
            continue
        found.append(
            (
                round(left / read_w, 3),
                round(top / read_h, 3),
                round(right / read_w, 3),
                round(bottom / read_h, 3),
                share,
            )
        )
    if not found:
        return ()
    kept = sorted(found, key=lambda box: box[4], reverse=True)[:MAX_BOXES]
    kept.sort(key=lambda box: (box[1], box[0]))
    return tuple(box[:4] for box in kept)
