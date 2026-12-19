"""The desk plan's own item ids, in its reading order."""

from __future__ import annotations

from app.curated.contracts.editorial import DeskPlan

from .section_types import Built


def desk_item_ids(state: Built, desk: DeskPlan) -> list[str]:
    """Every item the desk owns, in the plan's reading order, once each."""
    order = [*state.plan.order, *desk.item_ids]
    seen: set[str] = set()
    out: list[str] = []
    for item_id in order:
        if item_id in desk.item_ids and item_id not in seen and item_id in state.facts:
            seen.add(item_id)
            out.append(item_id)
    return out
