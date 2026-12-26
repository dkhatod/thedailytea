"""The listing clock helpers: which dated rows a listing's window holds.

Split from `desk_listing` so the selection module stays under its size budget while the
window, rank and midnight helpers remain one owner.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime, timedelta

from app.curated.contracts.desk_records import FormatSpec
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import resolve_fact, stated_instant


def rank_claim(path: str, item: ItemFacts) -> float:
    """The number a desk ranks one claimed item by; an item that states none ranks last."""
    value = resolve_fact(path, [item], ())
    return float(value) if isinstance(value, int | float) else float("-inf")


def states_no_clock(moment: datetime) -> bool:
    """Whether a listing's own clock reads midnight, which is how a date-only listing arrives."""
    return moment.hour == 0 and moment.minute == 0


def untimed_listings(spec: FormatSpec, items: Sequence[ItemFacts]) -> int:
    """How many of one desk's listings state a day and no clock, so the desk can say so."""
    if spec.group_by is None:
        return 0
    return sum(
        1
        for item in items
        if (moment := stated_instant(spec.group_by, item)) is not None and states_no_clock(moment)
    )


def listing_window(day: date, days: int) -> tuple[date, date]:
    """The days a listing reaches: the edition's own day, and the day it stops before."""
    return day, day + timedelta(days=days)
