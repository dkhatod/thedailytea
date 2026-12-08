"""Group a day's aired episodes into release bands (ADR-0088 amendment 25).

One franchise prints one band. The editor reads typed `series_id`, `episode`,
`when` and stated PARENT relations; it never reads a title string to decide identity.
Only episodes inside the edition's window join: the plugin's `NEW_EPISODE_DAYS`
bound, also applied here so an old stored episode cannot reopen a band.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import BatchRange, BatchSubline, Entry, ItemFacts
from app.curated.contracts.release_batches import ReleaseRules
from app.curated.facts.franchise import canonical_id

#: The plugin's aired window (`plugins/anilist/anilist/__init__.py:45`), counted
#: inclusively through the edition day: day-6 … day.
WINDOW_DAYS = 7

#: The hour the reader's morning paper is made, in the reader's own clock. One home for
#: the cut every reader of "aired by the morning" uses (editor signals, form direction).
MORNING = time(6, 30)
MORNING_ZONE = ZoneInfo("Europe/London")


def morning(day: date) -> datetime:
    """The instant the edition is made on `day`: the reader's 06:30."""
    return datetime.combine(day, MORNING, tzinfo=MORNING_ZONE)


def aired_by(item: ItemFacts, day: date) -> bool:
    """Whether this episode aired by the edition's morning.

    An episode is itself the aired fact (it states its own instant), so this reads the
    item's `when` and never an entry: an entry built from a source's *next* airing is
    future-dated by definition (`facts/adapters/anilist.py`).
    """
    return item.kind == "episode" and item.when is not None and item.when.at <= morning(day)


def dropped_together(count: int, window: timedelta | None, *, rules: ReleaseRules) -> bool:
    """Whether a band is a binge drop by the style's count and window, never a numeral."""
    hours = 0.0 if window is None else max(0.0, window.total_seconds() / 3600)
    return count >= rules.min_count and hours <= rules.max_hours


def _window(day: date, days: int = WINDOW_DAYS) -> tuple[date, date]:
    return day - timedelta(days=days - 1), day


def group_batches(
    items: list[ItemFacts] | tuple[ItemFacts, ...],
    *,
    day: date,
    window_days: int | None = WINDOW_DAYS,
) -> tuple[Entry, ...]:
    """One entry per franchise, in source order, with its stated episode range.

    `window_days` is the release window a band's own numbering is built from. It is
    stated (`None`) by the paper's printed band, which groups what aired since the last
    edition: every episode it prints already passed the morning cut, so no window can
    hide one of them. A caller that groups a source's whole backlog keeps the default.
    """
    start = None if window_days is None else _window(day, window_days)[0]
    groups: dict[str, list[ItemFacts]] = {}
    excluded: dict[str, list[Reason]] = {}
    for item in items:
        if item.kind != "episode" or not item.series_id or item.episode is None:
            continue
        franchise = canonical_id(item.series_id, item.relations) or item.series_id
        at = item.when.at.date() if item.when is not None else None
        # The floor is the window a caller states; the ceiling is always the edition's
        # own day. One granularity for both: a band is a day's release, and whether a
        # printed episode aired by the morning is `aired_by`, decided where it prints.
        inside = at is not None and at <= day and (start is None or start <= at)
        if not inside:
            excluded.setdefault(franchise, []).append(
                Reason(
                    kind="limit",
                    code="batch.outside_window",
                    params={"item": item.item_id, "date": at.isoformat() if at else "none"},
                )
            )
            continue
        groups.setdefault(franchise, []).append(item)

    bands: list[Entry] = []
    for franchise, members in groups.items():
        parents = [item for item in members if item.series_id == franchise]
        main = sorted(parents or members, key=lambda item: (item.episode or 0, item.item_id))
        first = min(item.episode or 0 for item in main)
        last = max(item.episode or 0 for item in main)
        sublines = tuple(
            BatchSubline(
                series_id=series_id,
                title=next(
                    (
                        item.series
                        for item in sorted(
                            (one for one in members if one.series_id == series_id),
                            key=lambda one: (one.episode or 0, one.item_id),
                        )
                        if item.series is not None
                    ),
                    None,
                ),
                episode=max(item.episode or 0 for item in members if item.series_id == series_id),
            )
            for series_id in sorted(
                {
                    item.series_id
                    for item in members
                    if item.series_id and item.series_id != franchise
                }
            )
        )
        instants = sorted(item.when.at for item in members if item.when is not None)
        newest = main[-1]
        limits = [
            *excluded.get(franchise, ()),
            *(
                Reason(
                    kind="limit",
                    code="batch.franchise_subline",
                    params={"series_id": sub.series_id, "episode": sub.episode},
                )
                for sub in sublines
            ),
        ]
        bands.append(
            Entry(
                entry_id=franchise,
                series=newest.series,
                series_id=franchise,
                episode=last,
                of=next((item.of for item in reversed(main) if item.of is not None), None),
                picture=next(
                    (item.picture for item in reversed(main) if item.picture is not None), None
                ),
                relations=newest.relations,
                batch=BatchRange(
                    first=first,
                    last=last,
                    count=len(members),
                    aired_from=instants[0] if instants else None,
                    aired_to=instants[-1] if instants else None,
                    item_ids=tuple(item.item_id for item in members),
                    sublines=sublines,
                    limits=tuple(limits),
                ),
            )
        )
    return tuple(bands)
