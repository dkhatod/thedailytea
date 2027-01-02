"""One typed view of an item, shared by the measure step and the page.

A music, video, podcast or calendar item cannot print as a grid of covers, a
compact list or an agenda while every layer reads a different set of fields.
So an item gets **facets**: a small frozen record of the strings and numbers a
look draws (ADR-0093; `docs/composition-engine.md`).

Three rules live here, and nothing else restates them:

- **Views, not text.** Every string is a stored field or a substring of one.
  The composer adds no sentence, no prefix and no summary text. A renderer may
  draw a fixed separator ("·") between two facets; that is all.
- **Pure.** One function per item type, a table, and no I/O. No database, no
  network, no clock. `itemtime.py` still owns the time axis; facets read it.
- **Tolerant on read.** A drifted payload (a list where a string belongs, a
  naive timestamp) yields `None` for that facet and never raises: the same rule
  `itemtime.py` follows, so a bad item cannot break a compose.

The generic adapter reads the documented plugin conventions (`subtitle`,
`image{url,width,height}`, `place`, `badge`, `length_hint.duration`,
`docs/plugins.md` §3), so a dropped-in plugin gets every look for free.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal

from app.core.itemtime import event_time_key, parse_event_time
from app.curated.contracts import kind_policy

WhenKind = Literal["published", "starts", "airs"]

# Aspect used when a picture carries no size: 16:9 reads as video, 1:1 as cover
# art, 2:3 as a poster. A type absent here is 16:9.
DEFAULT_ASPECT: Mapping[str, tuple[int, int]] = {
    row.kind: row.facets.aspect for row in kind_policy.rows() if row.facets.aspect is not None
}
WIDE_ASPECT = (16, 9)


@dataclass(frozen=True, slots=True)
class Art:
    """A picture and the box it reserves. The box never depends on its size."""

    url: str
    aspect: tuple[int, int] = WIDE_ASPECT


@dataclass(frozen=True, slots=True)
class Facets:
    """What a look can draw: one item, no text the item did not carry."""

    title: str
    subtitle: str | None = None
    art: Art | None = None
    when: datetime | None = None
    when_kind: WhenKind = "published"
    duration_s: int | None = None
    place: str | None = None
    badge: str | None = None
    summary: str | None = None


def _text(value: object) -> str | None:
    """A stored string, trimmed; anything else is `None`."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None


def _count(value: object) -> int | None:
    """A stored positive integer; `True` is not a number here."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        return None
    return value


def _art(value: object, item_type: str) -> Art | None:
    """`payload.image` as a picture, with the box its own size declares."""
    if not isinstance(value, Mapping):
        return None
    url = _text(value.get("url"))
    if url is None:
        return None
    wide = _count(value.get("width"))
    tall = _count(value.get("height"))
    aspect = (wide, tall) if wide and tall else (kind_policy.aspect_for(item_type) or WIDE_ASPECT)
    return Art(url=url, aspect=aspect)


def _published(payload: Mapping[str, object]) -> datetime | None:
    """`payload.published_at`, when it is a timezone-aware instant."""
    raw = payload.get("published_at")
    if not isinstance(raw, str) or not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def _when(item_type: str, payload: Mapping[str, object]) -> tuple[datetime | None, WhenKind]:
    """The item's time, through the one module that owns which key it is.

    A type with a declared time axis (`itemtime.EVENT_TIME_KEYS`) reports that
    kind; every other type reports a publication. Facets never parse a second
    time key of their own.
    """
    if event_time_key(item_type) is not None:
        return parse_event_time(item_type, payload), "starts"
    return _published(payload), "published"


def _duration(payload: Mapping[str, object]) -> int | None:
    """`length_hint.duration` in seconds, the plugin convention."""
    hint = payload.get("length_hint")
    return _count(hint.get("duration")) if isinstance(hint, Mapping) else None


def _badge(payload: Mapping[str, object]) -> str | None:
    return _text(payload.get("badge"))


def _article(title: str | None, item_type: str, payload: Mapping[str, object]) -> Facets:
    when, when_kind = _when("article", payload)
    tags = payload.get("tags")
    longform = isinstance(tags, list) and "longform" in tags
    return Facets(
        title=title or "",
        subtitle=_text(payload.get("byline")) or _text(payload.get("author")),
        art=_art(payload.get("image"), item_type),
        when=when,
        when_kind=when_kind,
        # A label the design fixes (§4.2), printed only when the item says so.
        badge="Long read" if longform else None,
        summary=_text(payload.get("summary")),
    )


def _event(title: str | None, item_type: str, payload: Mapping[str, object]) -> Facets:
    when, when_kind = _when("event", payload)
    return Facets(
        title=title or "",
        art=_art(payload.get("image"), item_type),
        when=when,
        when_kind=when_kind,
        place=_text(payload.get("location")),
    )


def _video(title: str | None, item_type: str, payload: Mapping[str, object]) -> Facets:
    when, when_kind = _when("video", payload)
    return Facets(
        title=title or "",
        subtitle=_text(payload.get("channel")),
        art=_art(payload.get("image") or payload.get("thumbnail"), item_type),
        when=when,
        when_kind=when_kind,
        duration_s=_duration(payload),
    )


def _audio(title: str | None, item_type: str, payload: Mapping[str, object]) -> Facets:
    when, when_kind = _when("audio", payload)
    return Facets(
        title=title or "",
        subtitle=_text(payload.get("show")),
        art=_art(payload.get("image"), item_type),
        when=when,
        when_kind=when_kind,
        duration_s=_duration(payload),
        badge=_badge(payload),
    )


def _release(title: str | None, item_type: str, payload: Mapping[str, object]) -> Facets:
    when, when_kind = _when("release", payload)
    return Facets(
        title=title or "",
        subtitle=_text(payload.get("repository")),
        when=when,
        when_kind=when_kind,
        badge=_text(payload.get("version")) or _badge(payload),
    )


def _status(title: str | None, item_type: str, payload: Mapping[str, object]) -> Facets:
    when, when_kind = _when("status_event", payload)
    return Facets(
        title=title or "",
        subtitle=_text(payload.get("service")),
        when=when,
        when_kind=when_kind,
        badge=_text(payload.get("status")) or _badge(payload),
    )


def _generic(title: str | None, item_type: str, payload: Mapping[str, object]) -> Facets:
    when, when_kind = _when(item_type, payload)
    return Facets(
        title=title or "",
        subtitle=_text(payload.get("subtitle")),
        art=_art(payload.get("image"), item_type),
        when=when,
        when_kind=when_kind,
        duration_s=_duration(payload),
        place=_text(payload.get("place")),
        badge=_badge(payload),
        summary=_text(payload.get("summary")),
    )


# why: apply the requested row kind's aspect when the picture states no size · docs/plugins.md
_FACET_ADAPTERS: Mapping[str, Callable[[str | None, str, Mapping[str, object]], Facets]] = {
    "article": _article,
    "event": _event,
    "video": _video,
    "audio": _audio,
    "release": _release,
    "status_event": _status,
}


def facets_of(
    item_type: str,
    title: str | None,
    payload: Mapping[str, object],
    *,
    published_at: datetime | None = None,
) -> Facets:
    """The one view of one item. No I/O, no clock, and never an exception.

    `published_at` is the envelope's own time (the `item_versions` column),
    which the read API has and the payload need not. It can complete a missing
    *publication* time; it never supplies a start, so an event without
    `starts_at` stays undated instead of printing its fetch time as a start.
    """
    adapter = kind_policy.rule_for(item_type).facets.adapter
    facets = (
        _generic(title, item_type, payload)
        if adapter == "generic"
        else _FACET_ADAPTERS[adapter](title, item_type, payload)
    )
    if facets.when is None and facets.when_kind == "published" and published_at is not None:
        return replace(facets, when=published_at)
    return facets


def frozen_facets(facets: Facets) -> dict[str, object]:
    """The record as it is frozen on a placement (ADR-0093; `docs/data-model.md`).

    Snake case, the same names the read API sends, so one mapper on the page
    can read a frozen edition and a derived one. The time is an ISO string, the
    art box a two-number array: JSON the edition table can hold.
    """
    return {
        "title": facets.title,
        "subtitle": facets.subtitle,
        "art": ({"url": facets.art.url, "aspect": list(facets.art.aspect)} if facets.art else None),
        "when": facets.when.isoformat() if facets.when is not None else None,
        "when_kind": facets.when_kind,
        "duration_s": facets.duration_s,
        "place": facets.place,
        "badge": facets.badge,
        "summary": facets.summary,
    }


__all__ = [
    "DEFAULT_ASPECT",
    "Art",
    "Facets",
    "WhenKind",
    "facets_of",
    "frozen_facets",
]
