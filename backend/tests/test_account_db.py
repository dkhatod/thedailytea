"""Account mutations against real PostgreSQL, never SQLite."""

import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx2 as httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.errors import InvalidCredentialsError, SessionRevokedError, UsernameTakenError
from app.core.auth.provider import PasswordAuthProvider
from app.core.auth.service import verify_session
from app.repositories.account import AccountRepository
from app.services.account import change_account_password, get_account, update_account
from tests.feeds import sign_up
from tests.support import TEST_PASSWORD, make_user

pytestmark = pytest.mark.slow


async def test_me_api_updates_account_and_paper_timezone(api: httpx.AsyncClient, users):
    uid = await sign_up(api, users)
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    before = await api.get("/v1/me")
    assert before.status_code == 200
    assert before.json() == {
        "id": str(uid),
        "username": users[-1],
        "timezone": "UTC",
        "role": "user",
        "onboarded": False,
        "avatar_url": None,
    }
    name = "changed_" + uuid.uuid4().hex[:12]
    users.append(name)
    result = await api.patch("/v1/me", json={"username": name.upper(), "timezone": "Asia/Tokyo"})
    assert result.status_code == 200, result.text
    assert result.json()["username"] == name
    assert result.json()["timezone"] == "Asia/Tokyo"
    schedule = (await api.get(f"/v1/profiles/{paper}/schedule")).json()
    assert schedule["timezone"] == "Asia/Tokyo"
    local = datetime.fromisoformat(schedule["next_compose_at"]).astimezone(ZoneInfo("Asia/Tokyo"))
    assert (local.hour, local.minute) == (7, 0)
    for value in [{"username": "admin"}, {"timezone": "not/a/zone"}, {"role": "admin"}]:
        assert (await api.patch("/v1/me", json=value)).status_code == 422
    assert (await api.get("/v1/me")).json() == result.json()


async def test_password_http_preserves_current_and_revokes_previous(api: httpx.AsyncClient, users):
    await sign_up(api, users)
    previous = api.cookies["tdt_session"]
    assert (
        await api.post("/v1/login", json={"username": users[-1], "password": TEST_PASSWORD})
    ).status_code == 200
    current = api.cookies["tdt_session"]
    result = await api.post(
        "/v1/me/password",
        json={"current_password": "wrong", "new_password": "a new password value"},
    )
    assert result.status_code == 401
    assert "wrong" not in result.text
    result = await api.post(
        "/v1/me/password",
        json={"current_password": TEST_PASSWORD, "new_password": "a new password value"},
    )
    assert result.status_code == 204, result.text
    assert api.cookies["tdt_session"] == current
    assert (await api.get("/v1/me")).status_code == 200
    assert (
        await api.get("/v1/me", headers={"Cookie": f"tdt_session={previous}"})
    ).status_code == 401
    assert (
        await api.post("/v1/login", json={"username": users[-1], "password": TEST_PASSWORD})
    ).status_code == 401
    assert (
        await api.post(
            "/v1/login", json={"username": users[-1], "password": "a new password value"}
        )
    ).status_code == 200


async def test_account_update_scopes_and_duplicate_username(session: AsyncSession, cleanup):
    first = await make_user(session, username="a" + uuid.uuid4().hex)
    second = await make_user(session, username="b" + uuid.uuid4().hex)
    cleanup.extend([first, second])
    other = await get_account(session, user_id=second)
    changed = await update_account(
        session,
        user_id=first,
        values={"username": "new_" + uuid.uuid4().hex, "timezone": "America/New_York"},
    )
    assert changed["timezone"] == "America/New_York"
    assert await get_account(session, user_id=second) == other
    assert "password_hash" not in changed
    with pytest.raises(UsernameTakenError):
        await update_account(session, user_id=first, values={"username": other["username"]})
    assert (await get_account(session, user_id=first))["username"] == changed["username"]


async def test_current_password_required_and_other_sessions_revoked(session: AsyncSession, cleanup):
    name = "p" + uuid.uuid4().hex
    uid = await make_user(session, username=name)
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    current, _ = await provider.sign_in(session, name, TEST_PASSWORD)
    other, _ = await provider.sign_in(session, name, TEST_PASSWORD)
    with pytest.raises(InvalidCredentialsError):
        await change_account_password(
            session,
            user_id=uid,
            current_password="wrong",
            new_password="a new password value",
            keep_token=current,
        )
    assert (await verify_session(session, other)).id == uid
    await change_account_password(
        session,
        user_id=uid,
        current_password=TEST_PASSWORD,
        new_password="a new password value",
        keep_token=current,
    )
    assert (await verify_session(session, current)).id == uid
    with pytest.raises(SessionRevokedError):
        await verify_session(session, other)
    with pytest.raises(InvalidCredentialsError):
        await provider.sign_in(session, name, TEST_PASSWORD)
    await provider.sign_in(session, name, "a new password value")
    assert (await AccountRepository(session, user_id=uid).get())["id"] == uid
