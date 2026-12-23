"""Fill page-end holes and commit the band transfers they make from More."""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .band_rows import without_transfers
from .pages import page_end


def _refresh_left(plan: EditorialPlan, composed: PagePlan) -> PagePlan:
    left = {key: number for key, number in plan.ledger.numbers.items() if key.endswith(".left")}
    if not left:
        return composed
    pages = []
    for page in composed.pages:
        primitives = []
        for primitive in page.primitives:
            if any(number.key.endswith(".left") for number in primitive.numbers):
                numbers = [left.get(number.key, number) for number in primitive.numbers]
                primitive = primitive.model_copy(update={"numbers": numbers})
            primitives.append(primitive)
        pages.append(page.model_copy(update={"primitives": primitives}))
    return composed.model_copy(update={"pages": pages})


def filled(
    plan: EditorialPlan,
    display: EditorialPlan,
    composed: PagePlan,
    style: Style,
    facts: Mapping[str, ItemFacts],
    tables: Mapping[str, Cut],
    frame: Frame,
    words: page_end.MoreWords | None,
) -> tuple[EditorialPlan, EditorialPlan, PagePlan]:
    """The page-end fill and the source More rows its accepted transfers displace."""
    before = len(composed.findings)
    composed = page_end.fill_last_page(
        composed, display, style, facts, tables, type_scale=frame.type_scale, words=words
    )
    transferred = {
        str(reason.params.get("item"))
        for reason in composed.findings[before:]
        if reason.code == "once.moved" and reason.params.get("item")
    }
    if transferred:
        plan = without_transfers(plan, transferred)
        display = without_transfers(display, transferred)
        composed = _refresh_left(plan, composed)
    return plan, display, composed
