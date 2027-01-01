"""What an adapter is handed, and what it hands back.

The builder is pure: the database read happens in a service, which fills
`StoredVersion` from one immutable row (`item_versions` +
`items.source_id` + `sources.plugin_id/name`). Nothing here knows a connection,
a session or a request — that is what makes every rule below testable with a
hand-made payload, and what keeps `app.curated.facts` importing only the
contracts (plan §2.8).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import (
    BodyBlock,
    BodyEditKind,
    Entry,
    EntryRelation,
    ItemKind,
    LengthUnit,
    Picture,
    TextExtent,
    When,
)
from app.curated.contracts.form_names import Form
from app.curated.contracts.shapes import (
    Coverage,
    Ingredient,
    Makes,
    Metric,
    Score,
    Shape,
    Step,
)


class FactsError(ValueError):
    """A version cannot become facts: it names what is missing and refuses."""


@dataclass(frozen=True)
class StoredVersion:
    """One stored item version, and the source facts that sit beside it.

    `payload` is the plugin's own JSON, unread by the contract. `outlet` is the
    source's name as the owner gave it, which is the publication the page
    prints — a plugin that stores the publisher's own name (a feed's channel
    title, an archive's publication) should fill it from there instead.
    """

    item_id: str
    version_id: str
    source_id: str
    plugin_id: str
    type: str
    payload: Mapping[str, Any]
    title: str | None = None
    url: str | None = None
    published_at: datetime | None = None
    outlet: str | None = None
    stated_name: str | None = None
    behaviours: frozenset[str] = field(default_factory=frozenset)
    facts_contract: str | None = None
    facts_capabilities: tuple[str, ...] = ()


@dataclass(frozen=True)
class Draft:
    """What one source states about one item, before the shared rules apply.

    An adapter answers only the questions its own payload can answer. The
    builder adds what every source is measured on: the version it came from,
    the creator id, the title trims, the counted minutes, the deck.
    """

    kind: ItemKind
    body: list[BodyBlock] = field(default_factory=list)
    body_edits: tuple[tuple[BodyEditKind, str], ...] = ()
    #: Where the page's discussion closed the body, when it did (`facts.discussion`).
    body_end: Reason | None = None
    creator: str | None = None
    language: str | None = None
    text_extent: TextExtent = "none"
    summary: str = ""
    series: str | None = None
    series_id: str | None = None
    #: The title the work states in its own script (AniList `title.native`), when stated.
    native_title: str | None = None
    #: The studio the source names as the work's main one (AniList `studios(isMain: true)`).
    studio: str | None = None
    episode: int | None = None
    of: int | None = None
    watched: int | None = None
    stated_seconds: int | None = None
    stated_words: int | None = None
    stated_reading_minutes: int | None = None
    stated_unit: LengthUnit = "watch"
    picture: Picture | None = None
    entries: tuple[Entry, ...] = ()
    relations: tuple[EntryRelation, ...] = ()
    when: When | None = None
    place: str | None = None
    shape: Shape = "story"
    form: Form | None = None
    meta: tuple[str, ...] = ()
    credits: tuple[str, ...] = ()
    ordinal: int | None = None
    score: Score | None = None
    steps: list[Step] = field(default_factory=list)
    ingredients: list[Ingredient] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    makes: Makes | None = None
    duration_s: int | None = None
    metrics: list[Metric] = field(default_factory=list)
    source_label: str | None = None
    #: The words the source states for what the item is about (ADR-0134 §1.2). The shared
    #: builder also promotes these from the envelope, so an adapter states them only when its
    #: own payload spells them differently.
    topics: tuple[str, ...] = ()
    #: How many newsrooms state one story, and the source's own order (ADR-0134 §1.4).
    coverage: Coverage | None = None
