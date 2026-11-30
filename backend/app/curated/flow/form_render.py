"""Draw one selected form from its route, its marks and the facts it names.

The editor owns the route, the franchise bands and the art direction; this module
owns only the handoff to geometry. `Primitive.type` stays closed and the reader
still draws only what the plan states (ADR-0088 amendment 15 §2).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import Entry, ItemFacts
from app.curated.contracts.form_route import FactPath, RouteSelection
from app.curated.contracts.page_plan import PagePlan, PrimitiveRef
from app.curated.contracts.style import Style

from .form_compose import selected_recipe
from .form_geometry import render_pages
from .form_marks import compile_form_marks, validate_form_marks


def will_render_form(
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
    *,
    drawer: str | None = None,
) -> bool:
    """Whether this day's route still uses the legacy whole-paper drawer.

    A route with a recipe contributes page sources inside composition. It must not
    reach this overwrite: More and the colophon were counted before it ran.
    """
    if selected_recipe(editorial, style, facts, drawer=drawer) is not None:
        return False
    route = editorial.art.route
    if route is None or not any(
        form.route_id == route.route_id for form in editorial.art.forms
    ):
        return False
    if not any(frame.frame_id == frame_id for frame in style.frames):
        return False
    return bool(_entries(route, editorial, facts))


def render_form(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    *,
    drawer: str | None = None,
) -> PagePlan:
    """Replace the routed department's pages with the form the editor selected.

    A day without a route keeps the paper untouched. A routed day keeps the plan's
    palette, provenance and contract; only the pages the route owns are redrawn.
    """
    if not will_render_form(editorial, facts, style, plan.frame_id, drawer=drawer):
        return plan
    route = editorial.art.route
    if route is None:  # pragma: no cover - `will_render_form` just proved otherwise
        return plan
    direction = next(
        form for form in editorial.art.forms if form.route_id == route.route_id
    )
    frame = next(f for f in style.frames if f.frame_id == plan.frame_id)
    entries = _entries(route, editorial, facts)
    if frame is None or not entries:
        return plan
    pages = render_pages(plan, frame, route, direction, entries, style)
    marked = []
    for page in pages:
        primitives = compile_form_marks(
            direction, page.primitives, facts, ground=plan.palette.paper
        )
        validate_form_marks(primitives)
        marked.append(page.model_copy(update={"primitives": primitives}))
    return plan.model_copy(
        update={
            "pages": marked,
            "reading_order": [
                PrimitiveRef(page_n=page.n, index=index)
                for page in marked
                for index in range(len(page.primitives))
            ],
        }
    )


def _entries(
    route: RouteSelection, editorial: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> list[Entry]:
    """The day's stated entries, in the rung's own sort order."""
    ids = {feature.item_id for feature in editorial.features}
    ids.update(item for group in editorial.rundown for item in group.item_ids)
    rows = [
        entry
        for item_id, item in facts.items()
        if item_id in ids and item.shape == route.shape
        for entry in item.entries
    ]
    for path in reversed(route.band_sort):
        rows.sort(key=lambda entry: _sort_key(entry, path))
    return rows


def _sort_key(entry: Entry, path: FactPath) -> tuple[int, str]:
    """Sort by a stated, allowlisted typed value; absence sorts last, never first."""
    value = getattr(entry, path.partition(".")[2], None)
    if value is None:
        return (1, "")
    return (0, value.isoformat() if isinstance(value, (date, datetime)) else str(value))
