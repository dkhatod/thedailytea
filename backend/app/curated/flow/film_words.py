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
    return " · ".join(one for one in (_channel(item), fact_line_short(item)) if one)


def fact_line_short(item: ItemFacts) -> str:
    """The stated running time, in its own words: the edge print's third column and the foot.

    A source that states its own second prints it (`36:46`, `contracts/minutes.py::clock_text`);
    one that states only minutes keeps the minute line (`37 min`), so a version fetched before
    the source stated a second reads as it always read. **Every page that prints a running
    time reads this one word**: the feature page, the wall and the proof sheet each kept their
    own clock, and each printed `37:00` — a second the source never stated.
    """
    length = item.length
    if length is None or length.source != "stated" or length.value <= 0:
        return ""
    if length.seconds is not None:
        return clock_text(length.seconds)
    return f"{int(length.value)} min"


#: The proof sheet imports this word under its old private name; one word, two spellings, so
#: its file keeps its import and no lane's diff reaches into another lane's module.
_fact_line_short = fact_line_short


def weight_word(item: ItemFacts, path: str) -> str:
    """The word a page prints for the fact that sizes it, in that fact's own unit.

    A wall sized by running time (`facts.length`) prints the stated time (`36:46`, or `37 min`
    when the source states no second), and a wall sized by any other fact prints the number
    itself. The path is the row's data; this is the one place that turns a measured number into
    the reader's word, so a page never prints `37:00` for a source that never said `:00`.
    """
    if path == "facts.length":
        # A stated second prints as the source stated it (`36:46`); a length the engine counted
        # from the copy prints its own minutes (`12 min`) — never a `:00` nobody said.
        stated = fact_line_short(item)
        if stated:
            return stated
        value = _measure(item, path)
        return "" if value is None else f"{round(value)} min"
    value = _measure(item, path)
    return "" if value is None else f"{round(value):,}"


def _measure(item: ItemFacts, path: str) -> float | None:
    """A measured fact as a number, for the word a page prints beside it."""
    from .stills import weight_of

    value = weight_of(item, path)
    return value if value else None


def total_word(minutes: float) -> str:
    """A running total in words a reader cannot misread: `3 h 04 min`, `59 min`, `2 h`.

    A wall's head adds up what its screens ask of the reader, and a sum has no source second to
    claim, so it never prints a clock's colon (`3:04` beside a screen's `1:53` reads as three
    minutes four seconds). Hours and minutes are spelled where they are, and a whole hour prints
    no `00 min`.
    """
    whole = max(0, int(minutes))
    hours, rest = divmod(whole, 60)
    if not hours:
        return f"{rest} min"
    return f"{hours} h" if not rest else f"{hours} h {rest:02d} min"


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
    time = fact_line_short(item).upper()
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
