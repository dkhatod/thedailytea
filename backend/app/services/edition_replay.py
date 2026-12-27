"""Pure render/recipe replay receipts for one reader's stored edition."""

from __future__ import annotations

import uuid
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.composition_identity import ReplayReceipt
from app.services.edition_replay_recipe import recipe_receipt
from app.services.replay_receipt import render_receipt


async def replay_edition(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
    level: Literal["render", "recipe"] = "render",
) -> ReplayReceipt | None:
    """One owner-scoped read-only replay receipt, or None for an unknown/foreign edition."""
    if level == "render":
        return await render_receipt(session, user_id=user_id, edition_id=edition_id)
    return await recipe_receipt(session, user_id=user_id, edition_id=edition_id)


__all__ = ["replay_edition"]
