"""The drawing rows a block states become measured plan geometry: shapes, clips, treatment.

One responsibility: turn the style's drawing rows (`shape`, `series`, `clip`, `filter`) into
the plan's resolved marks. The procedure is here, the choices are in the style (ADR-0122):
a shape's geometry is coordinates in its own box, a series' numbers are the item's own facts,
a mask clip's hold is the mask's own size, and a treatment's inks are the page's palette.

Two rules from the decision live here, not in a comment:

- **a mask holds print size.** A clip is emitted only when the printed width fits the hold the
  mask or the cut-out offer states; otherwise the clip is refused and the part carries the
  reason `clip.mask_too_small {holds_px, need_px}` (ADR-0122 item 9);
- **a series draws the item's numbers.** Its values come from `ItemFacts` (a row's `Measure` by
  code, or a stated `Metric` by name), never from a constant written for a page.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.core.subject_mask import MASK_COLUMNS

from ..contracts.common import Reason
from ..contracts.facts import ItemFacts, Picture
from ..contracts.page_draw import (
    Clip,
    ClipRow,
    ShapeGeometry,
    ShapeSeries,
    Transform,
    TransformRow,
)
from ..contracts.picture_facts import of
from ..contracts.style import Style
from .filter_offer import filter_of as filter_of

#: The tone a shape draws in when its row states none: the page's ink.
DEFAULT_TONE = "ink"

#: A ring series' smallest radius: a groove narrower than this is a smudge, not a line.
MIN_RING_PX = 2.0

#: A tick series' graduation: one hairline per value, from the rim inward.
TICK_PX = 1.0


@dataclass(frozen=True)
class Drawn:
    """What a block row's drawing rows resolved to, measured at its own box."""

    shape: tuple[ShapeGeometry, ...] = ()
    clip: Clip | None = None


def series_values(series: ShapeSeries, item: ItemFacts | None) -> list[float]:
    """The numbers a series draws, in the item's own order.

    `entries` reads each row's stated `Measure` with this `code` (the Listening durations);
    `metrics` reads the item's `Metric` with this name (a chart's desk counts). A row that
    states no such measure contributes nothing: a series never invents a value.
    """
    if item is None:
        return []
    if series.source == "entries":
        return [
            float(measure.value)
            for entry in item.entries
            for measure in entry.measures
            if measure.code == series.code
        ]
    return [
        float(metric.value)
        for metric in item.metrics
        if metric.metric == series.code and isinstance(metric.value, (int, float))
    ]


def expand_series(
    series: ShapeSeries, item: ItemFacts | None, w_px: int, h_px: int, tone: str
) -> tuple[ShapeGeometry, ...]:
    """One data list as marks in the part's own box: rings, bars or ticks.

    The geometry is the style's (`start_px`, `step_px`, `gap_px`); the values are the facts, so
    a second consumer states its own rows and this procedure is not written again.
    """
    values = series_values(series, item)
    if not values:
        return ()
    if series.reverse:
        values = list(reversed(values))
    cx, cy = w_px / 2.0, h_px / 2.0
    reach = max(MIN_RING_PX, min(cx, cy) - TICK_PX)
    marks: list[ShapeGeometry] = []
    if series.mark == "ring":
        for index, value in enumerate(values):
            radius = series.start_px + value * series.step_px - index * series.gap_px
            marks.append(
                ShapeGeometry(
                    kind="circle",
                    cx=round(cx, 2),
                    cy=round(cy, 2),
                    r=round(max(MIN_RING_PX, min(radius, reach)), 2),
                    stroke=tone,  # type: ignore[arg-type]
                    stroke_px=series.stroke_px,
                )
            )
    elif series.mark == "bar":
        row_h = max(1.0, (h_px - series.gap_px * (len(values) - 1)) / len(values))
        for index, value in enumerate(values):
            length = min(float(w_px), series.start_px + value * series.step_px)
            top = index * (row_h + series.gap_px)
            marks.append(
                ShapeGeometry(
                    kind="polygon",
                    points=(
                        (0.0, round(top, 2)),
                        (round(length, 2), round(top, 2)),
                        (round(length, 2), round(top + row_h, 2)),
                        (0.0, round(top + row_h, 2)),
                    ),
                    fill=tone,  # type: ignore[arg-type]
                )
            )
    else:  # a tick: a graduation from the rim inward, each one the data's own step
        for index, value in enumerate(values):
            angle = math.radians(90.0 + (index / len(values)) * 360.0)
            inner = series.start_px + value * series.step_px
            marks.append(
                ShapeGeometry(
                    kind="path",
                    d=(
                        f"M {cx + reach * math.cos(angle):.2f} {cy + reach * math.sin(angle):.2f} "
                        f"L {cx + inner * math.cos(angle):.2f} {cy + inner * math.sin(angle):.2f}"
                    ),
                    stroke=tone,  # type: ignore[arg-type]
                    stroke_px=series.stroke_px,
                )
            )
    return tuple(marks)


def transform_of(row: TransformRow | None, x: int, y: int, w: int, h: int) -> Transform | None:
    """The row's angles and the axis-aligned bounds they occupy on the page.

    The bounds are the box's own corners sheared and turned about the origin; the invariant then
    measures the bounds, never the upright box (ADR-0117, ADR-0122 item 2).
    """
    if row is None:
        return None
    corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    turned = [
        _turn(cx, cy, x + row.origin[0] * w, y + row.origin[1] * h, row) for cx, cy in corners
    ]
    left = max(0, math.floor(min(one[0] for one in turned)))
    top = max(0, math.floor(min(one[1] for one in turned)))
    right = math.ceil(max(one[0] for one in turned))
    bottom = math.ceil(max(one[1] for one in turned))
    return Transform(
        rotate_deg=row.rotate_deg,
        skew_x_deg=row.skew_x_deg,
        skew_y_deg=row.skew_y_deg,
        origin=row.origin,
        bounds_px=(left, top, max(1, right - left), max(1, bottom - top)),
    )


def _turn(cx: float, cy: float, px: float, py: float, row: TransformRow) -> tuple[float, float]:
    """One point sheared then rotated about the origin, in the reader's own order."""
    sheared_x = cx + math.tan(math.radians(row.skew_x_deg)) * (cy - py)
    sheared_y = cy + math.tan(math.radians(row.skew_y_deg)) * (cx - px)
    angle = math.radians(row.rotate_deg)
    dx, dy = sheared_x - px, sheared_y - py
    return (
        px + dx * math.cos(angle) - dy * math.sin(angle),
        py + dx * math.sin(angle) + dy * math.cos(angle),
    )


def clip_of(
    row: ClipRow | None,
    picture: Picture | None,
    need_px: int,
    style: Style,
) -> tuple[Clip | None, Reason | None]:
    """The clip the row states, resolved from the picture's own offers, or a stated refusal.

    A cut-out holds at the offer's own `holds_px` (or its pixel width when it states none): it is
    a finished cut edge, never resampled upward. Today's subject mask holds at
    `MASK_COLUMNS x style.mask.print_px_per_cell`, the legacy fallback until the matte offer
    states its own hold (the offer wins when it does).
    """
    if row is None:
        return None, None
    if row.by == "shape":
        return Clip(shape=row.shape), None
    facts = of(picture) if picture is not None else None
    if row.by == "cutout":
        cutout = facts.cutout if facts is not None else None
        if cutout is None:
            return None, _unavailable(need_px, "cutout", _missing_offer(picture))
        holds = cutout.holds_px or cutout.px_w
        if need_px > holds:
            return None, _too_small(holds, need_px, "cutout")
        return Clip(cutout_src=cutout.url, cutout_model=cutout.model, holds_px=holds), None
    subject = facts.capacity.subject if facts is not None else None
    if subject is None or subject.mask is None:
        return None, _unavailable(need_px, "mask", _missing_offer(picture))
    holds = int(MASK_COLUMNS * style.mask.print_px_per_cell)
    if need_px > holds:
        return None, _too_small(holds, need_px, "mask")
    return (
        Clip(
            mask=subject.mask,
            mask_columns=MASK_COLUMNS,
            mask_model=subject.source,
            holds_px=holds,
        ),
        None,
    )


def _missing_offer(picture: Picture | None) -> str:
    """Why the requested clip has no material: no picture, or no offer on this picture."""
    return "missing_picture" if picture is None else "missing_offer"


def _unavailable(need: int, kind: str, cause: str) -> Reason:
    return Reason(
        kind="layout",
        code="clip.unavailable",
        params={"by": kind, "cause": cause, "need_px": need},
    )


def _too_small(holds: int, need: int, kind: str) -> Reason:
    return Reason(
        kind="limit",
        code="clip.mask_too_small",
        params={"holds_px": holds, "need_px": need, "clip": kind},
    )


__all__ = [
    "DEFAULT_TONE",
    "Drawn",
    "clip_of",
    "expand_series",
    "filter_of",
    "series_values",
    "transform_of",
]
