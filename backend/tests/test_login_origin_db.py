"""Login origin enforcement outside development against PostgreSQL."""

from __future__ import annotations

import uuid

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.main import create_app
from tests.support import TEST_PASSWORD, app_settings, make_user

pytestmark = pytest.mark.slow


async def test_origin_is_enforced_outside_development(
    database: Database, session: AsyncSession, cleanup
) -> None:
    name = "t" + uuid.uuid4().hex[:12]
    uid = await make_user(session, username=name, password=TEST_PASSWORD)
    await session.commit()
    cleanup.append(uid)
    app = create_app(app_settings(environment="test", allowed_origins="https://tea.example.com"))
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as c:
            payload = {"username": name, "password": TEST_PASSWORD}
            bad = await c.post(
                "/v1/login", json=payload, headers={"origin": "https://evil.example"}
            )
            assert bad.status_code == 403 and bad.json()["code"] == "origin_mismatch"
            assert (await c.post("/v1/login", json=payload)).status_code == 403
            assert (
                await c.post("/v1/logout", headers={"origin": "https://evil.example"})
            ).status_code == 403
            good = await c.post(
                "/v1/login", json=payload, headers={"origin": "https://tea.example.com"}
            )
            assert good.status_code == 200
            assert "Secure" in good.headers["set-cookie"]
    finally:
        await app.state.engine.dispose()
