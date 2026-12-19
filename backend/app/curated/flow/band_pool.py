"""The desk offer set a From More band may draw from."""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.editorial import DeskPlan


def desk_offer_ids(desks: Sequence[DeskPlan], story: str) -> set[str]:
    """Only the article's own desk may offer a story to its page."""
    return next((set(desk.item_ids) for desk in desks if story in desk.item_ids), set())
