"""Typographic events: the drop cap and the pull quote.

An event is not decoration. It costs rows, and the measurer charges those rows to
the region that earns it. The rule and the charge live here together, so the
drawing has one thing to obey and the planner has one thing to pay.

The drawing's CSS and these numbers must stay in step. The browser drift probe is
the check: a region that draws taller than it was charged is a bug in this file.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from dataclasses import dataclass

from app.composition.typography import TypeSpec, lines_of

from ..model import Item
from .figures import Figure
from .figures import find as find_figure
from .kinds import allows_event

#: Lines of the first paragraph a drop cap swallows.
CAP_LINES = 3
#: The cap's width in px at three lines deep. A serif capital is about .62 of its
#: height wide; the drawing sets the cap to the same box.
CAP_WIDTH_PX = 53
"""Width the drop cap holds, in pixels, at the drawing's 3.35-lead font size.

Measured and drawn from this one number. At 46 the glyph was wider than the box it
floated in, so the body text slid under the capital: the "T" of "The photographer"
arrived with "he photographs" printed across its crossbar, which reads as a clipped
letter. The width must be at least the glyph's advance, not its ink."""
#: A pull quote sets larger than body and needs rules above and below.
QUOTE_PX = 23
QUOTE_LEADING_PX = 30
#: Two rules plus their air, charged as one number.
QUOTE_RULE_PX = 26
#: A quote shorter than this is a fragment, not a line worth setting large.
MIN_QUOTE_CHARS = 70
#: A number panel sets one figure at this size, with its sentence beside it.
NUMERAL_PX = 92
NUMERAL_LEADING_PX = 96
FIGURE_LABEL_PX = 13
FIGURE_LABEL_LEADING_PX = 18

_SENTENCE = re.compile(r"[^.!?]+[.!?]+")


@dataclass(frozen=True, slots=True)
class Event:
    """One typographic event and the rows it costs."""

    kind: str
    """`drop-cap` or `pull-quote`."""
    rows: int
    text: str = ""
    """The quoted sentence, or the figure's value. Empty for a drop cap."""
    label: str = ""
    """The sentence a figure comes from. Empty unless this is a number panel."""

    def reason(self, region: object) -> dict:
        return {
            "kind": "device",
            "code": self.kind,
            "params": {
                "slot": getattr(region, "slot", ""),
                "rows": self.rows,
                "lines": CAP_LINES if self.kind == "drop-cap" else None,
            },
        }


def first_paragraph(item: Item, start: int) -> str | None:
    """The first paragraph a region prints, or nothing if it opens on a heading."""
    if start >= len(item.body):
        return None
    block = item.body[start]
    if block.get("kind") != "paragraph":
        return None
    return str(block.get("text", "")).strip()


def longest_sentence(text: str) -> str | None:
    """The sentence worth setting large, or nothing if none is long enough."""
    best = max((part.strip() for part in _SENTENCE.findall(text)), key=len, default="")
    return best if len(best) >= MIN_QUOTE_CHARS else None


def cap_rows(block_px: int) -> int:
    """Rows a drop cap adds.

    The cap narrows the first `CAP_LINES` lines, so the paragraph spends those
    lines on fewer characters and sometimes needs one more line. That is the
    whole charge: a float does not add height, it redistributes it.
    """
    return math.ceil(CAP_LINES * CAP_WIDTH_PX / max(1, block_px))


def figure_rows(label: str, block_px: int, leading_px: int) -> int:
    """Rows a number panel adds: the numeral, its sentence, and the rule."""
    spec = TypeSpec(
        size_px=FIGURE_LABEL_PX, leading_px=FIGURE_LABEL_LEADING_PX, column_px=block_px // 2
    )
    lines = lines_of(label, spec)
    return math.ceil((NUMERAL_LEADING_PX + lines * FIGURE_LABEL_LEADING_PX) / max(1, leading_px))


def quote_rows(text: str, block_px: int, leading_px: int) -> int:
    """Rows a pull quote adds: its own lines, two rules and their air."""
    spec = TypeSpec(size_px=QUOTE_PX, leading_px=QUOTE_LEADING_PX, column_px=block_px)
    lines = lines_of(text, spec)
    return math.ceil((lines * QUOTE_LEADING_PX + QUOTE_RULE_PX) / max(1, leading_px))


def _cap(
    item: Item, start: int, span_px: int, leading_px: int, role: str, type_role: str, room_rows: int
) -> Event | None:
    """A lead opens with a drop cap when its column can hold the glyph.

    A drop cap is 46px of capital. In a column narrower than about that plus a few
    characters the glyph is wider than the line box and the region clips it: the
    "T" of "The photographer" arrived on the page with its left arm cut off. The
    event is refused rather than drawn clipped.
    """
    if role != "lead" or first_paragraph(item, start) is None:
        return None
    if span_px < CAP_WIDTH_PX * 2:
        return None
    return Event("drop-cap", cap_rows(span_px))


def _figure(
    item: Item, start: int, span_px: int, leading_px: int, role: str, type_role: str, room_rows: int
) -> Event | None:
    """A story that states a figure gets the number panel, if the room allows."""
    if type_role not in {"display", "lead", "feature", "story"}:
        return None
    figure = find_figure(item, start=start)
    if figure is None:
        return None
    rows = figure_rows(figure.label, span_px, leading_px)
    if rows > max(4, room_rows // 2):
        return None
    return Event("number-panel", rows, figure.value, figure.label)


def _quote(
    item: Item, start: int, span_px: int, leading_px: int, role: str, type_role: str, room_rows: int
) -> Event | None:
    """A sentence worth setting large, when the region can spare a third of it."""
    if type_role not in {"display", "lead", "feature", "story"}:
        return None
    opening = first_paragraph(item, start)
    if opening is None:
        return None
    sentence = longest_sentence(opening)
    if sentence is None:
        return None
    rows = quote_rows(sentence, span_px, leading_px)
    if rows > max(3, room_rows // 3):
        return None
    return Event("pull-quote", rows, sentence)


@dataclass(frozen=True, slots=True)
class EventSpec:
    """One typographic event: what it is called, when it applies, what it costs.

    A new event is one proposal function plus one row here. The chooser does not
    know any event by name, so it cannot grow a branch per event.
    """

    name: str
    order: int
    """Lower prints first when several events could fit: a figure outranks a quote."""
    propose: Callable[..., Event | None]


EVENTS: tuple[EventSpec, ...] = (
    EventSpec("drop-cap", 0, _cap),
    EventSpec("number-panel", 1, _figure),
    EventSpec("pull-quote", 2, _quote),
)


def for_region(
    item: Item,
    *,
    start: int,
    span_px: int,
    leading_px: int,
    role: str,
    type_role: str,
    room_rows: int,
    allow_quote: bool,
    allowed: tuple[str, ...] | None = None,
) -> tuple[Event, ...]:
    """The events this region earns: a cap, then the loudest one that fits.

    A page carries one loud event, so `allow_quote` gates every event above a cap.
    `kinds.allows_event` gates by the material's kind, so a listing cannot carry a
    number panel and a data report cannot carry a pull quote unless it says so.
    """
    chosen: list[Event] = (
        [Event("drop-cap", cap_rows(span_px))]
        if (role == "lead" and first_paragraph(item, start) is not None)
        else []
    )
    if not allow_quote:
        return tuple(chosen)
    for spec in sorted(EVENTS, key=lambda event: event.order):
        if spec.name == "drop-cap" or not allows_event(item, spec.name):
            continue
        if allowed is not None and spec.name not in allowed:
            continue
        event = spec.propose(item, start, span_px, leading_px, role, type_role, room_rows)
        if event is not None:
            chosen.append(event)
            break
    return tuple(chosen)


def apply(region: object, events: tuple[Event, ...]) -> object:
    """Set an event on a region. Kept here so plan.py stays a data module."""
    from dataclasses import replace

    cap = any(event.kind == "drop-cap" for event in events)
    quote = next((event.text for event in events if event.kind == "pull-quote"), None)
    panel = next((event for event in events if event.kind == "number-panel"), None)
    return replace(
        region,
        drop_cap=cap,
        pull_quote=quote,
        figure=Figure(panel.text, panel.label, 0) if panel is not None else None,
    )


def rows(events: tuple[Event, ...]) -> int:
    return sum(event.rows for event in events)


__all__ = [
    "CAP_LINES",
    "CAP_WIDTH_PX",
    "EVENTS",
    "MIN_QUOTE_CHARS",
    "QUOTE_LEADING_PX",
    "QUOTE_PX",
    "QUOTE_RULE_PX",
    "Event",
    "apply",
    "cap_rows",
    "first_paragraph",
    "for_region",
    "longest_sentence",
    "quote_rows",
    "rows",
]
