"""The app under test and the doubles a test drives it with.

`app_client` is the one owner of how a test reaches the app: the real ASGI app
built by `create_app`, on a `http://test` transport, its engine drained on exit.
`api` and its older name `client` are that client with nothing added, and
`users` sweeps the rows those calls created. `web`/`plugins` stand in for the
network and the plugins directory.

A module whose fixture needs a teardown of its own (a row sweep) or a setup
step of its own (a per-test cache directory) opens `app_client` and keeps that
fixture local; it cannot be `api`, and it should not rebuild the mount. A
module whose client needs neither takes `api` or `client` and defines nothing.

Split out of `conftest.py` by subject: `conftest.py` imports these names so
pytest still discovers them without any test changing.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.main import create_app
from app.plugins.host import LoadedPlugin, PluginHost
from app.services.clock import Clock
from tests.feeds import REPO_ROOT, FakeWeb, purge
from tests.support import app_settings


@pytest.fixture()
def web() -> FakeWeb:
    return FakeWeb()


@pytest.fixture(scope="module")
def plugins() -> dict[str, LoadedPlugin]:
    loaded, _ = PluginHost(REPO_ROOT / "plugins").discover()
    return {p.manifest.id: p for p in loaded}


@asynccontextmanager
async def app_with_client(
    database: Database, *, clock: Clock | None = None
) -> AsyncIterator[tuple[FastAPI, httpx.AsyncClient]]:
    app = create_app(app_settings(), clock=clock)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield app, client
    await app.state.engine.dispose()


@asynccontextmanager
async def app_client(
    database: Database, *, clock: Clock | None = None
) -> AsyncIterator[httpx.AsyncClient]:
    """The reader's app on a test transport, closed and drained on exit.

    For a fixture that owns a teardown the shared client cannot: open this, do
    the extra work around the `yield`, and the mount is still built here once.
    """
    async with app_with_client(database, clock=clock) as (_app, client):
        yield client


@pytest.fixture()
async def api(database: Database) -> AsyncIterator[httpx.AsyncClient]:
    async with app_client(database) as client:
        yield client


@pytest.fixture()
async def client(api: httpx.AsyncClient) -> httpx.AsyncClient:
    """`api` under the name the modules written before it give the client."""
    return api


@pytest.fixture()
async def users(session: AsyncSession) -> AsyncIterator[list[str]]:
    """Usernames created through the API; every row they own is purged after."""
    names: list[str] = []
    yield names
    for name in names:
        await purge(session, name)
    await session.commit()
