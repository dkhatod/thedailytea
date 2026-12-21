"""The generic adapter's recognized `type@version` pairs and envelope fields."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, get_args

from app.curated.contracts.common import ItemKind
from app.curated.facts.adapter_types import FactsError, StoredVersion
from app.curated.facts.values import integer, mapping, positive, text


@dataclass(frozen=True)
class AcceptedPair:
    """One accepted `type@version` pair and the facts its kind requires."""

    kind: ItemKind
    listening: bool = False
    required: tuple[str, ...] = ()


ACCEPTED: Mapping[tuple[str, int], AcceptedPair] = {
    ("article", 1): AcceptedPair("article"),
    ("video", 1): AcceptedPair("video"),
    ("event", 1): AcceptedPair("event"),
    ("podcast", 1): AcceptedPair("podcast", listening=True),
    ("track", 1): AcceptedPair("track", listening=True),
    ("upcoming", 1): AcceptedPair("upcoming"),
    ("episode", 1): AcceptedPair("episode", required=("series", "series_id", "episode")),
    ("album", 1): AcceptedPair("album", listening=True, required=("tracks",)),
}

CONTRACT_KINDS: frozenset[str] = frozenset(get_args(ItemKind.__value__))

HINT_KINDS = frozenset({"words", "duration"})


def pair_of(version: StoredVersion) -> AcceptedPair:
    pair = ACCEPTED.get((version.type, version.schema_version))
    if pair is not None:
        return pair
    if version.type in CONTRACT_KINDS:
        raise FactsError(
            f"item {version.item_id} states an unsupported pair"
            f" {version.type}@{version.schema_version}",
            facets=("schema_version",),
        )
    return AcceptedPair("article")


def episode_fields(
    version: StoredVersion, payload: Mapping[str, Any]
) -> tuple[str, str, int, int | None, int | None]:
    series = text(payload.get("series"))
    series_id = text(payload.get("series_id"))
    episode = positive(payload.get("episode"))
    missing = tuple(
        facet
        for facet, value in (
            ("series", series),
            ("series_id", series_id),
            ("episode", episode),
        )
        if value is None
    )
    if missing or series is None or series_id is None or episode is None:
        raise FactsError(
            f"item {version.item_id} states no {', '.join(missing)} for episode",
            facets=missing,
        )
    stated_of = positive(payload.get("of"))
    of = stated_of if stated_of is not None and stated_of >= episode else None
    stated_watched = integer(payload.get("watched"))
    watched = (
        stated_watched
        if stated_watched is not None
        and stated_watched >= 0
        and (of is None or stated_watched <= of)
        else None
    )
    return series, series_id, episode, of, watched


def track_fields(version: StoredVersion, payload: Mapping[str, Any]) -> list[str]:
    raw = payload.get("tracks")
    tracks = (
        [entry for entry in raw if isinstance(entry, str) and entry.strip()]
        if isinstance(raw, (list, tuple))
        else []
    )
    if not tracks:
        raise FactsError(f"item {version.item_id} states no tracks for album", facets=("tracks",))
    return tracks


def length_hint(payload: Mapping[str, Any]) -> tuple[str, int] | None:
    """`payload.length_hint` as `(kind, value)`, or `None` when it states no length.

    The documented shape is `{kind: "words" | "duration", value: number}`; a plugin
    that writes the earlier `{duration: seconds}` is read too, because both name the
    same fact. A value of the wrong type is no value at all, never a guess.
    """
    hint = mapping(payload.get("length_hint"))
    kind = text(hint.get("kind"))
    if kind in HINT_KINDS:
        value = positive(hint.get("value"))
        return (kind, value) if value is not None else None
    seconds = positive(hint.get("duration"))
    return ("duration", seconds) if seconds is not None else None
