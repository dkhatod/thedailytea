"""The current candidate pool read: latest version per item with decoded payloads."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.item_ref import ItemRef
from app.core.itemtime import is_current, parse_event_time
from app.core.paywall import Tally, Verdict, classify, verdict
from app.repositories.edition_pool import PoolCandidate, PoolRead
from app.repositories.item_payload import payload_object

_LOAD_POOL = text(
    "SELECT DISTINCT ON (i.id)"
    " v.id, i.id AS item_id, v.canonical_url, v.published_at,"
    " i.created_at, v.type, v.title, v.url, v.fetched_at,"
    " v.payload, v.payload_brotli, ps.source_id, ps.alias"
    " FROM item_versions v"
    " JOIN items i ON i.id = v.item_id"
    " JOIN paper_sources ps ON ps.source_id = i.source_id AND ps.paper_id = :p"
    " WHERE i.user_id = :u AND ps.user_id = :u AND ps.source_id = ANY(:ids)"
    " ORDER BY i.id, v.revision DESC"
)


async def load_pool(
    session: AsyncSession,
    *,
    profile_id: uuid.UUID,
    user_id: uuid.UUID,
    source_ids: list[uuid.UUID],
    now: datetime,
) -> PoolRead:
    """The current candidate pool: the latest version of each item."""
    if not source_ids:
        return PoolRead([], [], {})
    rows = await session.execute(_LOAD_POOL, {"p": profile_id, "u": user_id, "ids": source_ids})
    pool: list[PoolCandidate] = []
    refused: list[PoolCandidate] = []
    tallies: dict[str, Tally] = {}
    for r in rows.mappings():
        payload = payload_object(r["payload"], r["payload_brotli"])
        event_at = parse_event_time(r["type"], payload)
        if not is_current(r["type"], event_at, now):
            continue
        facts = classify(payload)
        if facts is not None:
            tallies.setdefault(r["alias"], Tally()).add(verdict(facts))
        candidate = PoolCandidate(
            ref=ItemRef(
                item_id=r["item_id"],
                item_version_id=r["id"],
                canonical_url=r["canonical_url"],
                published_at=r["published_at"],
                first_seen_at=r["created_at"],
                source_alias=r["alias"],
                kind=r["type"],
                event_at=event_at,
            ),
            source_id=r["source_id"],
            item_type=r["type"],
            title=r["title"],
            url=r["url"],
            payload=payload,
        )
        if verdict(facts) is not Verdict.PRINTABLE:
            refused.append(candidate)
            continue
        pool.append(candidate)
    counts = {alias: tally.to_json() for alias, tally in tallies.items() if tally}
    return PoolRead(pool, refused, counts)


__all__ = ["load_pool"]
