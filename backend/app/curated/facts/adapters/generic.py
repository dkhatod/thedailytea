"""An item from a plugin nobody wrote an adapter for: what the envelope states.

Plan §8.0 "Many kinds of data" (owner, 16 November 2026): the engine must not need a
change for each new kind — a marketplace find, a package delivery, a local event. So a
plugin with no adapter of its own is read from the **item envelope** (`docs/plugins.md`
§3: title, url, published time, `payload.summary`, `payload.image`, `length_hint`).
Something always prints: a rundown row, or a notice at worst.

Two rules, and the rest is the builder's:

- **No body.** The adapter states a title, a time, a summary, a place and a picture.
  It states no body, because no source text for one was read: the paper prints the
  row, never a story it does not have (`text_extent`, `contracts.facts`).
- **The recognized pair is `type@version`, and the contract's kinds carry facts.**
  A recognized episode or album states the facts its contract requires, or is refused
  with the missing facet. A type the contract does not carry is not guessed at: the
  item is an article (`contracts.common.ItemKind`).

The documented conventions are the ones `docs/drawing-vocabulary.md` §4.2
names — `payload.summary`, `payload.description`, `payload.image{url,width,height}`,
`payload.place` — plus `payload.location`, which an events plugin already writes.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.curated.facts.adapter_types import Draft, StoredVersion
from app.curated.facts.body import Body, extent
from app.curated.facts.body_summary import summary_of
from app.curated.facts.clean import prose
from app.curated.facts.pictures import lead_picture
from app.curated.facts.values import text

from .generic_pairs import episode_fields, length_hint, pair_of, track_fields


def draft(version: StoredVersion) -> Draft:
    """Whatever the envelope states about one item, and nothing it does not."""
    payload = version.payload
    pair = pair_of(version)
    kind = pair.kind
    series = series_id = episode = of = watched = None
    tracks: list[str] = []
    if kind == "episode":
        series, series_id, episode, of, watched = episode_fields(version, payload)
    if kind == "album":
        tracks = track_fields(version, payload)
    summary = summary_of(payload) or _description(payload)
    picture = lead_picture(payload)
    hint = length_hint(payload)
    return Draft(
        kind=kind,
        text_extent=extent(Body(blocks=[]), summary, whole=None),
        summary=summary,
        place=_place(payload),
        picture=picture,
        stated_seconds=hint[1] if hint is not None and hint[0] == "duration" else None,
        stated_words=hint[1] if hint is not None and hint[0] == "words" else None,
        stated_unit="listen" if pair.listening else "watch",
        series=series,
        series_id=series_id,
        episode=episode,
        of=of,
        watched=watched,
        tracks=tracks,
    )


def _description(payload: Mapping[str, Any]) -> str:
    """`payload.description`: the same fact as a summary, under the other name."""
    return text(payload.get("description")) or ""


def _place(payload: Mapping[str, Any]) -> str | None:
    """The place the payload names: the generic `place`, else an events plugin's `location`."""
    place = text(payload.get("place")) or text(payload.get("location"))
    return prose(place) if place is not None else None
