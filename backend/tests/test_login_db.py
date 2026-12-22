"""Login and logout against a real Postgres (docs/auth-and-api.md §1).

Marked `slow`: sessions, throttle counters and expiry are Postgres behaviour.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import hashlib
import uuid
from collections.abc import AsyncIterator, Callable

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.auth.errors import SessionExpiredError, SessionRevokedError
from app.core.auth.passwords import hash_password
from app.core.auth.service import verify_session
from app.db import Database
from app.main import create_app
from tests.support import TEST_PASSWORD, app_settings

pytestmark = pytest.mark.slow

ClientFactory = Callable[..., httpx.AsyncClient]


def _name() -> str:
    return f"t{uuid.uuid4().hex[:12]}"


@pytest.fixture()
async def make_client(database: Database, session: AsyncSession) -> AsyncIterator[ClientFactory]:
    apps = []
    clients: list[httpx.AsyncClient] = []

    def factory(settings: Settings | None = None) -> httpx.AsyncClient:
        app = create_app(settings or app_settings())
        apps.append(app)
        c = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
        clients.append(c)
        return c

    yield factory
    for c in clients:
        await c.aclose()
    for app in apps:
        await app.state.engine.dispose()
    await session.execute(text("DELETE FROM users WHERE username ~ '^t[0-9a-f]{12}$'"))
    await session.execute(text("DELETE FROM auth_throttle"))
    await session.commit()


@pytest.fixture()  # Local, not `api`: a factory that builds an app per patched settings.
async def client(make_client: ClientFactory) -> httpx.AsyncClient:
    return make_client()


async def _user(session: AsyncSession, *, password: str = TEST_PASSWORD) -> str:
    name = _name()
    await session.execute(
        text("INSERT INTO users (username, password_hash) VALUES (:u, :h)"),
        {"u": name, "h": hash_password(password)},
    )
    await session.commit()
    return name


def _cookie(r: httpx.Response) -> str:
    return r.cookies["tdt_session"]


async def test_login_sets_a_server_side_session_in_a_hardened_cookie(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    name = await _user(session)
    r = await client.post("/v1/login", json={"username": name.upper(), "password": TEST_PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"id", "username", "timezone", "role", "onboarded"}
    assert body["username"] == name and body["role"] == "user" and body["onboarded"] is False
    assert "argon2" not in r.text and _cookie(r) not in r.text

    header = r.headers["set-cookie"]
    assert "HttpOnly" in header and "SameSite=lax" in header and "Path=/" in header
    assert "Secure" not in header  # development

    token = _cookie(r)
    digest = hashlib.sha256(token.encode()).digest()
    row = (
        (
            await session.execute(
                text("SELECT user_id, token_hash FROM sessions WHERE user_id = :id"),
                {"id": body["id"]},
            )
        )
        .mappings()
        .one()
    )
    assert bytes(row["token_hash"]) == digest
    assert token.encode() not in bytes(row["token_hash"])


async def test_login_reports_onboarded_after_onboarding(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    name = await _user(session)
    await session.execute(
        text("UPDATE users SET onboarded_at = now() WHERE username = :u"), {"u": name}
    )
    await session.commit()
    r = await client.post("/v1/login", json={"username": name, "password": TEST_PASSWORD})
    assert r.json()["onboarded"] is True


async def test_every_login_failure_looks_the_same(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    name = await _user(session)
    disabled = await _user(session)
    await session.execute(
        text("UPDATE users SET disabled_at = now() WHERE username = :u"), {"u": disabled}
    )
    await session.commit()

    attempts = [
        {"username": name, "password": "wrong password here"},
        {"username": _name(), "password": TEST_PASSWORD},  # unknown
        {"username": disabled, "password": TEST_PASSWORD},  # disabled
        {"username": "no way!", "password": TEST_PASSWORD},  # malformed
        {"username": "", "password": ""},
    ]
    bodies = []
    for payload in attempts:
        r = await client.post("/v1/login", json=payload, headers={"X-Request-ID": "login-failure"})
        assert r.status_code == 401, payload
        assert "set-cookie" not in r.headers
        assert r.headers["x-request-id"] == "login-failure"
        bodies.append(r.json())
    assert all(b == bodies[0] for b in bodies)
    assert bodies[0]["code"] == "invalid_credentials"
    assert bodies[0]["request_id"] == "login-failure"


async def test_login_rejects_unknown_fields(client: httpx.AsyncClient) -> None:
    r = await client.post("/v1/login", json={"username": "abc", "password": "x", "role": "admin"})
    assert r.status_code == 422


async def test_logout_revokes_the_session_on_the_server(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    name = await _user(session)
    r = await client.post("/v1/login", json={"username": name, "password": TEST_PASSWORD})
    token = _cookie(r)
    user_id = r.json()["id"]

    out = await client.post("/v1/logout")
    assert out.status_code == 204
    assert out.content == b""
    cleared = out.headers["set-cookie"]
    assert "Max-Age=0" in cleared and "HttpOnly" in cleared and "SameSite=lax" in cleared

    count = (
        await session.execute(
            text("SELECT count(*) FROM sessions WHERE user_id = :id"), {"id": user_id}
        )
    ).scalar_one()
    assert count == 0
    # Replaying the old token fails on the server, not just in the browser.
    with pytest.raises(SessionRevokedError):
        await verify_session(session, token)


async def test_logout_is_idempotent(client: httpx.AsyncClient) -> None:
    assert (await client.post("/v1/logout")).status_code == 204
    client.cookies.set("tdt_session", "not-a-real-token")
    assert (await client.post("/v1/logout")).status_code == 204


async def test_logout_leaves_other_sessions_alone(
    make_client: ClientFactory, session: AsyncSession
) -> None:
    name = await _user(session)
    a, b = make_client(), make_client()
    ra = await a.post("/v1/login", json={"username": name, "password": TEST_PASSWORD})
    rb = await b.post("/v1/login", json={"username": name, "password": TEST_PASSWORD})
    assert ra.status_code == 200 and rb.status_code == 200
    user_id = ra.json()["id"]
    await a.post("/v1/logout")
    # Count this user's sessions only: the table may hold other users' rows.
    count = (
        await session.execute(
            text("SELECT count(*) FROM sessions WHERE user_id = :id"), {"id": user_id}
        )
    ).scalar_one()
    assert count == 1
    await verify_session(session, b.cookies["tdt_session"])


async def test_login_with_an_old_cookie_revokes_it_and_issues_a_new_token(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    name = await _user(session)
    first = await client.post("/v1/login", json={"username": name, "password": TEST_PASSWORD})
    old = _cookie(first)
    second = await client.post("/v1/login", json={"username": name, "password": TEST_PASSWORD})
    new = _cookie(second)
    assert new != old
    with pytest.raises(SessionRevokedError):
        await verify_session(session, old)
    await verify_session(session, new)


async def test_login_with_another_users_cookie_revokes_that_session(
    make_client: ClientFactory, session: AsyncSession
) -> None:
    """Session fixation across users: the presented token is revoked
    unconditionally, not only when it belongs to the logging-in user."""
    a = await _user(session)
    b = await _user(session)
    c1, c2 = make_client(), make_client()
    first = await c1.post("/v1/login", json={"username": a, "password": TEST_PASSWORD})
    assert first.status_code == 200
    stolen = _cookie(first)
    c2.cookies.set("tdt_session", stolen)
    second = await c2.post("/v1/login", json={"username": b, "password": TEST_PASSWORD})
    assert second.status_code == 200
    new = _cookie(second)  # from the response, not the jar (the jar holds both)
    with pytest.raises(SessionRevokedError):
        await verify_session(session, stolen)
    await verify_session(session, new)


async def test_a_weaker_hash_is_upgraded_on_login(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    from argon2 import PasswordHasher

    name = _name()
    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(TEST_PASSWORD)
    await session.execute(
        text("INSERT INTO users (username, password_hash) VALUES (:u, :h)"), {"u": name, "h": weak}
    )
    await session.commit()
    r = await client.post("/v1/login", json={"username": name, "password": TEST_PASSWORD})
    assert r.status_code == 200
    stored = (
        await session.execute(
            text("SELECT password_hash FROM users WHERE username = :u"), {"u": name}
        )
    ).scalar_one()
    assert stored != weak and stored.startswith("$argon2id$")


# ------------------------------------------------------------------ expiry


async def _login_token(client: httpx.AsyncClient, name: str) -> str:
    r = await client.post("/v1/login", json={"username": name, "password": TEST_PASSWORD})
    return _cookie(r)


async def _age(session: AsyncSession, token: str, **cols: dt.timedelta) -> None:
    """Move a session's timestamps into the past by the given amounts."""
    sets = ", ".join(f"{c} = {c} - :{c}" for c in cols)
    await session.execute(
        text(f"UPDATE sessions SET {sets} WHERE token_hash = :d"),  # noqa: S608
        {**cols, "d": hashlib.sha256(token.encode()).digest()},
    )
    await session.commit()


async def test_session_expires_after_inactivity(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    token = await _login_token(client, await _user(session))
    await _age(
        session,
        token,
        created_at=dt.timedelta(days=8),
        last_seen_at=dt.timedelta(days=8),
        expires_at=dt.timedelta(days=8),
    )
    with pytest.raises(SessionExpiredError):
        await verify_session(session, token)


async def test_session_expires_at_the_absolute_maximum_even_if_active(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    token = await _login_token(client, await _user(session))
    # Created 31 days ago, used just now: the idle clock is fine, the cap is not.
    await _age(session, token, created_at=dt.timedelta(days=31))
    await session.execute(
        text("UPDATE sessions SET expires_at = now() + interval '7 days', last_seen_at = now()")
    )
    await session.commit()
    with pytest.raises(SessionExpiredError):
        await verify_session(session, token)


async def test_activity_slides_the_expiry_but_never_past_the_cap(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A click no longer pays for the slide: the touch runs off-path, then slides.

    End-to-end: `verify_session` is read-only, the API dependency schedules
    the touch as a background task, and that task — on its own connection —
    slides the expiry, clamped to the absolute cap.
    """
    token = await _login_token(client, await _user(session))
    await _age(session, token, created_at=dt.timedelta(days=28))

    # A second app instance so the test can watch its background tasks: the
    # touch is fire-and-forget, and this asserts it actually ran.
    app = create_app(app_settings())
    c = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    c.cookies["tdt_session"] = token
    try:
        # Any authenticated request does; the read 404s on a bogus source.
        r = await c.get(f"/v1/sources/{uuid.uuid4()}/settings")
        assert r.status_code == 404
        while app.state.background_tasks:
            await asyncio.gather(*list(app.state.background_tasks))
    finally:
        await c.aclose()
        await app.state.engine.dispose()

    row = (
        (
            await session.execute(
                text("SELECT created_at, expires_at FROM sessions WHERE token_hash = :d"),
                {"d": hashlib.sha256(token.encode()).digest()},
            )
        )
        .mappings()
        .one()
    )
    assert row["expires_at"] <= row["created_at"] + dt.timedelta(days=30)
    assert row["expires_at"] > dt.datetime.now(dt.UTC) + dt.timedelta(days=1)


async def test_an_expired_session_can_still_log_out(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    name = await _user(session)
    r = await client.post("/v1/login", json={"username": name, "password": TEST_PASSWORD})
    token = _cookie(r)
    user_id = r.json()["id"]
    await _age(
        session,
        token,
        created_at=dt.timedelta(days=40),
        last_seen_at=dt.timedelta(days=40),
        expires_at=dt.timedelta(days=40),
    )
    assert (await client.post("/v1/logout")).status_code == 204
    count = (
        await session.execute(
            text("SELECT count(*) FROM sessions WHERE user_id = :id"), {"id": user_id}
        )
    ).scalar_one()
    assert count == 0


# ---------------------------------------------------------------- throttle


async def test_login_is_throttled_per_address(
    make_client: ClientFactory, session: AsyncSession
) -> None:
    c = make_client(app_settings(login_attempts_per_ip_per_hour=3))
    ip = {"x-forwarded-for": "198.51.100.7"}
    codes: list[int] = []
    last: httpx.Response | None = None
    for _ in range(5):
        # A fresh name each time, so only the address counter can trip.
        last = await c.post(
            "/v1/login", json={"username": _name(), "password": TEST_PASSWORD}, headers=ip
        )
        codes.append(last.status_code)
    assert codes == [401, 401, 401, 429, 429]
    assert last is not None
    assert int(last.headers["retry-after"]) >= 1
    assert last.json()["code"] == "rate_limited"
    # Another address is unaffected.
    other = await c.post(
        "/v1/login",
        json={"username": _name(), "password": TEST_PASSWORD},
        headers={"x-forwarded-for": "198.51.100.8"},
    )
    assert other.status_code == 401
    # Keys are stored hashed.
    keys = (await session.execute(text("SELECT key FROM auth_throttle"))).scalars().all()
    assert keys and all(len(k) == 64 for k in keys)
    assert not any("198.51.100" in k for k in keys)


async def test_login_is_throttled_per_username_across_addresses(
    make_client: ClientFactory, session: AsyncSession
) -> None:
    c = make_client(app_settings(login_attempts_per_user_per_hour=2))
    name = await _user(session)
    codes = []
    for i in range(4):
        r = await c.post(
            "/v1/login",
            json={"username": name, "password": "wrong password here"},
            headers={"x-forwarded-for": f"203.0.113.{i}"},
        )
        codes.append(r.status_code)
    assert codes == [401, 401, 429, 429]
    # The right password is refused too while the window is full.
    ok = await c.post(
        "/v1/login",
        json={"username": name, "password": TEST_PASSWORD},
        headers={"x-forwarded-for": "203.0.113.99"},
    )
    assert ok.status_code == 429
    # An unknown name hits the same limit, so 429 does not reveal existence.
    ghost = _name()
    ghost_codes = [
        (await c.post("/v1/login", json={"username": ghost, "password": TEST_PASSWORD})).status_code
        for _ in range(3)
    ]
    assert ghost_codes == [401, 401, 429]


async def test_throttle_reads_the_last_xff_entry(
    make_client: ClientFactory, session: AsyncSession
) -> None:
    """The client-supplied prefix of X-Forwarded-For is ignored: the entry our
    proxy wrote (last) is the throttle key. Different prefixes, one address,
    so only a last-entry read can trip the limit."""
    c = make_client(app_settings(login_attempts_per_ip_per_hour=2))
    codes = []
    for prefix in ("1.2.3.4", "5.6.7.8", "9.10.11.12"):
        r = await c.post(
            "/v1/login",
            json={"username": _name(), "password": TEST_PASSWORD},
            headers={"x-forwarded-for": f"{prefix}, 198.51.100.7"},
        )
        codes.append(r.status_code)
    assert codes == [401, 401, 429]


async def test_throttle_username_key_ignores_case_and_padding(
    make_client: ClientFactory, session: AsyncSession
) -> None:
    """`Bob`, `bob` and ` bob ` share one user bucket, so padding or casing
    cannot reset the counter."""
    c = make_client(app_settings(login_attempts_per_user_per_hour=2))
    name = await _user(session)
    codes = []
    for variant in (name, name.upper(), f" {name} "):
        r = await c.post(
            "/v1/login",
            json={"username": variant, "password": "wrong password here"},
            headers={"x-forwarded-for": "203.0.113.42"},
        )
        codes.append(r.status_code)
    assert codes == [401, 401, 429]


# ------------------------------------------------------------------ origin


async def test_origin_is_enforced_outside_development(
    make_client: ClientFactory, session: AsyncSession
) -> None:
    name = await _user(session)
    settings = app_settings(environment="test", allowed_origins="https://tea.example.com")
    c = make_client(settings)
    payload = {"username": name, "password": TEST_PASSWORD}
    bad = await c.post("/v1/login", json=payload, headers={"origin": "https://evil.example"})
    assert bad.status_code == 403 and bad.json()["code"] == "origin_mismatch"
    assert (await c.post("/v1/login", json=payload)).status_code == 403
    assert (
        await c.post("/v1/logout", headers={"origin": "https://evil.example"})
    ).status_code == 403
    good = await c.post("/v1/login", json=payload, headers={"origin": "https://tea.example.com"})
    assert good.status_code == 200
    assert "Secure" in good.headers["set-cookie"]
