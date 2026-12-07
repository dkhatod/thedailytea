"""Read one paper's latest printed items and final frame plans."""

import uuid
from typing import Any

from sqlalchemy import text

from app.repositories.base import BaseRepository


class DeskContributorsRepo(BaseRepository):
    async def latest(self, profile_id: uuid.UUID) -> tuple[list[dict[str, Any]], dict[str, str]]:
        params = {"u": self.user_id, "p": profile_id}
        edition = await self.session.scalar(
            text(
                "SELECT id FROM editions WHERE user_id = :u AND profile_id = :p "
                "ORDER BY number DESC LIMIT 1"
            ),
            params,
        )
        if edition is None:
            return [], {}
        params["e"] = edition
        plans = await self.session.scalars(
            text("SELECT page_plan FROM edition_page_plans WHERE user_id = :u AND edition_id = :e"),
            params,
        )
        rows = await self.session.execute(
            text(
                "SELECT i.id::text AS item_id, s.name AS source_name "
                "FROM edition_items ei JOIN item_versions v ON v.id = ei.item_version_id "
                "AND v.user_id = :u "
                "JOIN items i ON i.id = v.item_id AND i.user_id = :u "
                "JOIN sources s ON s.id = i.source_id AND s.user_id = :u "
                "WHERE ei.user_id = :u AND ei.edition_id = :e"
            ),
            params,
        )
        return list(plans), {row["item_id"]: row["source_name"] for row in rows.mappings()}
