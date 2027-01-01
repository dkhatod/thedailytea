"""Loading one paper's sources and their latest fetch run for a composition."""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.edition_sources import Source


class EditionSourceRepo:
    """The source rows a compose reads, scoped to the owner's paper."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def load_sources(self, *, profile_id: uuid.UUID, user_id: uuid.UUID) -> list[Source]:
        rows = await self._session.execute(
            text(
                "SELECT ps.source_id, s.name, s.stated_name, ps.alias, ps.priority, s.tags,"
                " s.plugin_id,"
                " ps.section_key AS desk, ps.treatment, st.next_fetch_at"
                " FROM paper_sources ps JOIN sources s ON s.id = ps.source_id"
                " LEFT JOIN source_state st"
                "   ON st.source_id = ps.source_id AND st.user_id = ps.user_id"
                " WHERE ps.paper_id = :p AND ps.user_id = :u AND s.user_id = :u"
                "   AND s.enabled AND s.removed_at IS NULL AND NOT ps.muted"
                " ORDER BY ps.alias"
            ),
            {"p": profile_id, "u": user_id},
        )
        records = [dict(row) for row in rows.mappings()]
        if not records:
            return []
        runs = await self._session.execute(
            text(
                "SELECT DISTINCT ON (source_id) source_id, status, error_code"
                " FROM source_runs WHERE user_id = :u AND source_id = ANY(:ids)"
                " ORDER BY source_id, started_at DESC, id DESC"
            ),
            {"u": user_id, "ids": [record["source_id"] for record in records]},
        )
        latest = {row["source_id"]: row for row in runs.mappings()}
        return [
            Source(
                source_id=record["source_id"],
                name=record["name"],
                stated_name=record["stated_name"],
                alias=record["alias"],
                priority=record["priority"],
                tags=tuple(record["tags"] or ()),
                plugin_id=record["plugin_id"],
                desk=record["desk"],
                treatment=record["treatment"],
                next_fetch_at=record["next_fetch_at"],
                last_status=(latest.get(record["source_id"]) or {}).get("status"),
                last_error=(latest.get(record["source_id"]) or {}).get("error_code"),
            )
            for record in records
        ]
