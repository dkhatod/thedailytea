"""Shared fixtures for the curated compose database tests."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.compose import ComposeService
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source

NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)


def payload(title: str) -> dict[str, object]:
    """A feed entry the `rss` facts adapter reads: a body, a summary and a maker."""
    return {
        "title": title,
        "summary": f"{title}: the harbour board met.",
        "author": "Ana Ruiz",
        "published_at": "2026-11-13T07:00:00+00:00",
        "body": [
            {"kind": "paragraph", "text": f"{title}: the harbour board met on Tuesday."},
            {"kind": "paragraph", "text": "Tickets stay the same. " * 40},
        ],
    }


async def paper(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    items: int = 3,
) -> uuid.UUID:
    """A paper whose one source holds `items` feed entries."""
    profile_id = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source_id}
    )
    await link_source(
        session, user_id=user_id, profile_id=profile_id, source_id=source_id, alias="alpha"
    )
    for index in range(items):
        title = f"Harbour note {index + 1}"
        await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"entry-{index + 1}",
            title=title,
            url=f"https://example.test/entry-{index + 1}",
            published_at=NOW,
            payload=payload(title),
        )
    await session.flush()
    return profile_id


async def compose(session: AsyncSession, profile_id: uuid.UUID) -> uuid.UUID:
    """One compose inside the test's transaction: the caller owns the commit, as in the worker."""
    return await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")


async def rows(session: AsyncSession, query: str, **params: object) -> list[dict]:
    result = await session.execute(text(query), params)
    return [dict(record) for record in result.mappings().all()]
