"""Login auth-throttle guard on/off, exhaustion and CSRF invariant against PostgreSQL."""

from __future__ import annotations

import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.passwords import hash_password
from app.db import Database
from app.main import create_app
from tests.support import TEST_PASSWORD, app_settings

pytestmark = pytest.mark.slow


async def test_auth_throttle_guard_off_by_default_and_explicit_on_with_csrf_intact(
    database: Database, session: AsyncSession
) -> None:
    off_settings = app_settings(login_attempts_per_ip_per_hour=1).model_copy(
        update={"guards_enabled": None}
    )
    on_settings = app_settings(login_attempts_per_ip_per_hour=1).model_copy(
        update={"guards_enabled": False, "auth_throttles_enabled": True}
    )
    off_app = create_app(off_settings)
    on_app = create_app(on_settings)
    payload = {"username": "guard_check", "password": "wrong password here"}
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=off_app), base_url="http://test"
        ) as off:
            for _ in range(3):
                response = await off.post(
                    "/v1/login", json=payload, headers={"x-forwarded-for": "198.51.100.7"}
                )
                assert response.status_code == 401
            evil = await off.post(
                "/v1/login",
                json=payload,
                headers={"x-forwarded-for": "198.51.100.7", "origin": "https://evil.example"},
            )
            assert evil.status_code == 403
            assert evil.json()["code"] == "origin_mismatch"
        assert await session.scalar(text("SELECT count(*) FROM auth_throttle")) == 0
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=on_app), base_url="http://test"
        ) as on:
            headers = {"x-forwarded-for": "198.51.100.8", "X-Request-ID": "login-throttled"}
            assert (await on.post("/v1/login", json=payload, headers=headers)).status_code == 401
            limited = await on.post("/v1/login", json=payload, headers=headers)
            assert limited.status_code == 429
            assert limited.headers["content-type"].startswith("application/problem+json")
            assert int(limited.headers["retry-after"]) >= 1
            assert limited.headers["x-request-id"] == "login-throttled"
            body = limited.json()
            assert body["code"] == "rate_limited"
            assert body["category"] == "rate_limit"
            assert body["retryable"] is True
            assert body["request_id"] == "login-throttled"
    finally:
        await off_app.state.engine.dispose()
        await on_app.state.engine.dispose()
        await session.execute(text("DELETE FROM auth_throttle"))
        await session.commit()


async def test_throttle_username_key_ignores_case_and_padding(
    database: Database, session: AsyncSession
) -> None:
    name = f"t{uuid.uuid4().hex[:12]}"
    await session.execute(
        text("INSERT INTO users (username, password_hash) VALUES (:u, :h)"),
        {"u": name, "h": hash_password(TEST_PASSWORD)},
    )
    await session.commit()
    app = create_app(app_settings(login_attempts_per_user_per_hour=2))
    codes = []
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as c:
            for variant in (name, name.upper(), f" {name} "):
                r = await c.post(
                    "/v1/login",
                    json={"username": variant, "password": "wrong password here"},
                    headers={"x-forwarded-for": "203.0.113.42"},
                )
                codes.append(r.status_code)
        assert codes == [401, 401, 429]
    finally:
        await app.state.engine.dispose()
        await session.execute(text("DELETE FROM users WHERE username = :u"), {"u": name})
        await session.execute(text("DELETE FROM auth_throttle"))
        await session.commit()
