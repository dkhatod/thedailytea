"""The type cover's Inside plate: one honest picture, pointing into the paper.

A cover with no lead still carries a picture — but it is the paper's own, not a
decoration. The chosen still must paint, be large enough, and print on a later page
the plate can name. The plate never claims that file: the later page still prints it.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, can_dominate
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..block_parts import Part
from ..desk_format import has_still
from ..column_items import src_key
from .page_build import render


@dataclass(frozen=True)
class Inside:
    """The picture the cover names, and the reason it was chosen."""

    item: ItemFacts
    page: int
    reason: Reason

    @property
    def item_id(self) -> str:
        return self.item.item_id


def choose(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    pages: Mapping[str, int],
) -> Inside | None:
    """The best printable still with a real page, or None on a pictureless day."""
    lead = facts.get(plan.lead) if plan.lead is not None else None
    lead_src = src_key(lead.picture.url) if lead is not None and lead.picture is not None else ""
    candidates: list[tuple[float, int, str, ItemFacts, int]] = []
    for item_id, page in pages.items():
        if item_id.startswith("_") or page <= 1:
            continue
        item = facts.get(item_id)
        if item is None or item.picture is None or not has_still(item):
            continue
        if not can_dominate(item.picture) or src_key(item.picture.url) == lead_src:
            continue
        picture = item.picture
        capacity = of(picture).capacity
        ink = capacity.ink if capacity.ink is not None else 0.0
        edge = capacity.edge if capacity.edge is not None else 0.0
        candidates.append((round(ink + edge, 3), -page, item_id, item, page))
    if not candidates:
        return None
    score, _negative_page, item_id, item, page = max(candidates, key=lambda row: row[:3])
    return Inside(
        item=item,
        page=page,
        reason=Reason(
            kind="layout",
            code="cover.inside",
            params={"item": item_id, "page": page, "ink_edge": score},
        ),
    )


def plate(
    style: Style,
    inside: Inside,
    plan: EditorialPlan,
    cuts: Mapping[str, Cut],
    frame: Frame,
) -> list[Part]:
    """Draw the plate and its honest pointer: desk when known, always a page."""
    desk = next(
        (one.name for one in plan.desks if inside.item_id in one.item_ids),
        style.labels.get("inside.elsewhere", "Elsewhere in the paper"),
    )
    return render(
        style,
        "cover-inside-plate",
        {
            "inside.title": inside.item.title,
            "inside.desk": desk,
            "inside.page": str(inside.page),
        },
        frame.content_px,
        cuts,
        item=inside.item,
        type_scale=frame.type_scale,
    )
