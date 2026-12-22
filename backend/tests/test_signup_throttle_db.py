"""Signup auth-throttle guard on/off and exhaustion against disposable PostgreSQL."""

from __future__ import annotations

import uuid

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


async def test_signup_throttle_is_off_by_default_outside_production(
    database: Database, session: AsyncSession
) -> None:
    settings = app_settings(signup_attempts_per_hour=2).model_copy(update={"guards_enabled": None})
    app = create_app(settings)
    transport = httpx.ASGITransport(app=app)
    addr = f"203.0.113.{uuid.uuid4().int % 250 + 1}"
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            headers = {"x-forwarded-for": addr}
            bad = {"username": "x", "password": TEST_PASSWORD}
            for _ in range(5):
                response = await c.post("/v1/signup", json=bad, headers=headers)
                assert response.status_code == 422
            allowed = await c.post(
                "/v1/signup",
                json={"username": _name(), "password": TEST_PASSWORD},
                headers=headers,
            )
            assert allowed.status_code == 201
            assert allowed.headers["location"] == "/v1/account"
        count = await session.scalar(text("SELECT count(*) FROM auth_throttle"))
        assert count == 0
    finally:
        await app.state.engine.dispose()
        await session.execute(text("DELETE FROM users WHERE username ~ '^t[0-9a-f]{12}$'"))
        await session.execute(text("DELETE FROM auth_throttle"))
        await session.commit()


async def test_signup_auth_throttle_override_exhausts_with_problem_headers(
    database: Database, session: AsyncSession
) -> None:
    settings = app_settings(signup_attempts_per_hour=1).model_copy(
        update={"guards_enabled": False, "auth_throttles_enabled": True}
    )
    app = create_app(settings)
    transport = httpx.ASGITransport(app=app)
    addr = f"203.0.113.{uuid.uuid4().int % 250 + 1}"
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            headers = {"x-forwarded-for": addr, "X-Request-ID": "signup-throttled"}
            bad = {"username": "x", "password": TEST_PASSWORD}
            assert (await c.post("/v1/signup", json=bad, headers=headers)).status_code == 422
            blocked = await c.post("/v1/signup", json=bad, headers=headers)
            assert blocked.status_code == 429
            assert blocked.headers["content-type"].startswith("application/problem+json")
            assert blocked.headers["retry-after"].isdigit()
            assert int(blocked.headers["retry-after"]) >= 1
            assert blocked.headers["x-request-id"] == "signup-throttled"
            assert blocked.headers["cache-control"] == "private, no-store"
            body = blocked.json()
            assert body["code"] == "rate_limited"
            assert body["category"] == "rate_limit"
            assert body["retryable"] is True
            assert body["request_id"] == "signup-throttled"
            assert "set-cookie" not in blocked.headers
    finally:
        await app.state.engine.dispose()
        await session.execute(text("DELETE FROM users WHERE username ~ '^t[0-9a-f]{12}$'"))
        await session.execute(text("DELETE FROM auth_throttle"))
        await session.commit()


async def test_signup_is_rate_limited_per_client_and_failures_count(
    database: Database, session: AsyncSession
) -> None:
    app = create_app(app_settings(signup_attempts_per_hour=3))
    transport = httpx.ASGITransport(app=app)
    addr = f"203.0.113.{uuid.uuid4().int % 250 + 1}"
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            headers = {"x-forwarded-for": addr}
            bad = {"username": "x", "password": TEST_PASSWORD}
            for _ in range(3):
                r = await c.post("/v1/signup", json=bad, headers=headers)
                assert r.status_code == 422
            blocked = await c.post(
                "/v1/signup", json={"username": _name(), "password": TEST_PASSWORD}, headers=headers
            )
            assert blocked.status_code == 429
            assert blocked.json()["code"] == "rate_limited"
            assert int(blocked.headers["retry-after"]) >= 1
            assert "set-cookie" not in blocked.headers
            other = await c.post(
                "/v1/signup",
                json={"username": _name(), "password": TEST_PASSWORD},
                headers={"x-forwarded-for": "198.51.100.7"},
            )
            assert other.status_code == 201
        raw = (await session.execute(text("SELECT key FROM auth_throttle"))).scalars().all()
        assert addr not in raw
    finally:
        await app.state.engine.dispose()
        await session.execute(text("DELETE FROM users WHERE username ~ '^t[0-9a-f]{12}$'"))
        await session.execute(text("DELETE FROM auth_throttle"))
        await session.commit()
