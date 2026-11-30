"""Group a day's aired episodes into release bands (ADR-0088 amendment 25).

One franchise prints one band. The editor reads typed `series_id`, `episode`,
`when` and stated PARENT relations; it never reads a title string to decide identity.
Only episodes inside the edition's window join: the plugin's `NEW_EPISODE_DAYS`
bound, also applied here so an old stored episode cannot reopen a band.
"""

from __future__ import annotations

from datetime import date, timedelta

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import BatchRange, BatchSubline, Entry, ItemFacts
from app.curated.contracts.release_batches import ReleaseRules
from app.curated.facts.franchise import canonical_id

#: The plugin's aired window (`plugins/anilist/anilist/__init__.py:45`), counted
#: inclusively through the edition day: day-6 … day.
WINDOW_DAYS = 7


def dropped_together(count: int, window: timedelta | None, *, rules: ReleaseRules) -> bool:
    """Whether a band is a binge drop by the style's count and window, never a numeral."""
    hours = 0.0 if window is None else max(0.0, window.total_seconds() / 3600)
    return count >= rules.min_count and hours <= rules.max_hours


def _window(day: date) -> tuple[date, date]:
    return day - timedelta(days=WINDOW_DAYS - 1), day


def group_batches(
    items: list[ItemFacts] | tuple[ItemFacts, ...], *, day: date
) -> tuple[Entry, ...]:
    """One entry per franchise, in source order, with its stated episode range."""
    start, end = _window(day)
    groups: dict[str, list[ItemFacts]] = {}
    excluded: dict[str, list[Reason]] = {}
    for item in items:
        if item.kind != "episode" or not item.series_id or item.episode is None:
            continue
        franchise = canonical_id(item.series_id, item.relations) or item.series_id
        at = item.when.at.date() if item.when is not None else None
        if at is None or not start <= at <= end:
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
