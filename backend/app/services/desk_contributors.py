"""Attribute printed marks to their actual sections, not the editor's proposals."""

import uuid
from collections.abc import Iterable, Mapping
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.flow.plan_assemble import desk_of_group


def placed_items(plans: Iterable[Mapping[str, Any]]) -> dict[str, set[str]]:
    """Return item IDs on each desk's pages, across all frames of one edition.

    A shared page has no single desk; a desk-named group is then the evidence.
    Unattributed marks are not guessed. The caller intersects with printed items.
    """
    out: dict[str, set[str]] = {}
    for plan in plans:
        for page in plan.get("pages", []):
            for mark in page.get("primitives", []):
                item = mark.get("item_id")
                desk = desk_of_group(mark.get("group_id") or "") or page.get("desk")
                if item and desk:
                    out.setdefault(desk, set()).add(item)
    return out


async def latest_contributors(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID
) -> dict[str, list[str]]:
    """Names of sources with attributable printed marks, across the latest edition's frames."""
    from app.repositories.desk_contributors import DeskContributorsRepo

    plans, names = await DeskContributorsRepo(session, user_id=user_id).latest(profile_id)
    return {
        desk: sorted({names[item] for item in items if item in names}, key=str.casefold)
        for desk, items in placed_items(plans).items()
    }
