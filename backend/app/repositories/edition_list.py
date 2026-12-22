"""One page of the editions list, newest first (keyset cursor)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import RowMapping, distinct, func, literal, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import edition_cuts, edition_items, editions


class EditionListReadRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for_profile(
        self,
        *,
        profile_id: uuid.UUID,
        user_id: uuid.UUID,
        limit: int,
        cursor: tuple[datetime, uuid.UUID] | None,
    ) -> list[RowMapping]:
        """One page of the editions list, newest first (keyset cursor)."""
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
        stmt = (
            select(
                editions.c.id,
                editions.c.number,
                editions.c.local_date,
                editions.c.composed_at,
                literal("ready").label("status"),
                item_count.label("item_count"),
                editions.c.cut_window_count,
                editions.c.cut_seen_count,
                cut_count.label("cut_count"),
            )
            .where(
                editions.c.paper_id == profile_id,
                editions.c.user_id == user_id,
            )
            .order_by(editions.c.composed_at.desc(), editions.c.id.desc())
            .limit(limit)
        )
        if cursor is not None:
            composed_at, last_id = cursor
            stmt = stmt.where(
                tuple_(editions.c.composed_at, editions.c.id) < tuple_(composed_at, last_id)
            )
        return list((await self._session.execute(stmt)).mappings())
