"""How many reads a desk opens with, and which stories they are (D150/D151).

Owner, D150/D151: a desk's front is READS — its strongest features while the edition's page
budget allows — and the rest of the day's articles print as briefs (D149). Every number here
is style data (`pages.shapes`, the desk row's `page_cap`); nothing here names a desk, a
count or a page. The editor decides the plan with these and the flow prints it, so the plan
and the paper cannot part company on which stories are the desk's reads.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .style import Style


@dataclass(frozen=True)
class ReadCandidate:
    """One story a desk could open with: its weight and its printed minutes, if priced."""

    item_id: str
    weight: float
    minutes: float | None


def read_allowance(style: Style, desk_id: str, depth: str = "") -> int:
    """How many reads this desk may open with: the edition shape's own numbers (D150/D151).

    The shape is the reader's length (`preset.time`), and it states the page target and the
    read bounds for the PRINT frame — the frame the edition counts its pages on,
    `style.frames[0]`. Every frame reads the same numbers, so the phone opens the same reads
    as the sheet. One read costs at most its desk's `page_cap` pages and the rest of the
    paper takes about as many pages again, so the reads may take half the budget. A style
    that states no target lets the reading room decide alone.
    """
    shape = style.pages.shape(depth)
    frame = next(
        (one for one in shape.frames if one == style.frames[0].frame_id),
        next(iter(shape.frames), ""),
    )
    numbers = shape.frames.get(frame)
    if numbers is None:
        return 1
    row = style.desk_row(desk_id)
    cap = max(1, (row.page_cap if row is not None and row.page_cap else 1))
    if numbers.page_target <= 0:
        return max(1, numbers.reads_max)
    affordable = numbers.page_target // (2 * cap)
    return max(numbers.reads_min, min(numbers.reads_max, affordable))


def choose_reads(candidates: Sequence[ReadCandidate], *, allowance: int, room: float) -> list[str]:
    """The strongest priced stories that fit the allowance and the desk's reading room.

    An unpriced cut prints as a brief: the paper never promises a read it cannot length.
    One read always opens the desk when one is priced, because a quiet day still reads.
    """
    taken: list[str] = []
    spent = 0.0
    for one in sorted(candidates, key=lambda candidate: -candidate.weight):
        if one.minutes is None:
            continue
        if len(taken) >= allowance:
            break
        if taken and spent + one.minutes > room:
            break
        taken.append(one.item_id)
        spent += one.minutes
    return taken
