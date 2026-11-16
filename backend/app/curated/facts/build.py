"""The one entry point: one stored item version in, one `ItemFacts` out.

The shared rules live here, and only here, because every source is measured by
them:

1. **The title** is the source's own, with its HTML entities decoded, less a
   trailing segment that repeats a name the record states (the outlet, the maker,
   the series) and less trailing hashtags; each removal is a `TitleEdit`
   (`facts.titles`).
2. **The creator** is a name plus an id derived from the source and the name.
3. **The outlet** is the source's name, never the maker's.
4. **The length** is the source's stated number when it states one, else minutes
   counted from the body words, else absent (`facts.words`).
5. **The deck** is the source's summary when the body does not already print it.
6. **The date** is the instant the source published, and nothing else.

Every text the paper prints is decoded first, and the body loses the feed's own
link labels with each drop recorded (`facts.clean`).

An adapter answers everything a payload alone can answer (`facts.adapters`).
"""

from __future__ import annotations

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.facts import BodyEdit, Creator, ItemFacts, Length, When

from .adapters import ADAPTERS
from .body import deck
from .clean import decode
from .titles import creator_id, trim_title
from .types import Draft, FactsError, StoredVersion
from .values import text
from .words import reading_minutes, stated_minutes


def build_facts(version: StoredVersion) -> ItemFacts:
    """The facts of one stored item version, or `FactsError` if they cannot be stated."""
    adapter = ADAPTERS.get(version.plugin_id)
    if adapter is None:
        known = ", ".join(sorted(ADAPTERS))
        raise FactsError(f"no adapter for plugin `{version.plugin_id}`; known: {known}")
    draft = adapter(version)
    title = text(version.title) or text(version.payload.get("title"))
    if title is None:
        raise FactsError(f"item {version.item_id} states no title")
    title = decode(title)
    maker = draft.creator or version.outlet
    if maker is None:
        raise FactsError(f"item {version.item_id} states no maker and its source no name")
    trimmed, edits = trim_title(
        title, outlet=version.outlet, creator=draft.creator, series=draft.series
    )
    return ItemFacts(
        schema_version=SCHEMA_VERSION,
        item_id=version.item_id,
        version_id=version.version_id,
        source_id=version.source_id,
        kind=draft.kind,
        title=trimmed,
        title_edits=list(edits),
        body_edits=[BodyEdit(kind="chrome", text=label) for label in draft.body_edits],
        creator=Creator(creator_id=creator_id(version.source_id, maker), name=maker),
        outlet=version.outlet,
        deck=deck(draft.summary, draft.body),
        when=_when(version),
        language=draft.language,
        text_extent=draft.text_extent,
        url=version.url or text(version.payload.get("url")),
        series=draft.series,
        series_id=draft.series_id,
        episode=draft.episode,
        of=draft.of,
        length=_length(draft),
        body=draft.body,
        picture=draft.picture,
    )


def _when(version: StoredVersion) -> When | None:
    """The instant the source published the item, as a published moment."""
    if version.published_at is None:
        return None
    return When(at=version.published_at, kind="published")


def _length(draft: Draft) -> Length | None:
    """A stated length, or minutes counted from the body, or none at all.

    Only an article is measured in reading minutes. A video's description is not
    something a reader sits down to read, and an episode notice states no runtime
    at all (AniList's own `duration` is not in the payload), so neither invents
    one.
    """
    stated = stated_minutes(draft.stated_seconds)
    if stated is not None:
        return Length(value=stated, unit=draft.stated_unit, source="stated")
    if draft.kind != "article":
        return None
    counted = reading_minutes(sum(block.words or 0 for block in draft.body))
    if counted is None:
        return None
    return Length(value=counted, unit="read", source="counted")
