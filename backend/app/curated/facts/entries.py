"""The stated band: AniList's `next[]` rows as typed entries.

A row is still a row when one of its numbers cannot be read: it keeps the facts
that were stated and carries a `limit` for the fact that was not. Nothing here
reads a zone — an air instant travels as the UTC instant the source stated, and
the compose path freezes the reader's zone once for the edition.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import (
    BatchRange,
    Entry,
    EntryRelation,
    EntryStudio,
    EntryTitles,
)

from .pictures import lead_picture, sized
from .values import text

MEDIA_PREFIX = "anilist:"
ROW_PREFIX = "anilist:row:"

_UNREADABLE = "facts.entry_value_unreadable"
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def build_entries(payload: Mapping[str, Any]) -> tuple[Entry, ...]:
    """The payload's `next[]` rows, in source order, with stable ids and no duplicates."""
    rows = payload.get("next")
    if not isinstance(rows, list):
        coming = payload.get("nextAiringEpisode") or payload.get("next_airing_episode")
        following = _positive(coming.get("episode")) if isinstance(coming, dict) else None
        rows = (
            [
                {
                    "media_id": payload.get("media_id"),
                    "episode": following - 1,
                    "title": payload.get("title"),
                    "series": payload.get("title"),
                    "image": payload.get("image"),
                    "banner": payload.get("banner_image"),
                    "color": payload.get("color"),
                    "from_next_airing": following,
                }
            ]
            if following and following > 1 and payload.get("media_id")
            else []
        )
    kept: list[Entry] = []
    seen: set[str] = set()
    for position, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            continue
        entry = _entry(row, position)
        if entry.entry_id in seen:
            continue
        seen.add(entry.entry_id)
        kept.append(entry)
    return tuple(kept)


def _entry(row: Mapping[str, Any], position: int) -> Entry:
    media_id = _positive(row.get("media_id"))
    stated_episode = row.get("episode")
    episode = _positive(stated_episode)
    of = _positive(row.get("of"))
    airs_at = _instant(row.get("airs_at"))
    series_id = f"{MEDIA_PREFIX}{media_id}" if media_id is not None else None
    entry_id = series_id or f"{ROW_PREFIX}{position}"
    # A stated but unreadable number still names its row; two bad rows for one
    # series must not collapse into one entry.
    suffix = str(episode) if episode is not None else text(stated_episode)
    if suffix is not None and suffix.strip():
        entry_id = f"{entry_id}:{suffix.strip()}"
    limits = tuple(
        Reason(
            kind="limit",
            code=_UNREADABLE,
            params={"entry_id": entry_id, "field": field},
        )
        for field, stated, read in (
            ("episode", row.get("episode"), episode),
            ("of", row.get("of"), of),
            ("airs_at", row.get("airs_at"), airs_at),
        )
        if stated is not None and read is None
    )
    stated_banner = row.get("banner")
    raw_banner = stated_banner if isinstance(stated_banner, str) else row.get("banner_image")
    banner = (
        sized(url=raw_banner)
        if isinstance(raw_banner, str)
        else lead_picture({"image": raw_banner})
    )
    raw_titles = row.get("titles")
    titles = raw_titles if isinstance(raw_titles, dict) else {}
    entry = Entry(
        entry_id=entry_id,
        series=text(row.get("series")),
        series_id=series_id,
        episode=episode,
        of=of,
        airs_at=airs_at,
        picture=lead_picture({"image": row.get("image")}),
        banner=banner,
        colour=_colour(row.get("cover_color") or row.get("color")),
        studio=text(row.get("studio")),
        titles=EntryTitles(
            english=text(titles.get("english")),
            romaji=text(titles.get("romaji")),
            native=text(titles.get("native")),
        ),
        relations=relations_of(row.get("relations")),
        studios=_studios(row.get("studios")),
        limits=limits,
    )
    following = row.get("from_next_airing")
    if following is not None and episode is not None:
        entry = entry.model_copy(
            update={
                "batch": BatchRange(
                    first=episode,
                    last=episode,
                    count=1,
                    item_ids=(entry_id,),
                    limits=(
                        Reason(
                            kind="editor",
                            code="batch.from_next_airing",
                            params={"next": following, "episode": episode},
                        ),
                    ),
                )
            }
        )
    return entry


def _positive(value: object) -> int | None:
    """A positive number the source stated, whether an int or a digit string."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str) and value.strip().isdigit():
        number = int(value.strip())
        return number if number > 0 else None
    return None


def _instant(value: object) -> datetime | None:
    """The UTC instant an ISO string states, or absence when it states none."""
    raw = text(value)
    if raw is None:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(UTC)


def _colour(value: object) -> str | None:
    raw = text(value)
    if raw is None or _HEX.fullmatch(raw.strip()) is None:
        return None
    return raw.strip().lower()


def relations_of(value: object) -> tuple[EntryRelation, ...]:
    kept: list[EntryRelation] = []
    for edge in value if isinstance(value, list) else []:
        if not isinstance(edge, dict):
            continue
        media_id = _positive(edge.get("media_id"))
        relation_type = text(edge.get("relation_type"))
        if media_id is None or relation_type is None:
            continue
        kept.append(
            EntryRelation(
                relation_type=relation_type.strip(),
                media_id=media_id,
                title=text(edge.get("title")),
            )
        )
    return tuple(kept)


def _studios(value: object) -> tuple[EntryStudio, ...]:
    kept: list[EntryStudio] = []
    seen: set[int] = set()
    for node in value if isinstance(value, list) else []:
        if not isinstance(node, dict):
            continue
        studio_id = _positive(node.get("id"))
        name = text(node.get("name"))
        if studio_id is None or name is None or studio_id in seen:
            continue
        seen.add(studio_id)
        kept.append(
            EntryStudio(
                studio_id=studio_id,
                name=name.strip(),
                animation=node.get("isAnimationStudio") is True,
            )
        )
    return tuple(kept)
