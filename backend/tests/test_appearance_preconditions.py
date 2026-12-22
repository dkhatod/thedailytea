"""Appearance ETag preconditions and create-only behavior without a database."""

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI, Request

from app.api.deps import current_user, get_session, require_same_origin
from app.api.v1 import appearance_prefs
from app.config import Settings
from app.core.appearance_prefs import DEFAULT_PREFS, AppearancePrefs
from app.core.auth.service import AuthenticatedUser
from app.export_openapi import DEAD_URL
from app.platform.errors import install_error_handlers

URL = "/v1/account/appearance"


async def _client(monkeypatch: pytest.MonkeyPatch, read, create, save):
    app = FastAPI()
    app.state.settings = Settings(database_url=DEAD_URL, secrets_key="k" * 32)
    install_error_handlers(app)
    app.include_router(appearance_prefs.router)
    users = {"session-a": uuid4(), "session-b": uuid4()}
    session = SimpleNamespace(commit=AsyncMock())

    async def user_for_cookie(request: Request) -> AuthenticatedUser:
        return AuthenticatedUser(
            id=users[request.cookies["tdt_session"]], username="test", role="user"
        )

    app.dependency_overrides[current_user] = user_for_cookie
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[require_same_origin] = lambda: None
    monkeypatch.setattr(appearance_prefs.service, "read_prefs", read)
    monkeypatch.setattr(appearance_prefs.service, "create_prefs_if_absent", create)
    monkeypatch.setattr(appearance_prefs.service, "save_prefs", save)
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    return users, session, client


async def test_session_bound_etag_rejects_stale_write_before_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read = AsyncMock(return_value=(True, DEFAULT_PREFS))
    save = AsyncMock(return_value=AppearancePrefs(time_preference="night"))
    users, session, client = await _client(monkeypatch, read, AsyncMock(), save)
    async with client:
        client.cookies.set("tdt_session", "session-a")
        first = await client.get(URL)
        assert first.status_code == 200
        assert first.json() == {
            "user_id": str(users["session-a"]),
            "saved": True,
            "preferences": {"time_preference": "auto"},
        }
        etag = first.headers["etag"]
        client.cookies.set("tdt_session", "session-b")
        for headers in ({}, {"If-Match": "invalid"}, {"If-Match": etag}):
            response = await client.put(URL, json={"time_preference": "auto"}, headers=headers)
            assert response.status_code == 412
            assert response.json()["code"] == "precondition_failed"
            assert response.headers["cache-control"] == "private, no-store"
        save.assert_not_awaited()
        session.commit.assert_not_awaited()
        second = await client.get(URL)
        assert second.headers["etag"] != etag
        accepted = await client.put(
            URL,
            json={"time_preference": "night"},
            headers={"If-Match": second.headers["etag"]},
        )
        assert accepted.status_code == 200
        assert accepted.headers["etag"] != second.headers["etag"]
        assert accepted.json()["preferences"] == {"time_preference": "night"}
        assert accepted.json()["user_id"] == str(users["session-b"])
        save.assert_awaited_once()
        session.commit.assert_awaited_once()


async def test_create_only_uses_if_none_match_and_refuses_existing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read = AsyncMock(return_value=(False, DEFAULT_PREFS))
    create = AsyncMock(return_value=True)
    save = AsyncMock(return_value=DEFAULT_PREFS)
    users, _session, client = await _client(monkeypatch, read, create, save)
    async with client:
        client.cookies.set("tdt_session", "session-a")
        missing = await client.put(URL, json={"time_preference": "night"})
        assert missing.status_code == 412
        created = await client.put(
            URL, json={"time_preference": "night"}, headers={"If-None-Match": "*"}
        )
        assert created.status_code == 200
        assert created.json() == {
            "user_id": str(users["session-a"]),
            "saved": True,
            "preferences": {"time_preference": "night"},
        }
        create.assert_awaited_once()
        read.return_value = (True, DEFAULT_PREFS)
        conflict = await client.put(
            URL, json={"time_preference": "night"}, headers={"If-None-Match": "*"}
        )
        assert conflict.status_code == 412
        assert conflict.json()["code"] == "precondition_failed"
        save.assert_not_awaited()
