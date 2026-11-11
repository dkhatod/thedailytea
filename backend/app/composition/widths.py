"""The reader's width for a block, and the span it resolves to (ADR-0040).

A **width** is the reader's column constraint for one block: Automatic, Narrow,
Half, Wide or Full (design §2, §11). It is a constraint, not a coordinate: the
composer still decides the band and the page.

Two rules keep a reader from making an ugly paper, and both are decided here so
the solver and the walk cannot disagree:

- **A role beats a width.** A lead is never narrow, because a story needs at
  least six columns; an authored rail is never full, because a rail is
  something beside a story. The block prints at the nearest legal width and
  `because` says `role`.
- **A look cannot be bought.** A width below the look's minimum span narrows
  the *width*, not the look's rules: `because` says `too_narrow`.

Resolution is deterministic and tolerant, like `looks.resolve_look`: an unknown
width is Automatic, so a hand-written or older layout still prints.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.composition.looks import LEAD_ROLE, LOOKS, RAIL_ROLES
from app.composition.measure import RAIL_SPAN

#: The reader-facing widths and the column span each asks for.
WIDTH_SPANS: dict[str, int] = {"narrow": 4, "half": 6, "wide": 8, "full": 12}

#: Automatic is the composer's to decide, and the default for every block.
AUTOMATIC = "auto"

WIDTHS = frozenset(WIDTH_SPANS) | {AUTOMATIC}

#: The widest span the page has. A block never needs more than the page.
WIDEST = 12

Because = Literal["role", "too_narrow"]


@dataclass(frozen=True, slots=True)
class WidthResolution:
    """The span a width resolved to, and who moved it.

    `span` is `None` when the reader left the width Automatic: then the
    arrangement decides and the walk prints the span it was given. `width`
    keeps the name the reader chose, so `span` moving away from `WIDTH_SPANS`
    is the adjustment, and `because` says which rule moved it.
    """

    width: str | None
    span: int | None = None
    because: Because | None = None


def resolve_width(width: str | None, *, look: str, style: str | None = None) -> WidthResolution:
    """Turn a reader's width into the columns the block prints at.

    An unknown width is Automatic. A role bound wins over a look bound, so the
    reason names the harder rule.
    """
    if width is None or width == AUTOMATIC or width not in WIDTH_SPANS:
        return WidthResolution(width=None)

    wanted = WIDTH_SPANS[width]
    floor, ceiling, role_bounded = _bounds(look, style)
    span = min(max(wanted, floor), ceiling)
    if span == wanted:
        return WidthResolution(width=width, span=span)
    return WidthResolution(width=width, span=span, because="role" if role_bounded else "too_narrow")


def _bounds(look: str, style: str | None) -> tuple[int, int, bool]:
    """The narrowest and widest span a block may print at, and whether a role set it."""
    entry = LOOKS.get(look)
    floor = entry.min_span if entry is not None else WIDTH_SPANS["narrow"]
    if style in RAIL_ROLES:
        # A rail is beside a story: it keeps its narrow column whatever else.
        return min(floor, RAIL_SPAN), RAIL_SPAN, True
    # A lead's role pins the look, so a width under it is the role's rule. Any
    # other block is bounded by what its look can hold.
    return floor, WIDEST, style == LEAD_ROLE


__all__ = ["AUTOMATIC", "WIDEST", "WIDTHS", "WIDTH_SPANS", "WidthResolution", "resolve_width"]
