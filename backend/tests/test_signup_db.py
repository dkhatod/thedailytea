"""Signup against a real Postgres (docs/auth-and-api.md §1-2; plan: signup only).

Marked `slow`: unique indexes, savepoints and transaction rollback are Postgres
behaviour, so SQLite would prove nothing (docs/testing-and-deployment.md §1).
"""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.db import Database
from app.main import create_app
from tests.support import TEST_PASSWORD, app_settings

pytestmark = pytest.mark.slow


def _name() -> str:
    return f"t{uuid.uuid4().hex[:12]}"


@pytest.fixture()
async def client(database: Database, session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(app_settings())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await app.state.engine.dispose()
    # Users made through the API are not tracked by `cleanup`; sweep by prefix.
    await session.execute(
        text("DELETE FROM users WHERE username LIKE 't%' AND username ~ '^t[0-9a-f]{12}$'")
    )
    await session.execute(text("DELETE FROM instance_settings WHERE key = 'signup_mode'"))
    await session.execute(text("DELETE FROM auth_throttle"))
    await session.commit()


async def _set_mode(session: AsyncSession, mode: object) -> None:
    await session.execute(
        text(
            "INSERT INTO instance_settings (key, value) VALUES ('signup_mode', CAST(:v AS jsonb))"
            " ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value"
        ),
        {"v": mode if isinstance(mode, str) and mode.startswith('"') else f'"{mode}"'},
    )
    await session.commit()


async def test_signup_creates_the_user_and_sets_the_cookie(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    name = _name()
    r = await client.post(
        "/v1/signup",
        json={"username": name.upper(), "password": TEST_PASSWORD, "email": " a@example.com "},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["username"] == name
    assert body["role"] == "user"
    assert body["timezone"] == "UTC"  # instance default
    assert body["onboarded"] is False
    assert set(body) == {"id", "username", "timezone", "role", "onboarded"}
    assert "password" not in r.text and "argon2" not in r.text

    row = (
        (
            await session.execute(
                text("SELECT password_hash, role FROM users WHERE id = :id"), {"id": body["id"]}
            )
        )
        .mappings()
        .one()
    )
    assert row["password_hash"].startswith("$argon2id$")
    assert row["role"] == "user"

    # The cookie value is an opaque token whose SHA-256 digest is the stored key.
    token = client.cookies["tdt_session"]
    assert token not in r.text
    stored = (
        (
            await session.execute(
                text("SELECT user_id, token_hash FROM sessions WHERE user_id = :id"),
                {"id": body["id"]},
            )
        )
        .mappings()
        .one()
    )
    assert tokens.as_bytes(stored["token_hash"]) == hashlib.sha256(token.encode()).digest()


async def test_cookie_attributes(client: httpx.AsyncClient) -> None:
    r = await client.post("/v1/signup", json={"username": _name(), "password": TEST_PASSWORD})
    header = r.headers["set-cookie"].lower()
    assert header.startswith("tdt_session=")
    assert "httponly" in header
    assert "samesite=lax" in header
    assert "path=/" in header
    assert "max-age=2592000" in header
    assert "domain" not in header


async def test_client_timezone_is_stored(client: httpx.AsyncClient) -> None:
    r = await client.post(
        "/v1/signup",
        json={"username": _name(), "password": TEST_PASSWORD, "timezone": "Europe/Berlin"},
    )
    assert r.status_code == 201
    assert r.json()["timezone"] == "Europe/Berlin"


async def test_duplicate_username_is_409_username_taken(client: httpx.AsyncClient) -> None:
    name = _name()
    first = await client.post("/v1/signup", json={"username": name, "password": TEST_PASSWORD})
    second = await client.post(
        "/v1/signup", json={"username": name.upper(), "password": TEST_PASSWORD}
    )
    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["code"] == "username_taken"
    assert "set-cookie" not in second.headers


async def test_duplicate_email_is_not_revealed_and_is_not_stored_twice(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    first = await client.post(
        "/v1/signup",
        json={"username": _name(), "password": TEST_PASSWORD, "email": "Dup@example.com"},
    )
    second = await client.post(
        "/v1/signup",
        json={"username": _name(), "password": TEST_PASSWORD, "email": "dup@example.com"},
    )
    assert first.status_code == 201
    assert second.status_code == 201
    # Same shape and no email field, so the two responses look alike.
    assert set(first.json()) == set(second.json())
    assert "set-cookie" in second.headers
    stored = (
        await session.execute(
            text("SELECT email FROM users WHERE id = :id"), {"id": second.json()["id"]}
        )
    ).scalar_one()
    assert stored is None


async def test_signup_is_rate_limited_per_client_and_failures_count(
    database: Database, session: AsyncSession
) -> None:
    app = create_app(app_settings(signup_attempts_per_hour=3))
    transport = httpx.ASGITransport(app=app)
    addr = f"203.0.113.{uuid.uuid4().int % 250 + 1}"
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            headers = {"x-forwarded-for": addr}
            bad = {"username": "x", "password": TEST_PASSWORD}  # invalid_username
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
        assert addr not in raw  # stored hashed, never raw
    finally:
        await app.state.engine.dispose()
        await session.execute(text("DELETE FROM users WHERE username ~ '^t[0-9a-f]{12}$'"))
        await session.execute(text("DELETE FROM auth_throttle"))
        await session.commit()


async def test_concurrent_signups_with_one_username_yield_one_201_and_one_409(
    client: httpx.AsyncClient,
) -> None:
    name = _name()
    results = await asyncio.gather(
        *(
            client.post("/v1/signup", json={"username": name, "password": TEST_PASSWORD})
            for _ in range(2)
        )
    )
    assert sorted(r.status_code for r in results) == [201, 409]


@pytest.mark.parametrize(
    ("build", "status", "code"),
    [
        (
            lambda name: {"username": "admin", "password": TEST_PASSWORD},
            422,
            "invalid_username",
        ),
        (
            lambda name: {"username": "ab", "password": TEST_PASSWORD},
            422,
            "invalid_username",
        ),
        (lambda name: {"username": name, "password": "abc"}, 422, "password_policy"),
        (
            lambda name: {"username": name, "password": TEST_PASSWORD, "email": "nope"},
            422,
            "invalid_email",
        ),
        (
            lambda name: {"username": name, "password": TEST_PASSWORD, "timezone": "Mars/Olympus"},
            422,
            "invalid_timezone",
        ),
    ],
    ids=["reserved", "too_short", "password", "email", "timezone"],
)
async def test_invalid_input_codes(
    client: httpx.AsyncClient, session: AsyncSession, build: object, status: int, code: str
) -> None:
    # The username is generated per run and swept by the fixture: a fixed
    # placeholder can never be cleaned, so one leaked row poisons every later
    # case that counts it.
    name = _name()
    payload = build(name)  # type: ignore[operator]
    r = await client.post("/v1/signup", json=payload)
    assert r.status_code == status
    assert r.json()["code"] == code
    count = (
        await session.execute(text("SELECT count(*) FROM users WHERE username = :u"), {"u": name})
    ).scalar_one()
    assert count == 0


@pytest.mark.parametrize("mode", ["invite", "closed", "bogus"])
async def test_non_open_modes_refuse_signup(
    client: httpx.AsyncClient, session: AsyncSession, mode: str
) -> None:
    await _set_mode(session, mode)
    name = _name()
    r = await client.post("/v1/signup", json={"username": name, "password": TEST_PASSWORD})
    assert r.status_code == 403
    assert r.json()["code"] == "signup_closed"
    assert (
        await session.execute(text("SELECT count(*) FROM users WHERE username = :n"), {"n": name})
    ).scalar_one() == 0


async def test_open_mode_in_instance_settings_allows_signup(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _set_mode(session, "open")
    r = await client.post("/v1/signup", json={"username": _name(), "password": TEST_PASSWORD})
    assert r.status_code == 201


async def test_a_failed_session_insert_leaves_no_user(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def boom(*_: object, **__: object) -> None:
        raise RuntimeError("session store down")

    monkeypatch.setattr("app.services.signup.create_session", boom)
    name = _name()
    with pytest.raises(RuntimeError):
        await client.post("/v1/signup", json={"username": name, "password": TEST_PASSWORD})
    count = (
        await session.execute(text("SELECT count(*) FROM users WHERE username = :n"), {"n": name})
    ).scalar_one()
    assert count == 0
