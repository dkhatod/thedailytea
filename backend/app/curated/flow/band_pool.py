"""The desk offer set a From More band may draw from."""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.editorial import DeskPlan


def desk_offer_ids(desks: Sequence[DeskPlan], story: str, plan: object = None) -> set[str]:
    """Only the article's own desk may offer a story to its page."""
    found = next((set(desk.item_ids) for desk in desks if story in desk.item_ids), set())
    if not found or plan is None:
        return found
    from .band_rows import plan_more_rows

    desk_ids = {desk.desk_id for desk in desks if story in desk.item_ids}
    routed = getattr(plan, "desk_reasons", {}).get(story)
    if routed is not None and isinstance(routed.params.get("desk"), str):
        desk_ids.add(routed.params["desk"])
    found.update(item for desk, item in plan_more_rows(plan) if desk in desk_ids)
    return found
