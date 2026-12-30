"""What the room's parts share: the weight a story ranks by, a type row, a day, the tick marks.

One job: the small pure helpers that `room.py`, `room_monument.py` and `room_axis.py` all call,
so none of them imports another and none writes a helper twice.
"""

from __future__ import annotations

from datetime import datetime

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import resolve_fact
from app.curated.contracts.page_draw import ShapeGeometry
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style

from .form_primitives import line_px_for
from .screen_furniture import cut_of, size_of


def weight_of(item: ItemFacts, path: str) -> int:
    """The number a room ranks one story by; a story that states none weighs nothing."""
    value = resolve_fact(path, [item], ())
    return int(value) if isinstance(value, int | float) else 0


_TEXT_ROLES = {
    "title": "title",
    "row-title": "heading",
    "row-summary": "deck",
    "row-meta": "note",
    "label": "label",
}


def _row(
    style: Style, name: str, fallback: str, *, frame: Frame | None = None
) -> tuple[float, float, str]:
    """A type row's size, line and cut: the designer's row for this frame, never A4's alone.

    The line box is the same line_px_for owner _text stamps, so a declared box and the lines
    it holds never disagree about a line's height.
    """
    base = style.types.get(name) or style.types[fallback]
    row = frame.type_scale.spec(name, base) if frame is not None else base
    size = float(size_of(style, name, fallback=fallback) or 14)
    if frame is not None and row is not base:
        size = float(row.size_px or size)
    line = line_px_for(_TEXT_ROLES.get(fallback, "label"), size)
    cut = (
        row.cut if frame is not None and row is not base else cut_of(style, name, fallback=fallback)
    )
    return size, line, cut


def _day(item: ItemFacts) -> str:
    when = item.when.at if item.when is not None else None
    return f"{when.day} {when:%b}".upper() if isinstance(when, datetime) else ""


def _bars(count: int, *, tick: int, gap: int, high: int, tone: str = "accent") -> tuple:
    """One mark per unit: a thin bar each, left to right (the gauge and a row's strip)."""
    return tuple(
        ShapeGeometry(
            kind="path",
            d=f"M{i * (tick + gap)} 0 H{i * (tick + gap) + tick} V{high} H{i * (tick + gap)} Z",
            fill=tone,  # type: ignore[arg-type]
        )
        for i in range(count)
    )


def _shape(marks: tuple, *, x: int, y: int, w: int, h: int, group: str) -> Primitive:
    return Primitive(
        type="shape",
        role="marks",
        x_px=x,
        y_px=y,
        w_px=max(1, w),
        h_px=max(1, h),
        shape=marks,
        group_id=group,
    )
