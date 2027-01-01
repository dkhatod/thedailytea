"""The internal result of one page shape: what printed, what refused, what was accepted."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.curated.contracts.block_language import Primitive as StylePrimitive
from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Primitive


@dataclass(frozen=True)
class Row:
    """One solved row: the region, its box, and the room it took."""

    region: StylePrimitive
    x_px: int
    y_px: int
    w_px: int
    h_px: int


@dataclass(frozen=True)
class ShapeResult:
    """A shape's plan primitives, the list rows it could not place, and its reasons."""

    primitives: list[Primitive] = field(default_factory=list)
    unplaced: int = 0
    findings: tuple[Reason, ...] = ()
    rows: tuple[Row, ...] = ()
    """The solved rows, so a design-time read-out (the shape sheet) prints what was placed."""
    refused: Reason | None = None
    """`fit.shape_refused` when the measured shape does not fit its box, and nothing prints.

    A shape that does not fit is refused BEFORE it is drawn: the page falls to its route's
    next rung that does fit, and the reason states the box, the room and what needed it.
    A shape that printed past the page and a reason afterwards would be a page that lies.
    """
    accepted: tuple[str, ...] = ()
    """The item ids whose cells emitted valid required material, in emitted order."""
    coverage_refused: Reason | None = None
    """A required cell the shape could not represent; the replacement must not proceed."""
