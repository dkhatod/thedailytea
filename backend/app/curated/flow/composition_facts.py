"""Typed facts and style words one composition may print."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import BatchRange, Entry, ItemFacts
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import FactPath, FormTokenValues, RouteSelection
from app.curated.contracts.style import Style
from app.curated.flow.blocks import Slots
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
        "entry.series": rows[0].series or "",
        "entry.episode": monument_text(rows[0], route),
        "entry.batch": _meta(rows, studio=studio, style=style),
        "entry.nested": _nested(rows, style=style) or "",
        "entry.native": _native(rows) or "",
    }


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

    return _credit(entries) if entries else "Art: AniList covers and banners"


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


def _route_band_entries(
    route: RouteSelection, facts: Mapping[str, ItemFacts], day: date
) -> list[Entry]:
    """Bands the editor grouped from aired episodes, in the route's own order."""
    out = []
    for key, _ in route.franchise_bands:
        owners = [item for item in facts.values() if item.series_id == key]
        rows = [entry for item in owners for entry in item.entries if has_aired(entry, day)]
        if not rows:
            rows = [
                Entry(
                    entry_id=item.item_id,
                    series=item.series,
                    series_id=key,
                    episode=item.episode,
                    airs_at=item.when.at if item.when else None,
                    picture=item.picture,
                )
                for item in owners
                if item.kind == "episode"
                and item.episode is not None
                and item.when is not None
                and datetime.combine(day, time(6, 30), tzinfo=ZoneInfo("Europe/London"))
                >= item.when.at
            ]
        if rows:
            episodes = sorted(entry.episode for entry in rows if entry.episode is not None)
            latest = max(rows, key=lambda entry: entry.episode or 0)
            out.append(
                latest.model_copy(
                    update={
                        "entry_id": key,
                        "series_id": key,
                        "series": latest.series
                        or next(
                            (item.series for item in facts.values() if item.series_id == key), None
                        ),
                        "batch": BatchRange(
                            first=episodes[0],
                            last=episodes[-1],
                            count=len(rows),
                            item_ids=tuple(entry.entry_id for entry in rows),
                        ),
                    }
                )
            )
    return out


def entries_for(
    editorial: EditorialPlan, facts: Mapping[str, ItemFacts], route: RouteSelection
) -> list[Entry]:
    """The day's entries in the rung's own sort order."""
    ids = {feature.item_id for feature in editorial.features}
    ids.update(item for group in editorial.rundown for item in group.item_ids)
    rows = [
        entry
        for item_id, item in facts.items()
        if item_id in ids and item.shape == route.shape
        for entry in item.entries
    ]
    rows = [entry for entry in rows if has_aired(entry, editorial.date)]
    stated_series = {entry.series_id for entry in rows}
    rows.extend(
        band
        for band in _route_band_entries(route, facts, editorial.date)
        if band.series_id not in stated_series
    )
    for path in reversed(route.band_sort):
        rows.sort(key=lambda entry: sort_key(entry, path))
    return rows


def sort_key(entry: Entry, path: FactPath) -> tuple[int, str]:
    """Sort by a stated, allowlisted typed value; absence sorts last."""
    value = getattr(entry, path.partition(".")[2], None)
    if value is None:
        return (1, "")
    return (0, value.isoformat() if isinstance(value, (date, datetime)) else str(value))
