"""Fitting a part of a story into the room a page has left.

This is the one loop that decides how many whole blocks a region prints. It pays
for the region's typographic events, refuses to stop on a subheading, and fits
the measured height rather than the sum of the block rows. The planner and the
hand-authored target both come through here, so neither can drift from the other.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..model import Item
from . import events
from .measure import Measure

ORPHAN_BODY_ROWS = 2
"""Rows of copy a titled region must print under its head.

A headline and a jump line can fit in six rows and leave the reader one line of
type, which reads as a page that ran out. The head is measured, not guessed:
`Measure.head_rows` asks the measurer what it charged.
"""

JUMP_ROWS = 1
"""Rows the jump line costs: `continued on page N`, set as one line of label type
at the foot of a part that does not finish. `docs/paper-page-design.md` rule 4:
"the jump line exists only when a story actually continues, so the solver charges
it when a part splits and charges nothing for a story that fits."""


@dataclass(frozen=True, slots=True)
class Fitted:
    """A printed range, its charged height and the events it pays for."""

    start: int
    end: int
    rows: int
    chosen: tuple[events.Event, ...]
    jump: bool = True
    """Whether this part prints its jump line, and whether `rows` paid for it."""


def fit_part(
    m: Measure,
    item: Item,
    start: int,
    *,
    span: int,
    role: str,
    room: int,
    plate: bool = True,
    step: str | None = None,
    minimum: int = 1,
    allow_quote: bool = True,
    first: bool = True,
    wanted: int | None = None,
    allowed_events: tuple[str, ...] | None = None,
    layout: str = "",
) -> Fitted | None:
    """Print as much of this part as fits, or nothing at all."""
    if start >= len(item.body) or room <= 0:
        return None
    chosen = events.for_region(
        item,
        start=start,
        span_px=m.block_px(span),
        leading_px=m.leading_px,
        role=role,
        type_role=step or role,
        room_rows=room,
        allow_quote=allow_quote,
        allowed=allowed_events,
    )
    # A quote is the first thing a tight region gives up: the story matters more.
    for attempt in (
        chosen,
        tuple(event for event in chosen if event.kind == "drop-cap"),
        (),
    ):
        fitted = _fit(
            m,
            item,
            start,
            span=span,
            role=role,
            room=room,
            plate=plate,
            step=step,
            minimum=minimum,
            chosen=attempt,
            first=first,
            wanted=wanted,
            layout=layout,
        )
        if fitted is not None:
            return fitted
    return None


def _fit(
    m: Measure,
    item: Item,
    start: int,
    *,
    span: int,
    role: str,
    room: int,
    plate: bool,
    step: str | None,
    minimum: int,
    chosen: tuple[events.Event, ...],
    first: bool,
    wanted: int | None,
    layout: str = "",
) -> Fitted | None:
    room -= events.rows(chosen)
    if room <= 0:
        return None
    taken = m.take(item, span, role, start, room, plate=plate, step=step)
    # A part may not stop on a subheading: it would print alone on the next page.
    taken = _trim(m, item, start, taken)
    head = m.head_rows(item, span, role, start, plate=plate, step=step)
    height = 0
    jump = False
    while taken >= minimum and taken > 0:
        continues = start + taken - 1 < len(item.body) - 1
        bare = m.height(
            item,
            span,
            role,
            start,
            start + taken - 1,
            plate=plate,
            step=step,
            event_rows=events.rows(chosen),
            layout=layout,
        )
        if continues and wanted is None and bare - head < ORPHAN_BODY_ROWS:
            # The headline would print with nothing to read under it, and there is
            # more of this story to print. Give the block back: the part ends a
            # block earlier, or moves whole to the next page. A story's tail is
            # exempt, because refusing it would lose the copy outright, and a
            # missing paragraph is worse than a short one.
            taken = _trim(m, item, start, taken - 1)
            continue
        if continues and bare + JUMP_ROWS <= room:
            # The jump line is charged, and printed.
            height, jump = bare + JUMP_ROWS, True
            break
        if bare <= room:
            # It cannot afford the jump line: print the copy, and print no line.
            # A courtesy line never costs a whole story its page.
            height, jump = bare, False
            break
        taken -= 1
        taken = _trim(m, item, start, taken)
    if taken < minimum:
        # Stopping before a subheading is a correct break, not a scrap: the part
        # that follows cannot print the heading without its paragraph.
        if taken >= 1 and m.ends_on_heading(item, start + taken):
            minimum = taken
        else:
            return None
    if wanted is not None and taken > wanted:
        taken = wanted
        height = m.height(
            item,
            span,
            role,
            start,
            start + taken - 1,
            plate=plate,
            step=step,
            event_rows=events.rows(chosen),
            layout=layout,
        )
        if height > room:
            return None
    return Fitted(start, start + taken - 1, height, chosen, jump)


def _trim(m: Measure, item: Item, start: int, taken: int) -> int:
    while taken > 0 and m.ends_on_heading(item, start + taken - 1):
        taken -= 1
    return taken


__all__ = ["JUMP_ROWS", "Fitted", "fit_part"]
