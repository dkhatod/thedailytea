"""A listing desk's own rows: the dates its window holds, on each source's own clock.

One responsibility, split out of `desk_plan` (which is over its size ceiling with it): the
editor decides *which* of a desk's items a listing prints, and the plan's rows are adjusted
to match. Nothing here chooses a desk, a format or a page: a format states `listing_days`,
and this module reads that row.

Why a listing exists at all: `modes.may_print` refuses an event as a feature, so before this
a listing was only ever a rundown row, and `order.capped_rows` keeps 24 rows for the whole
paper by reading weight. On the live nights (29 November to 1 December 2026) every London
event lost that cut and printed nowhere. See `evidence/events/EXIT-EV1.md`.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta

from app.curated.contracts.desk_records import FormatSpec
from app.curated.contracts.editorial import RundownGroup
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import resolve_fact, stated_instant
from app.curated.contracts.style import Style

from .types import Edition


def listing_rows(
    style: Style,
    edition: Edition,
    *,
    pool: Sequence[ItemFacts],
    membership: Mapping[str, str],
    desk_ids: Sequence[str],
    desk_meta: Mapping[str, tuple[str, str]],
) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """What each listing desk prints, and what it offers the page: two maps, desk to item ids.

    A format that states `listing_days` prints a listing of its own: its desk's claimed items
    whose group fact falls from the edition's day to that many days after it, on the clock the
    source states. A listing spends no reading minutes and is not a rundown row, so neither the
    selector nor the rundown cap chooses it (`capped_rows` sends a day of 60 events to More).
    An item outside the window, or one that states no time at all, stays in More: the reader
    still meets it, and the desk's reason states how many did.

    A format that also states `listing_reach_days` offers the dated rows between its window and
    that reach, in time order, to the page: the editor cannot know how much room the page will
    have, so the pour asks for whole days of them (`flow/pour/pour.py`, ADR-0121). An offer is never
    a printed row, so a desk whose window is empty offers nothing: a page of far dates is not
    a listing.

    The first map holds only the desks that print a listing, and only when they have rows.
    """
    printed: dict[str, list[str]] = {}
    offered: dict[str, list[str]] = {}
    for desk, (_name, fmt) in desk_meta.items():
        if desk not in desk_ids:
            continue
        spec: FormatSpec | None = style.formats.get(fmt)
        if spec is not None and spec.prints_all:
            claimed = [item for item in pool if membership.get(item.item_id) == desk]
            if spec.rank_by is not None:
                claimed.sort(key=lambda item: _rank(spec.rank_by or "", item), reverse=True)
            if claimed:
                printed[desk] = [item.item_id for item in claimed]
            continue
        if spec is None or spec.listing_days is None or spec.group_by is None:
            continue
        first, after = _listing_window(edition.date, spec.listing_days)
        _, end = _listing_window(edition.date, max(spec.listing_days, spec.listing_reach_days or 0))
        timed: list[tuple[datetime, str]] = []
        for item in pool:
            if membership.get(item.item_id) != desk:
                continue
            moment = stated_instant(spec.group_by, item)
            if moment is None or not first <= moment.date() < end:
                continue
            if item.when is not None and item.when.kind == "published":
                # A listing prints dates a reader can stand in a queue for. An article's own
                # publication instant lands in the same window and is not one: the Local desk's
                # agenda claimed a 10-minute story, and the plan then owned it twice (its
                # feature and its row), which `EditorialPlan` refuses at `editorial.py:658`.
                # The story keeps its place: its desk prints it as a row (`with_listing`).
                continue
            if _states_no_clock(moment):
                # The source stated a day and no clock, and its midnight is not a time the
                # reader can stand in a queue: the listing keeps its line in More instead of
                # printing "00:00 FAQs" as if a room opened then (1 Dec, Royal Albert Hall).
                continue
            timed.append((moment, item.item_id))
        timed.sort()
        inside = [item_id for moment, item_id in timed if moment.date() < after]
        if inside:
            printed[desk] = inside
            if len(inside) < len(timed):
                offered[desk] = [item_id for moment, item_id in timed if moment.date() >= after]
    return printed, offered


def _rank(path: str, item: ItemFacts) -> float:
    """The number a desk ranks one claimed item by; an item that states none ranks last."""
    value = resolve_fact(path, [item], ())
    return float(value) if isinstance(value, int | float) else float("-inf")


def _states_no_clock(moment: datetime) -> bool:
    """Whether a listing's own clock reads midnight, which is how a date-only listing arrives."""
    return moment.hour == 0 and moment.minute == 0


def untimed_listings(spec: FormatSpec, items: Sequence[ItemFacts]) -> int:
    """How many of one desk's listings state a day and no clock, so the desk can say so."""
    if spec.group_by is None:
        return 0
    return sum(
        1
        for item in items
        if (moment := stated_instant(spec.group_by, item)) is not None and _states_no_clock(moment)
    )


def listing_spec(style: Style, meta: tuple[str, str]) -> FormatSpec | None:
    """The format row a desk prints in, when that format prints a listing of its own."""
    spec = style.formats.get(meta[1])
    return spec if spec is not None and spec.listing_days is not None else None


def with_listing(
    groups: Sequence[RundownGroup],
    full: Sequence[RundownGroup],
    listed: Sequence[str],
) -> list[RundownGroup]:
    """The rundown with a listing desk's own rows added back to the group their kind reads in.

    The cap cut them (an event earns no reading weight), and the desk prints them in the order
    its group fact gives, so their place in the rundown's own order costs the page nothing. The
    plan then states what the paper prints, in the one place it states its rows.
    """
    if not listed:
        return list(groups)
    place = {item_id: group.group_id for group in full for item_id in group.item_ids}
    # A listing the cap already kept is a row twice if it is added again: the desk prints it
    # either way, and the plan states an item once (`EditorialPlan` refuses a double print).
    kept = {item_id for group in groups for item_id in group.item_ids}
    added: dict[str, list[str]] = defaultdict(list)
    for item_id in listed:
        group_id = place.get(item_id)
        if group_id is not None and item_id not in kept:
            added[group_id].append(item_id)
    out = [
        RundownGroup(
            group_id=group.group_id,
            item_ids=[*group.item_ids, *added.pop(group.group_id, [])],
            features=list(group.features),
        )
        for group in groups
    ]
    out.extend(
        RundownGroup(group_id=group_id, item_ids=ids) for group_id, ids in added.items() if ids
    )
    return out


def _listing_window(day: date, days: int) -> tuple[date, date]:
    """The days a listing reaches: the edition's own day, and the day it stops before."""
    return day, day + timedelta(days=days)
