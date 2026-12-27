"""A Taizen anime record: one work's source-stated art, description and credit.

Taizen is keyed by the AniList id, so the work's series id is the same `anilist:<id>` a
plain AniList item states: a paper that follows both sources does not split one show's bands
in two. The adapter states only what the payload carries: the cover (the larger `cover-xl`
when present) is the lead picture with its stated kind and credit; the body carries the
description and the source-stated picture blocks the plugin mapped to the existing Picture
contract, each with kind, credit and the Taizen illustration label. The studio, native title
and colour travel as facts for the page's credit and accent blocks.

No anime-specific engine line reads this module: it is the one `ADAPTERS` row for the plugin
id, like every other source. It invents no credit, kind or picture size; a payload missing a
field states none.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.curated.contracts.facts import Picture
from app.curated.facts.adapter_types import Draft, StoredVersion
from app.curated.facts.adapters.capabilities import Capabilities
from app.curated.facts.body import cleaned, extent
from app.curated.facts.body_summary import summary_of
from app.curated.facts.entries import MEDIA_PREFIX
from app.curated.facts.pictures import sized
from app.curated.facts.shape_facts import declared
from app.curated.facts.values import positive, text

PLUGIN = "taizen"

CAPABILITIES = Capabilities()

CREDIT = "Data from Taizen"


def draft(version: StoredVersion) -> Draft:
    """One Taizen record as a Draft, with its lead cover and body pictures."""
    payload = version.payload
    title = text(payload.get("title")) or version.title or ""
    picture = _cover(payload)
    body = cleaned(payload.get("body"), lead=picture.url if picture is not None else None)
    summary = summary_of(payload)
    series = title or None
    media_id = _media_id(payload)
    return Draft(
        kind="article",
        native_title=_native_title(payload),
        studio=text(payload.get("studio")),
        shape=declared(payload) or "story",
        source_label=CREDIT,
        creator=series,
        series=series,
        series_id=f"{MEDIA_PREFIX}{media_id}" if media_id is not None else None,
        body=body.blocks,
        body_edits=body.edits,
        body_end=body.ending,
        text_extent=extent(body, summary, whole=None),
        summary=summary,
        picture=picture,
    )


def _cover(payload: Mapping[str, Any]) -> Picture | None:
    """The largest stated cover: `image_extra_large` wins over the card `image`."""
    for key in ("image_extra_large", "image"):
        record = payload.get(key)
        if not isinstance(record, Mapping) or record.get("missing") is True:
            continue
        picture = _picture(record)
        if picture is not None:
            return picture
    return None


def _picture(record: Mapping[str, Any]) -> Picture | None:
    return sized(
        url=text(record.get("url")),
        label=record.get("alt") if isinstance(record.get("alt"), str) else None,
        credit=record.get("credit") if isinstance(record.get("credit"), str) else None,
        kind=record.get("kind"),
    )


def _native_title(payload: Mapping[str, Any]) -> str | None:
    titles = payload.get("titles")
    native = titles.get("native") if isinstance(titles, Mapping) else None
    return native.strip() if isinstance(native, str) and native.strip() else None


def _media_id(payload: Mapping[str, Any]) -> int | None:
    value = payload.get("media_id")
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return positive(value)
