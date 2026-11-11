"""What every preview test needs: the app, the clock, and a paper with three items.

One home for what two modules share — the database and the client that talks to it, the layout
the surface is asked to draw, and the paper a reader owns. The tests themselves live in
`test_edition_preview.py` (the page a preview draws) and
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


async def auth_cookie(
    client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID
) -> None:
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


