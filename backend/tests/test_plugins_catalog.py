"""`GET /v1/plugins` lists the loaded plugins for the add flow: the setup card
opens on one, so the list carries each plugin's `id`, `name`, `version`, its
`config_schema` and its fetch budget. Marked `slow`: needs
`TEST_DATABASE_URL`, because the list comes from the catalog the worker writes."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.tokens import new_session_token
from app.db import Database
from app.main import create_app
from app.plugins.host import LoadedPlugin
from app.services.plugins import record_loaded_plugins
from tests.support import app_settings, make_user

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    db = Database(app_settings())
    try:
        yield db
    finally:
        await db.dispose()


@pytest.fixture()
async def client(
    database: Database, session: AsyncSession, plugins: dict[str, LoadedPlugin]
) -> AsyncIterator[httpx.AsyncClient]:
    # The catalog the worker writes at start-up, so the API can list it.
    await record_loaded_plugins(session, (p.manifest for p in plugins.values()))
    await session.commit()
    app = create_app(app_settings())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await app.state.engine.dispose()
    await session.execute(text("DELETE FROM plugins"))
    await session.execute(
        text("DELETE FROM users WHERE username LIKE 't%' AND username ~ '^t[0-9a-f]{12}$'")
    )
    await session.commit()


async def _auth(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> None:
    raw, digest = new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)


async def test_the_loaded_plugins_are_listed_with_their_schemas(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _auth(client, session, await make_user(session))
    body = await client.get("/v1/plugins")
    assert body.status_code == 200, body.text
    rows = body.json()
    ids = [row["id"] for row in rows]
    assert "all_events" in ids
    all_events = next(row for row in rows if row["id"] == "all_events")
    assert all_events["name"].startswith("AllEvents")
    assert all_events["timeout_s"] == 180
    assert all_events["config_schema"]["properties"]["city"]["type"] == "string"


async def test_an_empty_catalog_lists_nothing(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await session.execute(text("DELETE FROM plugins"))
    await session.commit()
    await _auth(client, session, await make_user(session))
    body = await client.get("/v1/plugins")
    assert body.status_code == 200, body.text
    assert body.json() == []
