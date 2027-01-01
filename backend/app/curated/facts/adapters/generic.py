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
- **The kind is the envelope's `type` when the contract carries it.** A type the
  contract does not carry is not guessed at: the item is an article, which `editor`
  prints as a notice or a row (`contracts.common.ItemKind`).

The documented conventions are the ones `docs/plugins.md` Items names —
`payload.summary`, `payload.description`, `payload.image{url,width,height}`,
`payload.place` — plus `payload.location`, which an events plugin already writes.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.curated.contracts.blocks import BodyBlock, Picture
from app.curated.contracts.common import ItemKind
from app.curated.contracts.picture_facts import facts_for
from app.curated.contracts.plugin_facts import DeclaredFacts
from app.curated.facts.adapter_types import Draft, StoredVersion
from app.curated.facts.body import Body, extent
from app.curated.facts.body_summary import summary_of
from app.curated.facts.clean import prose
from app.curated.facts.pictures import lead_picture
from app.curated.facts.shape_facts import declared_procedure
from app.curated.facts.values import mapping, positive, text

#: The envelope types the contract already carries, and the kind each one prints as.
#: A type absent here is not guessed at (`ItemKind` is the closed set the paper draws).
KINDS: Mapping[str, ItemKind] = {
    "article": "article",
    "video": "video",
    "event": "event",
    "album": "album",
    "podcast": "podcast",
    "track": "track",
    "upcoming": "upcoming",
}

#: The kinds whose time is spent listening, so a stated duration in minutes is listening.
LISTENING_KINDS = frozenset({"album", "podcast", "track"})

#: The two shapes a `length_hint` is written in: the documented `{kind, value}` and the
#: `{duration: seconds}` that the earlier composer read (`composition.facets`).
HINT_KINDS = frozenset({"words", "duration"})


def draft(version: StoredVersion) -> Draft:
    """Whatever the envelope states about one item, and nothing it does not."""
    payload = version.payload
    kind = KINDS.get(version.type, "article")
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
        stated_unit="listen" if kind in LISTENING_KINDS else "watch",
    )


def declared_draft(version: StoredVersion, declared: DeclaredFacts) -> Draft:
    """The draft a manifest-declared item states through payload.facts."""
    kind = KINDS.get(version.type, "article")
    prose_block = declared.prose
    summary = prose_block.deck or "" if prose_block is not None else ""
    blocks = [
        BodyBlock(kind="paragraph", text=paragraph)
        for paragraph in (prose_block.body if prose_block is not None else ())
        if paragraph.strip()
    ]
    picture = declared.picture
    lead = (
        Picture(
            kind=picture.kind,
            url=picture.url,
            label=picture.label,
            credit=picture.credit,
            caption=picture.caption,
            credit_label=picture.credit_label,
            facts=facts_for(url=picture.url),
        )
        if picture is not None
        else None
    )
    steps, ingredients, tools, makes, duration_s = (
        declared_procedure(declared.procedure)
        if declared.procedure is not None
        else ([], [], [], None, None)
    )
    hint = length_hint(version.payload)
    return Draft(
        kind=kind,
        body=blocks,
        creator=prose_block.byline if prose_block is not None else None,
        text_extent=extent(Body(blocks=blocks), summary, whole=None),
        summary=summary,
        picture=lead,
        stated_seconds=hint[1] if hint is not None and hint[0] == "duration" else None,
        stated_words=hint[1] if hint is not None and hint[0] == "words" else None,
        stated_reading_minutes=(prose_block.reading_minutes if prose_block is not None else None),
        stated_unit="listen" if kind in LISTENING_KINDS else "watch",
        shape=declared.shape or "story",
        form=declared.form,
        meta=prose_block.meta if prose_block is not None else (),
        credits=prose_block.credits if prose_block is not None else (),
        ordinal=declared.ordinal,
        of=declared.of,
        score=declared.score,
        steps=steps,
        ingredients=ingredients,
        tools=tools,
        makes=makes,
        duration_s=duration_s,
        metrics=list(declared.metrics or ()),
    )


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


def _description(payload: Mapping[str, Any]) -> str:
    """`payload.description`: the same fact as a summary, under the other name."""
    return text(payload.get("description")) or ""


def _place(payload: Mapping[str, Any]) -> str | None:
    """The place the payload names: the generic `place`, else an events plugin's `location`."""
    place = text(payload.get("place")) or text(payload.get("location"))
    return prose(place) if place is not None else None
