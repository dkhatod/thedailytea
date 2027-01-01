"""The edition score: one typed flatplan ledger, from the alcove to the contour.

The score is a record, not a second judge. The editor owns the alcove item, art owns its
treatment and the day's hue, style data declares the turns, and the one judge decides which
paper prints. This module states those facts and the closed vocabularies they use. It never
reads a style, calls a critic or decodes a picture (`docs/composition-engine-decisions.md`).
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from .blocks import Picture
from .common import CuratedModel, Reason
from .facts import DOMINANT_MIN_WIDTH_PX

#: How the alcove item is treated. The art director owns this choice; the editor never does.
type Treatment = Literal["collide", "plate_alone", "typographic_monument"]
type TurnKind = Literal["desk_front", "plate_turn", "quiet_bridge", "quiet_coda"]
type HueUse = Literal["none", "kicker", "rule", "atmosphere"]
type ReadingSource = Literal["predicted", "measured"]

#: The floor for a picture's honest affordance. Below it, type is the art.
ART_CAPACITY_FLOOR = 0.75


def art_capacity(picture: Picture | None) -> float:
    """The honest plate affordance of a picture, from its stated pixels only.

    A picture that cannot be measured earns no more than the floor; an item with no plate
    at all is a typographic monument and scores 1. This is the one formula: the editor
    writes its value into `editor.lead_eligible`, and the Score copies that reason param.
    """
    if picture is None or picture.px_w is None or picture.px_h is None:
        return 1.0
    if picture.missing or picture.px_w <= 0 or picture.px_h <= 0:
        return ART_CAPACITY_FLOOR
    area = picture.px_w * picture.px_h
    reference = DOMINANT_MIN_WIDTH_PX**2
    return min(1.0, max(ART_CAPACITY_FLOOR, area / reference))


class Loudness(CuratedModel):
    """One reading of one block: a desk index before the pour, or a page after it."""

    source: ReadingSource
    at: int
    value: Annotated[float, Field(ge=0, le=1)]
    basis: tuple[str, ...] = ()


class AlcoveRule(CuratedModel):
    """The item the editor's lead chose, with the art facts the choice read."""

    item_id: str
    worth: float
    art_capacity: Annotated[float, Field(ge=0, le=1)]
    treatment: Treatment
    quiet_share: Annotated[float, Field(ge=0, le=1)] | None = None
    reason: Reason


class Turn(CuratedModel):
    """One designed turn between sections, declared by style and described by reason."""

    id: str
    at_desk: str
    kind: TurnKind
    hue_use: HueUse
    delta: Annotated[float, Field(ge=-1, le=1)]
    options: dict[str, str] = Field(default_factory=dict)
    reason: Reason


class ContourReading(CuratedModel):
    """Peaks, repeats and flatness at one resolution, with the cost they make."""

    source: ReadingSource
    loudness: tuple[Loudness, ...] = ()
    peaks: int = 0
    repeats: int = 0
    flatness: float = 0.0
    cost: float = 0.0


class TurnSpec(CuratedModel):
    """A legal turn as style data: the arrangement overlay stays a named map."""

    id: str
    at_desk: str
    kind: TurnKind
    hue_use: HueUse = "none"
    delta: Annotated[float, Field(ge=-1, le=1)] = 0.0
    options: dict[str, str] = Field(default_factory=dict)


class ScoreSpec(CuratedModel):
    """The numbers and turns a style declares. No Python default hides a missing fact."""

    order_hint: tuple[str, ...] = ()
    candidate_cap: Annotated[int, Field(ge=0)] = 0
    peak_budget: Annotated[int, Field(ge=0)] = 2
    peak_threshold: Annotated[float, Field(ge=0, le=1)] = 0.7
    minutes_per_peak: Annotated[int, Field(ge=1)] = 30
    alpha: Annotated[float, Field(ge=0, le=1)] = 0.5
    mass_words: Annotated[int, Field(ge=1)] = 1000
    desk_options: dict[str, tuple[str, ...]] = Field(default_factory=dict)
    turns: tuple[TurnSpec, ...] = ()


class EditionScore(CuratedModel):
    """The one ledger a composed frame carries: choice, prediction, measurement, reasons."""

    desk_order: tuple[str, ...]
    page_sequence: tuple[str, ...] = ()
    alcove: AlcoveRule
    day_hue: Annotated[float, Field(ge=0, le=1)] | None = None
    predicted: ContourReading = Field(default_factory=lambda: ContourReading(source="predicted"))
    measured: ContourReading | None = None
    turns: tuple[Turn, ...] = ()
    reasons: tuple[Reason, ...] = ()
    binding: str = ""
    peak_budget: int = 2
    peak_threshold: Annotated[float, Field(ge=0, le=1)] = 0.7
