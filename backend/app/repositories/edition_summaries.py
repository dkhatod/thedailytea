"""Shared, owner-scoped edition summaries and number lookup."""

from __future__ import annotations

import uuid

from sqlalchemy import distinct, func, select
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import edition_cuts, edition_items, editions


def summary_query(profile_id: uuid.UUID, user_id: uuid.UUID):
    item_count = (
        select(func.count(distinct(edition_items.c.item_version_id)))
        .where(edition_items.c.edition_id == editions.c.id)
        .correlate(editions)
        .scalar_subquery()
    )
    cut_count = (
        select(func.count())
        .where(edition_cuts.c.edition_id == editions.c.id)
        .correlate(editions)
        .scalar_subquery()
    )
    return select(
        editions.c.id, editions.c.number, editions.c.composed_at, editions.c.status,
        item_count.label("item_count"), editions.c.cut_window_count, editions.c.cut_seen_count,
        cut_count.label("cut_count"),
    ).where(editions.c.profile_id == profile_id, editions.c.user_id == user_id)


async def edition_by_number(
    session: AsyncSession, *, profile_id: uuid.UUID, user_id: uuid.UUID,
    number: int, neighbour: str | None,
) -> RowMapping | None:
    """An owned summary, or its nearest neighbour by edition number."""
    anchor = editions.alias("anchor")
    anchor_number = (
        select(anchor.c.number)
        .where(
            anchor.c.profile_id == profile_id,
            anchor.c.user_id == user_id,
            anchor.c.number == number,
        )
        .scalar_subquery()
    )
    stmt = summary_query(profile_id, user_id)
    if neighbour == "older":
        stmt = stmt.where(editions.c.number < anchor_number).order_by(editions.c.number.desc())
    elif neighbour == "newer":
        stmt = stmt.where(editions.c.number > anchor_number).order_by(editions.c.number.asc())
    else:
        stmt = stmt.where(editions.c.number == number)
    return (await session.execute(stmt.limit(1))).mappings().first()
