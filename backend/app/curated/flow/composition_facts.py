"""Typed facts and style words one composition may print."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import BatchRange, Entry, ItemFacts, Picture
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import FactPath, FormTokenValues, RouteSelection
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style
from app.curated.flow.block_parts import Slots
from app.curated.flow.form_primitives import (
    PAPER_NAME,
    _desk,
    _kicker,
    _label,
    _meta,
    _native,
    _nested,
)


def token_for(style: Style, route: RouteSelection) -> FormTokenValues:
    """The plane token the route names: one style-owned home for composition values."""
    return style.tokens.form.root[route.plane_token]


def floor_of(floors: Mapping[str, int], key: str, narrow: bool, default: int) -> int:
    """The frame's own floor: a phone cell is a value, never a scaled A4."""
    return int(floors.get(f"{key}_phone" if narrow else key, default))


def values_for(
    rows: Sequence[Entry],
    style: Style,
    direction: FormDirection,
    route: RouteSelection,
    total: int,
    *,
    studio: bool = False,
) -> Slots:
    """The words a block may state, resolved from typed facts and style labels."""
    return {
        "label.paper.name": _label(style, PAPER_NAME) or "The Daily Tea",
        "label.also_aired": style.labels.get("label.also_aired", "Also aired"),
        "route.desk": _desk(rows, total, route=route, style=style),
        "route.kicker": _kicker(direction, style, rows) or "",
        "entry.series": title_of(rows[0]),
        "entry.episode": monument_text(rows[0], route),
        "entry.batch": _meta(rows, studio=studio, style=style),
        "entry.nested": _nested(rows, style=style) or "",
        "entry.native": _native(rows) or "",
        "entry.studio": rows[0].studio or "",
        "entry.series_id": rows[0].series_id or rows[0].entry_id,
        "entry.weight": f"{weight_of(rows[0], style):g}",
    }


def weight_of(entry: Entry, style: Style) -> float:
    """A cell's weight from the event its facts state; the style prices the event.
    `batch.count > 1` is a drop, `episode == 1` a premiere and `episode == of` a finale;
    the numbers are the style's rows, so a page shape never carries a multiplier in code.
    """
    event = (
        "drop"
        if entry.batch is not None and entry.batch.count > 1
        else "premiere"
        if entry.episode == 1
        else "finale"
        if entry.of is not None and entry.episode == entry.of
        else ""
    )
    return style.weights.get(event, 1.0)


def title_of(entry: Entry) -> str:
    """The title the reader's own list prints: the source's English, else its romaji."""
    return entry.titles.english or entry.series or ""


def monument_text(entry: Entry, route: RouteSelection) -> str:
    """The route names the monument facet; the row may have no episode."""
    for binding in route.slots:
        if binding.slot != "monument" or binding.facet is None:
            continue
        for measure in entry.measures:
            if measure.code == binding.facet:
                return f"{int(measure.value)}"
    return f"{entry.episode:02d}" if entry.episode is not None else ""


def credit_words(route: RouteSelection, entries: Sequence[Entry], style: Style) -> str:
    label = style.labels.get(route.credit_label or "", "")
    if label:
        studios = ", ".join(dict.fromkeys(e.studio for e in entries if e.studio))
        return label.format(studios=studios)
    from .form_primitives import _credit

    return _credit(style)


def has_aired(entry: Entry, day: date) -> bool:
    """An entry is aired only when its stated instant is at or before the day's open.

    An unstated instant keeps its place: absence is not a future claim. A next-airing
    row always states one, so a coming episode cannot enter the release page.
    """
    at = entry.batch.aired_to if entry.batch is not None else entry.airs_at
    if at is None:
        return True
    morning = datetime.combine(day, time(6, 30), tzinfo=ZoneInfo("Europe/London"))
    return at <= morning


def _cover_rank(picture: Picture) -> tuple[int, int, int]:
    """Measured pixels first, then the stated address's size word."""
    capacity = of(picture).capacity
    return (
        1 if capacity.px_w and capacity.px_h else 0,
        capacity.px_w or 0,
        int("/cover/large/" in (picture.url or "")),
    )


def series_cover(owners: Sequence[ItemFacts], rows: Sequence[Entry]) -> Picture | None:
    """The largest usable cover any item or entry states for this one franchise."""
    candidates: list[Picture] = []
    for item in owners:
        if item.picture is not None and of(item.picture).affordance.refusal is None:
            candidates.append(item.picture)
    for entry in rows:
        if entry.picture is not None and of(entry.picture).affordance.refusal is None:
            candidates.append(entry.picture)
    return max(candidates, key=_cover_rank, default=None)


def _band_of(key: str, rows: Sequence[Entry], owners: Sequence[ItemFacts]) -> Entry:
    """One show, one band: its latest aired episode, range and inherited cover."""
    episodes = sorted(entry.episode for entry in rows if entry.episode is not None)
    latest = max(rows, key=lambda entry: entry.episode or 0)
    aired = sorted(entry.airs_at for entry in rows if entry.airs_at is not None)
    patch: dict[str, object] = {
        "entry_id": key,
        "series_id": key,
        "series": latest.series or next((item.series for item in owners if item.series), None),
    }
    if episodes:
        patch["batch"] = BatchRange(
            first=episodes[0],
            last=episodes[-1],
            count=len(rows),
            aired_from=aired[0] if len(episodes) > 1 else None,
            aired_to=aired[-1] if len(episodes) > 1 else None,
            item_ids=tuple(entry.entry_id for entry in rows),
        )
    cover = series_cover(owners, rows)
    limits = latest.limits
    if cover is not None and (
        latest.picture is None or _cover_rank(cover) > _cover_rank(latest.picture)
    ):
        patch["picture"] = cover
        limits = (
            *limits,
            Reason(
                kind="facts",
                code="picture.inherited",
                params={"from": "series", "series_id": key},
            ),
        )
    elif cover is None and latest.picture is None:
        # No series cover exists anywhere: the band art is the honest hero.
        limits = (
            *limits,
            Reason(kind="facts", code="picture.band_art", params={"from": "banner"}),
        )
    patch["limits"] = limits
    return latest.model_copy(update=patch)


def _programme_row(item: ItemFacts, day: date) -> Entry | None:
    """An episode item that states no entry row still owns its aired instant."""
    if (
        item.kind != "episode"
        or item.episode is None
        or item.when is None
        or datetime.combine(day, time(6, 30), tzinfo=ZoneInfo("Europe/London")) < item.when.at
    ):
        return None
    return Entry(
        entry_id=item.item_id,
        series=item.series,
        series_id=item.series_id,
        episode=item.episode,
        airs_at=item.when.at,
        picture=item.picture,
    )


def items_for(
    editorial: EditorialPlan, facts: Mapping[str, ItemFacts], route: RouteSelection
) -> list[ItemFacts]:
    """The desk's own ordered items, only when the route can represent the whole desk."""
    desk = next((one for one in editorial.desks if one.desk_id == route.desk_id), None)
    if desk is None or not desk.item_ids:
        return []
    items = [facts[item_id] for item_id in dict.fromkeys(desk.item_ids) if item_id in facts]
    if len(items) != len(set(desk.item_ids)) or any(item.shape != route.shape for item in items):
        return []
    return items


def entries_for(
    editorial: EditorialPlan, facts: Mapping[str, ItemFacts], route: RouteSelection
) -> list[Entry]:
    """The day's entries in the rung's own sort order."""
    ids = {feature.item_id for feature in editorial.features}
    ids.update(item for group in editorial.rundown for item in group.item_ids)
    printed = [item for item_id, item in facts.items() if item_id in ids]
    rows = [
        entry
        for item in printed
        if item.shape == route.shape
        for entry in item.entries
        if has_aired(entry, editorial.date)
    ]
    by_series: dict[str, list[Entry]] = {}
    seen = {entry.entry_id for entry in rows}
    seen_episodes = {
        (entry.series_id, entry.episode)
        for entry in rows
        if entry.series_id is not None and entry.episode is not None
    }
    for item in facts.values():
        fallback = _programme_row(item, editorial.date)
        if fallback is None or fallback.entry_id in seen:
            continue
        number = (fallback.series_id, fallback.episode)
        if fallback.series_id is not None and fallback.episode is not None:
            if number in seen_episodes:
                continue
            seen_episodes.add((fallback.series_id, fallback.episode))
        seen.add(fallback.entry_id)
        by_series.setdefault(fallback.series_id or fallback.entry_id, []).append(fallback)
    for entry in rows:
        key = entry.series_id or entry.entry_id
        if not any(one.entry_id == entry.entry_id for one in by_series.get(key, ())):
            by_series.setdefault(key, []).append(entry)
    # One franchise owns one band, whether its episodes arrived as entry rows or
    # as programme items. The typed batch then binds the numeral and the range.
    ordered = {key: index for index, (key, _) in enumerate(route.franchise_bands)}
    bands = []
    for key, group in by_series.items():
        for path in reversed(route.band_sort):
            group.sort(key=lambda entry: sort_key(entry, path))
        bands.append(
            _band_of(
                key,
                group,
                [item for item in facts.values() if item.series_id == key],
            )
        )
    # The editor owns the band order; a sort inside one band only orders its rows.
    bands.sort(key=lambda entry: (ordered.get(entry.series_id or entry.entry_id, len(ordered)),))
    return bands


def sort_key(entry: Entry, path: FactPath) -> tuple[int, str]:
    """Sort by a stated, allowlisted typed value; absence sorts last."""
    value = getattr(entry, path.partition(".")[2], None)
    if value is None:
        return (1, "")
    return (0, value.isoformat() if isinstance(value, (date, datetime)) else str(value))
