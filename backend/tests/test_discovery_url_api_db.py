"""Malformed discovery URLs return typed 422 invalid_discovery_url from the route."""

from __future__ import annotations

import datetime as dt
import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.fixtures_app import app_with_client
from tests.support import make_user

pytestmark = pytest.mark.slow

DISCOVER = "/v1/sources/discover"


async def reader(client: httpx.AsyncClient, session: AsyncSession) -> uuid.UUID:
    user_id = await make_user(session)
    raw, digest = __import__(
        "app.core.auth.tokens", fromlist=["new_session_token"]
    ).new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": dt.datetime.now(dt.UTC) + dt.timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set("tdt_session", raw)
    return user_id


async def test_discovery_rejects_malformed_urls_with_typed_422(database) -> None:
    async with app_with_client(database) as (_app, client):
        session = database.session_factory()
        async with session:
            await reader(client, session)
            for url in ("https://[::1", "https://site.test:bad/"):
                response = await client.post(DISCOVER, json={"url": url})
                assert response.status_code == 422, response.text
                assert response.json()["code"] == "invalid_discovery_url"
