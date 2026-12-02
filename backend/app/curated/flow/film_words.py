"""The words a film frame prints on its edge and under it, measured to one line.

A proof sheet's frame carries two sets of words: the **edge print** on the film base (the frame's
number, its channel and its stated running time) and the words the sheet measures before it draws
them. Both are this module's, because both answer one question — how many words fit on the frame
the roll gave — and neither is the sheet's business of where frames go.
"""

from __future__ import annotations

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import clock_text
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style

from .continuation import _channel
from .form_primitives import _lines


def _channel_line(item: ItemFacts) -> str:
    """A frame's foot on paper: its channel and its stated minutes, never the source's name."""
    return " · ".join(one for one in (_channel(item), _fact_line_short(item)) if one)


def _fact_line_short(item: ItemFacts) -> str:
    """The stated running time, in its own words: the edge print's third column and the foot.

    A source that states its own second prints it (`36:46`, `contracts/minutes.py::clock_text`);
    one that states only minutes keeps the minute line (`37 min`), so a version fetched before
    the source stated a second reads as it always read.
    """
    length = item.length
    if length is None or length.source != "stated" or length.value <= 0:
        return ""
    if length.seconds is not None:
        return clock_text(length.seconds)
    return f"{int(length.value)} min"


def _frame_width(item: ItemFacts, want: int) -> int:
    """The width a frame may draw: the cell, or the still's own pixels when they are smaller."""
    capacity = of(item.picture).capacity if item.picture is not None else None
    native = capacity.px_w if capacity is not None else None
    return min(want, native) if native else want


def _edge_word(style: Style, item: ItemFacts, number: str, *, select: bool, width: int = 0) -> str:
    """The edge print's words: the frame's number, its channel and its stated running time.

    A film's edge print is one line: on a narrow frame the time gives way first, then the
    channel, so the print never wraps into the frame or the caption below it.
    """
    word = style.labels.get("sheet.edge", "{number}  {channel}  {time}")
    channel = (_channel(item) or "").upper()
    time = _fact_line_short(item).upper()
    mark = f" · {style.labels.get('sheet.select', 'SELECT')}" if select else ""
    for text in (
        word.format(number=number, channel=channel, time=time) + mark,
        word.format(number=number, channel=channel, time="").strip() + mark,
        f"{number}{mark}",
    ):
        if not width or _one_line(style, text, width):
            return text
    return f"{number}{mark}"


def _one_line(style: Style, text: str, width: int) -> bool:
    """Whether the edge print's words break on one line at the frame's own measure."""
    spec = style.types["more-source"]
    size = getattr(spec, "size_px", None) or 12
    tracking = getattr(spec, "tracking_px", None) or 0.0
    lines = _lines(text, width, size, spec.cut, tracking, limit=1)
    return bool(lines) and lines[0].text.strip() == " ".join(text.split())
