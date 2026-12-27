"""What the editor is handed, and the memory it is handed with.

The editor is pure: a pool of facts, the reader's four choices, the favourites and
a history, in; one `EditorialPlan` out. The database read stays in a service
(plan §2.8), and the history is an in-memory type now: storing it is a later step
(design §7.3 asks for the record, not the table).
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

from app.curated.contracts.common import Mode, Reason
from app.curated.contracts.desk_records import DeskRecord
from app.curated.contracts.editorial import Favourites, Preset
from app.curated.contracts.facts import ItemFacts

from .constants import DEFAULT_PRESET, PRESETS


class EditError(ValueError):
    """This pool cannot make the edition the reader asked for: it says which and refuses."""


class PreviewPresetRefused(EditError):
    """A schema-5 input asked for the retired preview form."""

    code = "limit.preset.preview"


@dataclass(frozen=True)
class Printed:
    """One part of a series the paper has printed, and the day it printed it."""

    episode: int
    date: date


@dataclass(frozen=True)
class History:
    """What earlier editions did, by id only. No content, ever (design §7.3).

    `featured` is the day each item was given room, `opened` the items the reader
    opened from an edition, `series_printed` the last part of a series the paper
    printed, and `source_cadence` the days between a source's items as measured
    from what it has published. A field that is empty is a fact the paper does not
    have: it never guesses one (design §3, no invented text).
    """

    #: The items an earlier edition gave room, by id. A mapping and a plain collection of ids are
    #: both accepted: nothing in the engine reads the day, only whether the id was featured.
    featured: Collection[str] = field(default_factory=dict)
    opened: frozenset[str] = frozenset()
    series_printed: Mapping[str, Printed] = field(default_factory=dict)
    source_cadence: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Edition:
    """One cut of one day: the pool, the reader's choices, and what came before."""

    edition_id: str
    date: date
    pool: Sequence[ItemFacts]
    reader_name: str
    facts_version: str
    preset: Preset = field(default_factory=lambda: PRESETS[DEFAULT_PRESET])
    favourites: Favourites = field(default_factory=Favourites)
    history: History = field(default_factory=History)
    #: The day's own movement word. A preset is a reader setting, so its name never
    #: becomes the day's label (design §13, D132); empty when the day states no movement.
    label: str = ""
    source_desks: Mapping[str, str | None] | None = None
    #: A desk's room in the reader's words: `less`, `usual` or `more` (design §14.4).
    #: An omitted desk prints at its usual weight.
    desk_rooms: Mapping[str, str] = field(default_factory=dict)
    #: Desks the reader left out, and the position they gave the others (ADR-0138).
    desk_hidden: frozenset[str] = frozenset()
    desk_order: Mapping[str, int] = field(default_factory=dict)
    desk_reader: tuple[DeskRecord, ...] = ()
    source_treatment: Mapping[str, str | None] = field(default_factory=dict)
    capped_sources: Mapping[str, tuple[str, int]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Accept the contract's shapes as plain values, so a caller need not build models."""
        if isinstance(self.favourites, Mapping):
            object.__setattr__(self, "favourites", Favourites.model_validate(self.favourites))


@dataclass(frozen=True)
class Placement:
    """One feature: the item, its mode, its clamped and net scores, and its reasons.

    This is the selector's whole output (design §7.3). The reading order, the
    pairings and the rundown read only this, so a decision model that returns it
    can replace the points system without touching anything else.
    """

    item: ItemFacts
    mode: Mode
    weight: int
    reasons: tuple[Reason, ...]
    #: The unclamped score. A penalty may put it below zero while `weight` stays a valid
    #: contract value; the pooled desk loop compares offers by this number (a10 §6d).
    net_weight: int
