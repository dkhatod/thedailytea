"""Shared setup for the connected-account tests (ADR-0118).

A signed-in browser, the app with Spotify set up on the instance, and a fake
Spotify account service behind it. This module also defines the `stack`
fixture, imported into `conftest.py`.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

import httpx2 as httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.main import create_app
from tests.feeds import sign_up
from tests.spotify_fake import FakeSpotify
from tests.support import app_settings


@dataclass
class Stack:
    app: FastAPI
    fake: FakeSpotify
    clients: list[httpx.AsyncClient]

    def new_client(self) -> httpx.AsyncClient:
        """A browser: its own cookie jar, so its own signed-in user."""
        client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url="http://test"
        )
        self.clients.append(client)
        return client


async def signed_in(stack: Stack, users: list[str]) -> tuple[httpx.AsyncClient, uuid.UUID]:
    client = stack.new_client()
    return client, await sign_up(client, users)


def query_of(url: str) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


async def start(client: httpx.AsyncClient, **body: str) -> dict[str, str]:
    r = await client.post("/v1/connections/spotify/start", json=body)
    assert r.status_code == 200, r.text
    return query_of(r.json()["authorize_url"])


def approve(stack: Stack, query: dict[str, str], account: str, name: str) -> str:
    """What the browser carries back from Spotify once the user approves."""
    return stack.fake.issue_code(
        account,
        name,
        challenge=query["code_challenge"],
        redirect_uri=query["redirect_uri"],
    )


async def connect(
    stack: Stack,
    client: httpx.AsyncClient,
    account: str = "spotify_ada",
    name: str = "Ada",
    **body: str,
) -> httpx.Response:
    query = await start(client, **body)
    code = approve(stack, query, account, name)
    return await client.post(
        "/v1/connections/spotify/callback", json={"code": code, "state": query["state"]}
    )


async def expire_access_token(
    session: AsyncSession, connection_id: str, *, at: dt.datetime | None = None
) -> None:
    """Make the stored access token expire a minute before `at` (default: now)."""
    moment = (at or dt.datetime.now(dt.UTC)) - dt.timedelta(minutes=1)
    await session.execute(
        text("UPDATE connections SET access_expires_at = :t WHERE id = :id"),
        {"id": connection_id, "t": moment},
    )
    await session.commit()


@pytest.fixture()
async def stack(database: Database) -> AsyncIterator[Stack]:
    """The app with Spotify set up on the instance, and a fake Spotify behind it."""
    app = create_app(app_settings(connections=True))
    fake = FakeSpotify()
    app.state.provider_http_factory = fake.client
    stack = Stack(app, fake, [])
    yield stack
    for client in stack.clients:
        await client.aclose()
    await app.state.engine.dispose()
