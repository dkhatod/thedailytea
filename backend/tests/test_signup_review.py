"""Review tests for ISSUE#6 (TASK-U0001): the X-Forwarded-For contract.

The API throttles by the *last* `X-Forwarded-For` entry (the one the SvelteKit
proxy appended); earlier entries are client-supplied. These tests pin that
contract so a later "fix" cannot silently switch to the first entry.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.main import create_app
from tests.support import TEST_PASSWORD, app_settings

pytestmark = pytest.mark.slow


def _name() -> str:
    return f"t{uuid.uuid4().hex[:12]}"


@pytest.fixture()
async def session(database: Database) -> AsyncIterator[AsyncSession]:
    async with database.session_factory() as s:
        yield s
        await s.rollback()


async def _signup(client: httpx.AsyncClient, xff: str, username: str | None = None) -> int:
    r = await client.post(
        "/v1/signup",
        json={"username": username or _name(), "password": TEST_PASSWORD},
        headers={"x-forwarded-for": xff},
    )
    return r.status_code


async def test_throttle_uses_the_last_xff_entry(database: Database, session: AsyncSession) -> None:
    app = create_app(app_settings(signup_attempts_per_hour=3))
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            # Same real address (last entry), different client-supplied prefix:
            # one bucket.
            for _ in range(3):
                # `x` is too short: 422, but the attempt still counts.
                assert await _signup(c, "10.0.0.1, 203.0.113.7", username="x") == 422
            assert await _signup(c, "10.0.0.9, 203.0.113.7", username="x") == 429
            # A different last entry is a different bucket.
            assert await _signup(c, "10.0.0.1, 198.51.100.9") == 201
    finally:
        await app.state.engine.dispose()
        await session.execute(text("DELETE FROM users WHERE username ~ '^t[0-9a-f]{12}$'"))
        await session.execute(text("DELETE FROM auth_throttle"))
        await session.commit()


async def test_blank_xff_falls_back_to_the_socket(
    database: Database, session: AsyncSession
) -> None:
    app = create_app(app_settings())
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            # Whitespace-only entries are skipped; the socket address is used.
            assert await _signup(c, " ,  ") == 201
    finally:
        await app.state.engine.dispose()
        await session.execute(text("DELETE FROM users WHERE username ~ '^t[0-9a-f]{12}$'"))
        await session.execute(text("DELETE FROM auth_throttle"))
        await session.commit()
