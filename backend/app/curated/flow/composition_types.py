"""The one typed scene a named block composition is measured against."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.curated.contracts.facts import Entry
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import RouteSelection
from app.curated.contracts.style import Frame, Style
from app.curated.flow.blocks import Slots
from app.curated.flow.composition_facts import values_for

#: Room the folio needs below the lowest band, in pixels (page kit §2).
FOLIO_ROOM_PX = 26


@dataclass(frozen=True)
class Scene:
    """One composition's facts: the frame, the band and the words it may print."""

    style: Style
    direction: FormDirection
    route: RouteSelection
    frame: Frame
    rows: Sequence[Entry]
    franchise: str
    floors: Mapping[str, int]
    values: Slots
    total: int = 0
    """How many shows the desk's page prints in all, so its head counts the paper."""
    episodes: int = 0
    """How many aired episodes the desk prints in all, for the same head."""
    y_px: int = 0
    height_px: int = 0
    slot: str = "lead"
    right: bool = False


def scene_for(
    style: Style,
    direction: FormDirection,
    route: RouteSelection,
    frame: Frame,
    rows: Sequence[Entry],
    franchise: str,
    floors: Mapping[str, int],
    total: int,
    height: int,
    *,
    episodes: int | None = None,
    y: int = 0,
    slot: str = "lead",
    right: bool = False,
    studio: bool = False,
) -> Scene:
    return Scene(
        style=style,
        direction=direction,
        route=route,
        frame=frame,
        rows=rows,
        franchise=franchise,
        floors=floors,
        values=values_for(rows, style, direction, route, total, studio=studio or right),
        total=total,
        episodes=episodes if episodes is not None else total,
        y_px=y,
        height_px=height,
        slot=slot,
        right=right,
    )
