"""What every preview test needs: the app, the clock, and a paper with three items.

One home for what the preview modules share — the database and the client that talks to it, the
layout the surface is asked to draw, and the papers a reader owns, legacy and curated. The tests
themselves live in `test_edition_preview.py` (the page a preview draws),
`test_edition_preview_curated.py` (a curated paper's answer) and
`test_edition_preview_writes_nothing.py` (the rows a preview must not write).
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.db import Database
from app.main import create_app
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import app_settings

NOW = datetime.now(UTC)
COOKIE = "tdt_session"

LAYOUT = {
    "schema": 3,
    "name": "Front page",
    "sections": [
        {
            "key": "front",
            "title": "Front Page",
            "pages": 1,
            "feed": {},
            "window": "7d",
            "blocks": [
                {"key": "lead", "style": "lead", "max": 1},
                {"key": "rail", "style": "brief", "max": 2},
            ],
        }
    ],
}


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    db = Database(app_settings())
    try:
        yield db
    finally:
        await db.dispose()


@pytest.fixture()
async def client(database: Database, session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(app_settings())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await app.state.engine.dispose()
    await session.execute(
        text("DELETE FROM users WHERE username LIKE 't%' AND username ~ '^t[0-9a-f]{12}$'")
    )
    await session.commit()


async def auth_cookie(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> None:
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)


async def paper(
    session: AsyncSession, user_id: uuid.UUID, *, layout: dict | None = None
) -> uuid.UUID:
    profile = await seed_profile(session, user_id=user_id, layout=layout)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias="alpha"
    )
    for index in range(3):
        await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"a{index}",
            title=f"Alpha {index}",
            url=f"https://a.example/{index}",
            published_at=NOW - timedelta(hours=index + 1),
            payload={"body": [{"kind": "paragraph", "text": "Sample copy."}]},
        )
    await session.commit()
    return profile


def feed_payload(title: str) -> dict[str, object]:
    """A feed entry the `rss` facts adapter reads: a body, a summary and a maker."""
    return {
        "title": title,
        "summary": f"{title}: the harbour board met.",
        "author": "Ana Ruiz",
        "published_at": NOW.isoformat(),
        "body": [
            {"kind": "paragraph", "text": f"{title}: the harbour board met on Tuesday."},
            {"kind": "paragraph", "text": "Tickets stay the same. " * 40},
        ],
    }


async def curated_paper(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    titles: tuple[str, ...] = ("Harbour", "Ferry"),
    ago: timedelta = timedelta(0),
) -> uuid.UUID:
    """A curated paper whose one `rss` source holds one entry per title.

    `ago` ages every entry at once, so a test can seed a paper the engine treats as
    carry-over (inside the 7-day window, older than today).
    """
    profile = await seed_profile(session, user_id=user_id, composer="curated")
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    # The curated engine reads facts through a plugin adapter; `seed_source` names a
    # test plugin, so the two values the engine needs are set here.
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source_id}
    )
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias="alpha"
    )
    for index, title in enumerate(titles):
        await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"entry-{index}",
            title=title,
            url=f"https://example.test/{index}",
            published_at=NOW - ago - timedelta(minutes=index),
            payload=feed_payload(title),
        )
    await session.commit()
    return profile
