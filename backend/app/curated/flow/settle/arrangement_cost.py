"""What an arrangement costs: the empty space one edition leaves, in `flow.js`'s money.

The search keeps the cheapest arrangement of a day (`book.compose`), so the money is its own
module: a step of the scale costs, each page costs, every page more than a line short costs the
square of its slack, and an end panel past a screenful costs the square of its excess. The weights
are the style's where it states them. Moving the model out of `book.py` is what let the book stay
under its size budget when the folio pass joined it (NX1).
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, Style

#: The weights of the edition's cost, until the style states them (§7.5 step 3, flow.js's own).
SCALE_WEIGHT_PX = 1500.0
PAGE_WEIGHT_PX = 200.0
SLACK_DIVISOR = 10.0
PANEL_FREE_PX = 560.0
PANEL_DIVISOR = 10.0


def _cost(plan: PagePlan, step: float, style: Style, frame: Frame) -> float:
    """How much empty space an edition at one scale leaves, in `flow.js`'s own money.

    A step of the scale costs, each page costs, every page that falls more than a line short
    costs the square of its slack, and an end panel that needs more than a screenful costs the
    square of its excess. The weights are the style's where it states them.
    """
    weights = _weights(style)
    body = [page for page in plan.pages if page.role == "body"]
    cost = abs(step) * weights["scale"] + len(body) * weights["page"]
    for page in body:
        if page.slack_px > frame.line_px:
            cost += page.slack_px**2 / weights["slack"]
    room = _panel_room(plan)
    if room > weights["panel_free"]:
        cost += (room - weights["panel_free"]) ** 2 / weights["panel"]
    return cost


def _weights(style: Style) -> dict[str, float]:
    """The cost's weights: the step-3 move's parameters where the style states them."""
    params: Mapping[str, object] = {}
    for move in style.fit.moves:
        if move.step == 3:
            params = move.params
            break
    return {
        "scale": float(params.get("scale_cost_px", SCALE_WEIGHT_PX)),  # type: ignore[arg-type]
        "page": float(params.get("page_cost_px", PAGE_WEIGHT_PX)),  # type: ignore[arg-type]
        "slack": float(params.get("slack_cost_div", SLACK_DIVISOR)),  # type: ignore[arg-type]
        "panel_free": float(params.get("panel_free_px", PANEL_FREE_PX)),  # type: ignore[arg-type]
        "panel": float(params.get("panel_cost_div", PANEL_DIVISOR)),  # type: ignore[arg-type]
    }


def _panel_room(plan: PagePlan) -> int:
    """The room the end panel took, off the page's fit record (0 when it took none)."""
    for page in reversed(plan.pages):
        for record in page.fit:
            if record.code.startswith("fit.end_panel"):
                return int(record.params["room_px"])
    return 0


#: The key the page map gives the rundown, which the contents names but no item owns.
RUNDOWN = "_rundown"

#: The section a page of the rundown reports, which is how the contents finds it.
RUNDOWN_SECTION = "rundown"
