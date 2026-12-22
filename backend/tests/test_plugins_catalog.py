"""`GET /v1/plugins` lists the loaded plugins for the add flow: the setup card
opens on one, so the list carries each plugin's `id`, `name`, `version`, its
`config_schema` and its fetch budget. Marked `slow`: needs
`TEST_DATABASE_URL`, because the list comes from the catalog the worker writes."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx2 as httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.tokens import new_session_token
from app.db import Database
from app.plugins.host import LoadedPlugin
from app.services.plugins import record_loaded_plugins
from tests.fixtures_app import app_client
from tests.support import make_user, sweep_users

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"

#: The readers `_auth` committed, swept once the test ends.
_CREATED: list[uuid.UUID] = []


@pytest.fixture()
async def client(
    database: Database, session: AsyncSession, plugins: dict[str, LoadedPlugin]
) -> AsyncIterator[httpx.AsyncClient]:
    # Local, not `api`: seeds the catalog the worker writes, and clears it after.
    await record_loaded_plugins(session, (p.manifest for p in plugins.values()))
    await session.commit()
    async with app_client(database) as c:
        yield c
    await session.execute(text("DELETE FROM plugins"))
    # `_auth` commits, so the session rollback cannot clear these rows.
    await session.rollback()
    await sweep_users(session, _CREATED)
    _CREATED.clear()
    await session.commit()


async def _auth(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> None:
    raw, digest = new_session_token()
    _CREATED.append(user_id)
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
