"""Account password HTTP and transaction behavior against real PostgreSQL."""

import uuid

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.errors import InvalidCredentialsError, SessionRevokedError
from app.core.auth.provider import PasswordAuthProvider
from app.core.auth.service import verify_session
from app.repositories.account import AccountRepository
from app.services.account import change_account_password
from tests.feeds import sign_up
from tests.support import TEST_PASSWORD, make_user

pytestmark = pytest.mark.slow


async def test_password_http_preserves_current_and_revokes_previous(api: httpx.AsyncClient, users):
    await sign_up(api, users)
    previous = api.cookies["tdt_session"]
    assert (
        await api.post("/v1/login", json={"username": users[-1], "password": TEST_PASSWORD})
    ).status_code == 200
    current = api.cookies["tdt_session"]
    result = await api.post(
        "/v1/account/password",
        json={"current_password": "wrong", "new_password": "a new password value"},
    )
    assert result.status_code == 401
    assert "wrong" not in result.text
    result = await api.post(
        "/v1/account/password",
        json={"current_password": TEST_PASSWORD, "new_password": "a new password value"},
    )
    assert result.status_code == 204, result.text
    assert api.cookies["tdt_session"] == current
    assert (await api.get("/v1/account")).status_code == 200
    assert (
        await api.get("/v1/account", headers={"Cookie": f"tdt_session={previous}"})
    ).status_code == 401
    assert (
        await api.post("/v1/login", json={"username": users[-1], "password": TEST_PASSWORD})
    ).status_code == 401
    assert (
        await api.post(
            "/v1/login", json={"username": users[-1], "password": "a new password value"}
        )
    ).status_code == 200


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
