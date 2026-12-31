"""The dated axis: each story a dot on the day it was published.

One job: draw the axis, its two end dates and the day labels of the heaviest stories.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import sqrt

from app.curated.contracts.desk_records import RoomSpec
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_draw import ShapeGeometry
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style

from .form_primitives import _text, _width
from .room_support import _day, _row, _shape, weight_of


def _axis(
    out: list[Primitive],
    style: Style,
    spec: RoomSpec,
    items: Sequence[ItemFacts],
    *,
    x0: int,
    w: int,
    y: int,
    frame: Frame,
) -> None:
    """The dated axis: each story a dot on the day it was published, larger as more filed it."""
    dated = [(one, one.when.at) for one in items if one.when is not None]
    if len(dated) < 2:
        return
    l_size, _, l_cut = _row(style, spec.label_type, "label", frame=frame)
    first = min(at for _, at in dated)
    last = max(at for _, at in dated)
    span = max((last - first).total_seconds(), 86400.0)
    base = 40
    marks: list[ShapeGeometry] = [
        ShapeGeometry(kind="path", d=f"M0 {base} H{w} V{base + 1} H0 Z", fill="hair")
    ]
    pad = 14
    for one, at in dated:
        cx = pad + (at - first).total_seconds() / span * (w - 2 * pad)
        r = max(3.0, sqrt(weight_of(one, spec.weight)) * 3.2)
        marks.append(ShapeGeometry(kind="circle", cx=cx, cy=base, r=r, fill="accent", opacity=0.85))
        if one is items[0]:
            marks.append(
                ShapeGeometry(
                    kind="circle", cx=cx, cy=base, r=r + 4, stroke="accent", stroke_px=1.0
                )
            )
    out.append(_shape(tuple(marks), x=x0, y=y, w=w, h=base + 14, group="room:axis"))
    title = style.labels.get("room.axis", "When published")
    out.append(
        _text(
            "label", title, x=x0, y=y, w=w // 2, h=int(l_size) + 4, size=l_size, cut=l_cut,
            tone="soft", caps=True, tracking=1.6,
        )
    )  # fmt: skip
    ends = f"{first.day} {first:%b} - {last.day} {last:%b}".upper()
    width = _width(ends, l_cut, l_size, 1.6)
    out.append(
        _text(
            "label", ends, x=x0 + w - width, y=y, w=width + 2, h=int(l_size) + 4, size=l_size,
            cut=l_cut, tone="soft", caps=True, tracking=1.6, align="right",
        )
    )  # fmt: skip
    # The three heaviest stories name their day; a label that would land on another, or past the
    # sheet's edge, is moved inside it, and one that still collides is not printed (two stories
    # on one day state it once).
    taken: list[tuple[int, int]] = []
    heavy = sorted(dated, key=lambda p: -weight_of(p[0], spec.weight))[:3]
    for one, at in heavy:
        cx = x0 + pad + (at - first).total_seconds() / span * (w - 2 * pad)
        text = _day(one)
        tw = _width(text, l_cut, l_size, 1.6)
        left = int(min(max(cx - tw / 2, x0), x0 + w - tw - 2))
        if any(left < end + 8 and left + tw + 2 > start - 8 for start, end in taken):
            continue
        taken.append((left, left + tw + 2))
        out.append(
            _text(
                "label", text, x=left, y=y + base + 20, w=tw + 2,
                h=int(l_size) + 4, size=l_size, cut=l_cut, tone="soft", caps=True, tracking=1.6,
            )
        )  # fmt: skip
