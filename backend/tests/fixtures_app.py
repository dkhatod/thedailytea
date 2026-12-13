"""The app under test and the doubles a test drives it with.

`api` speaks to the real ASGI app over the test database, `users` sweeps the
rows those calls created, and `web`/`plugins` stand in for the network and the
plugins directory. Split out of `conftest.py` by subject: `conftest.py` imports
these names so pytest still discovers them without any test changing.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.main import create_app
from app.plugins.host import LoadedPlugin, PluginHost
from tests.feeds import REPO_ROOT, FakeWeb, purge
from tests.support import app_settings


@pytest.fixture()
def web() -> FakeWeb:
    return FakeWeb()


@pytest.fixture(scope="module")
def plugins() -> dict[str, LoadedPlugin]:
    loaded, _ = PluginHost(REPO_ROOT / "plugins").discover()
    return {p.manifest.id: p for p in loaded}


@pytest.fixture()
async def api(database: Database) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(app_settings())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    await app.state.engine.dispose()


@pytest.fixture()
async def users(session: AsyncSession) -> AsyncIterator[list[str]]:
    """Usernames created through the API; every row they own is purged after."""
    names: list[str] = []
    yield names
    for name in names:
        await purge(session, name)
    await session.commit()
