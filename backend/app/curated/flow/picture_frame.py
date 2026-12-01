"""The frame the paper gives a picture: its own shape, inside the crop budget.

One responsibility: turn a picture's shape fact into the box a plate may draw it in, and
state the reason. The plate owns the layout; this module owns the one rule every frame
obeys (DK0471):

- a **whole** picture — lettering, a chart, a screenshot, cover art — gets a frame of its
  own aspect and is never cropped; a picture with no measured numbers is framed the same
  way, because the engine must not crop what it cannot see;
- every other frame stays inside `CROP_BUDGET` of the picture's own aspect, which with the
  plate's constant widths means the picture's own aspect;
- the frame choice is a reason: `picture_whole` for the first, `picture_frame` for the
  second, `picture.unmeasured` for a picture whose numbers are absent.

Nothing here measures a pixel: the shape comes from `facts.pictures.shape`, stored once by
the facts builder.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import Picture, PictureBand
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style

from .picture_width import aspect_of

#: A photograph may lose at most this share of either axis (phase-1 measurement, DK0471).
CROP_BUDGET = 0.12

#: The slack a mat leaves around a whole picture, in px: the tint that takes the slack a
#: crop would have hidden.
MAT_PAD_PX = 18


def natural_height(style: Style, picture: Picture, width_px: int) -> int:
    """The height that draws a picture at its own aspect: the frame a whole picture takes."""
    across, down = (int(side) for side in aspect_of(style, picture).split(":"))
    return max(1, round(width_px * down / max(across, 1)))


def frame_height(style: Style, picture: Picture, width_px: int) -> int:
    """The frame's height at this width: the picture's own aspect, never a crop past budget.

    A whole or unmeasured picture keeps its exact aspect. A photograph is framed at its own
    aspect too; the only limit is the plate's room, which the plate spends by shrinking the
    frames (`plate(max_px=...)`), never by cropping deeper.
    """
    return natural_height(style, picture, width_px)


def matted(picture: Picture) -> bool:
    """Whether this picture stands on a mat: only art whose marks are its meaning."""
    shape = of(picture).capacity.shape
    return shape is not None and shape.whole


def box(style: Style, picture: Picture, width_px: int) -> tuple[int, int, int]:
    """A frame for this width: the picture's own box, and the mat's pad around it.

    Returns `(inner_w, inner_h, pad)`. A whole picture gets `MAT_PAD_PX` of tint on every
    side, and its picture box shrinks by that pad so the art keeps its exact aspect: the mat
    takes the slack, the crop takes nothing. Every other picture has `pad` 0.
    """
    pad = MAT_PAD_PX if matted(picture) else 0
    inner_w = max(1, width_px - 2 * pad)
    return inner_w, natural_height(style, picture, inner_w), pad


def aspect_and_source(style: Style | None, picture: Picture) -> tuple[float | None, str]:
    """The aspect the composer sees, and where it came from: shape, pixels, style or none.

    A picture that states no size still gets the Look's row for its kind
    (`picture_width.aspect_of`), because that is the shape the page actually draws. Naming the
    source keeps a probe from calling a style guess a measurement.
    """
    shape = of(picture).capacity.shape
    if shape is not None and shape.aspect:
        return shape.aspect, "shape"
    capacity = of(picture).capacity
    if capacity.px_w and capacity.px_h:
        return capacity.px_w / capacity.px_h, "pixels"
    if style is not None:
        across, down = (int(side) for side in aspect_of(style, picture).split(":"))
        if across > 0 and down > 0:
            return across / down, "style"
    return None, "unknown"


def crop_spent(
    picture: Picture, frame_width: int, frame_height_px: int, style: Style | None = None
) -> float:
    """The largest share of either axis the frame's cover crop spends, from 0 to 1.

    Fraction of the source hidden: a frame wider than the picture crops its height, a frame
    taller crops its width. With a `style`, even an unsized picture gets the aspect the page
    drew, so a probe can state a crop for every primitive. Without one, a picture whose shape
    is unknown spends nothing it cannot prove.
    """
    aspect, _source = aspect_and_source(style, picture)
    if not aspect or frame_width <= 0 or frame_height_px <= 0:
        return 0.0
    frame = frame_width / frame_height_px
    if frame > aspect:
        return max(0.0, 1.0 - aspect / frame)
    return max(0.0, 1.0 - frame / aspect)


def reason(picture: Picture, frame_width: int, frame_height_px: int) -> Reason:
    """Why this frame: the shape it read and the crop it spent, as one structured reason."""
    shape = of(picture).capacity.shape
    band = shape.band if shape is not None else None
    if band is None:
        return Reason(kind="signal", code="picture.unmeasured", params={"band": "none"})
    params: dict[str, str | float | int | bool] = {"band": band.value}
    if shape is not None and shape.aspect is not None:
        params["aspect"] = round(shape.aspect, 3)
    if frame_height_px:
        params["frame_aspect"] = round(frame_width / frame_height_px, 3)
    params["crop"] = round(crop_spent(picture, frame_width, frame_height_px), 3)
    if shape is not None and shape.unmeasured:
        return Reason(kind="signal", code="picture.unmeasured", params=params)
    code = "picture_whole" if shape is not None and shape.whole else "picture_frame"
    return Reason(kind="layout", code=code, params=params)


def band_of_picture(picture: Picture) -> PictureBand | None:
    """The shape's band, or `None`: a reader's convenience, never a second classifier."""
    shape = of(picture).capacity.shape
    return shape.band if shape is not None else None
