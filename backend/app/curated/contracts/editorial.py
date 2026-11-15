"""The editorial plan: what the edition prints, in what order, and why.

The editor pass produces this. It knows no pixels (design §7.1). Everything a
composer needs to lay the edition out is here plus the style: the lead, the
features with their mode, the reading order, the pairings, the rundown groups,
the items still to come, and the extent.

The reader's choices are inputs, not facts (§2.10). A favourite is a relation
between a reader and a creator, so it lives here and never on an item.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .common import CuratedModel, Mode, Reason, SchemaVersion

#: The four reader choices (design §6). A change makes a new edition.
Time = Annotated[str, Field(pattern=r"^(short|medium|long)$")]
Lean = Annotated[str, Field(pattern=r"^(catch up|read)$")]
Articles = Annotated[str, Field(pattern=r"^(preview|auto|full)$")]
Medium = Annotated[str, Field(pattern=r"^(screen|print)$")]


class Preset(CuratedModel):
    """The named values of the four reader choices this edition was cut for."""

    time: Time
    lean: Lean
    articles: Articles
    medium: Medium


class Favourites(CuratedModel):
    """What the reader marked. Ids only: the composer may draw the mark, not read it."""

    creator_ids: list[str] = Field(default_factory=list)
    series_ids: list[str] = Field(default_factory=list)


class Inputs(CuratedModel):
    """Everything the reader and the pool contributed, so an edition can be re-cut."""

    preset: Preset
    favourites: Favourites = Field(default_factory=Favourites)
    reader_name: str = Field(min_length=1)
    facts_version: str = Field(
        min_length=1, description="Which facts the editor read, to prove a re-cut is possible."
    )


class Feature(CuratedModel):
    """An item the edition gives room to, with at least one reason."""

    item_id: str = Field(min_length=1)
    mode: Mode
    weight: int = Field(ge=0, description="The selector's score, for ordering only.")
    reasons: list[Reason] = Field(min_length=1)


class Pairing(CuratedModel):
    """Items printed as one line beside the feature they belong to (design §12.7).

    The editor decides a pairing. The composer only places it (§2.10), because a
    paired item leaves the rundown and the rundown's count depends on it.
    """

    feature_id: str = Field(min_length=1)
    heading_kind: Literal["creator", "kind_day"]
    item_ids: list[str] = Field(min_length=1)


class RundownGroup(CuratedModel):
    """One of the paper's sections, in the order the paper prints them.

    A section holds both the features the edition gives room to and the items left over that
    it lists in the rundown. `item_ids` is the rundown's half, in the order the rows print;
    `features` is the other half, which is the one fact the composer needs to say what
    section a page is in (the running head, page kit §2) and whose rundown rows a page that
    falls short may start (§7.4 step 6).
    """

    group_id: str = Field(min_length=1, description="`read`, `watch`, `listen` or `ahead`.")
    item_ids: list[str] = Field(default_factory=list)
    features: list[str] = Field(
        default_factory=list, description="The edition's features in this section, in order."
    )


class Extent(CuratedModel):
    """The edition's own size in minutes, split by how the minutes are spent."""

    read: int = Field(ge=0)
    watch: int = Field(ge=0)
    listen: int = Field(ge=0)


class Counts(CuratedModel):
    """How many items print where. Computed by the editor, never typed by a hand."""

    features: int = Field(ge=0)
    rundown: int = Field(ge=0)


class EditorialPlan(CuratedModel):
    """The top-level model of the editorial plan contract."""

    schema_version: SchemaVersion
    edition_id: str = Field(min_length=1)
    date: date
    label: str = Field(min_length=1, description="The preset's name, printed on the cover.")
    inputs: Inputs
    lead: str = Field(min_length=1)
    features: list[Feature] = Field(min_length=1)
    order: list[str] = Field(
        min_length=1, description="The reading order. The lead is not necessarily first."
    )
    pairings: list[Pairing] = Field(default_factory=list)
    rundown: list[RundownGroup] = Field(default_factory=list)
    coming_up: list[str] = Field(default_factory=list)
    extent: Extent
    counts: Counts

    @model_validator(mode="after")
    def _the_plan_is_one_partition(self) -> Self:
        """One rule: each item is a feature, a pairing line, or a rundown row, once."""
        feature_ids = [f.item_id for f in self.features]
        if len(feature_ids) != len(set(feature_ids)):
            raise ValueError("a feature appears twice")
        if self.lead not in feature_ids:
            raise ValueError("the lead is not one of the features")
        if sorted(self.order) != sorted(feature_ids):
            raise ValueError("the reading order must name every feature once")
        paired = [i for p in self.pairings for i in p.item_ids]
        rows = [i for g in self.rundown for i in g.item_ids]
        placed = feature_ids + paired + rows + self.coming_up
        if len(placed) != len(set(placed)):
            raise ValueError("an item is printed twice")
        for pairing in self.pairings:
            if pairing.feature_id not in feature_ids:
                raise ValueError("a pairing names an item that is not a feature")
        if self.counts.features != len(feature_ids):
            raise ValueError("`counts.features` disagrees with the features")
        if self.counts.rundown != len(rows):
            raise ValueError("`counts.rundown` disagrees with the rundown rows")
        return self
