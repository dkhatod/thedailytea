"""Appearance schema and OpenAPI contract without a database."""

import asyncio
import hashlib
import hmac
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, call
from uuid import uuid4

import httpx2 as httpx
import pytest
from fastapi import FastAPI, Request
from pydantic import ValidationError

from app.api.deps import current_user, get_session, require_same_origin
from app.api.v1 import appearance_prefs
from app.config import Settings
from app.core.appearance_prefs import DEFAULT_PREFS
from app.core.auth.service import AuthenticatedUser
from app.export_openapi import DEAD_URL
from app.main import create_app
from app.schemas.appearance_prefs import AppearancePrefsPayload


def test_default_and_payload_validation() -> None:
    assert DEFAULT_PREFS.time_preference == "auto"
    for value in ("auto", "day", "night"):
        assert AppearancePrefsPayload(time_preference=value).to_prefs().time_preference == value
    for payload in ({}, {"time_preference": "dark"}, {"time_preference": "day", "extra": 1}):
        with pytest.raises(ValidationError):
            AppearancePrefsPayload.model_validate(payload)


def test_openapi_exposes_appearance_contract() -> None:
    app = create_app(Settings(database_url=DEAD_URL, secrets_key="k" * 32))
    spec = app.openapi()
    assert set(spec["paths"]["/v1/me/appearance"]) == {"get", "put"}
    put = spec["paths"]["/v1/me/appearance"]["put"]
    header = next(param for param in put["parameters"] if param["name"] == "if-none-match")
    assert header["in"] == "header"
    assert header["required"] is False
    assert "412" in put["responses"]
    assert "409" in put["responses"]
    token = next(param for param in put["parameters"] if param["name"] == "X-Appearance-Token")
    assert token["in"] == "header"
    assert token["required"] is True
    payload = spec["components"]["schemas"]["AppearancePrefsPayload"]
    assert payload["required"] == ["time_preference"]
    assert payload["properties"]["time_preference"]["enum"] == ["auto", "day", "night"]
    assert payload["additionalProperties"] is False
    response = spec["components"]["schemas"]["AppearancePrefsResponse"]
    assert "write_token" in response["required"]
    assert "user_id" in response["required"]
    assert response["properties"]["user_id"]["format"] == "uuid"


async def test_write_token_rejects_switched_session_before_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = FastAPI()
    app.state.settings = Settings(database_url=DEAD_URL, secrets_key="k" * 32)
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
    read = AsyncMock(return_value=(False, DEFAULT_PREFS))
    save = AsyncMock(return_value=DEFAULT_PREFS)
    monkeypatch.setattr(appearance_prefs.service, "read_prefs", read)
    monkeypatch.setattr(appearance_prefs.service, "save_prefs", save)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        client.cookies.set("tdt_session", "session-a")
        token = (await client.get("/v1/me/appearance")).json()["write_token"]
        assert (
            token
            == hmac.new(b"k" * 32, b"appearance-write-v1\0session-a", hashlib.sha256).hexdigest()
        )
        client.cookies.set("tdt_session", "session-b")
        for headers in ({}, {"X-Appearance-Token": "invalid"}, {"X-Appearance-Token": token}):
            response = await client.put(
                "/v1/me/appearance", json={"time_preference": "auto"}, headers=headers
            )
            assert response.status_code == 409
            assert response.json()["code"] == "appearance_session_mismatch"
        save.assert_not_awaited()
        session.commit.assert_not_awaited()
        token_b = (await client.get("/v1/me/appearance")).json()["write_token"]
        assert token != token_b
        response = await client.put(
            "/v1/me/appearance",
            json={"time_preference": "auto"},
            headers={"X-Appearance-Token": token_b},
        )
        assert response.status_code == 200
        assert response.json()["user_id"] == str(users["session-b"])
        save.assert_awaited_once()


async def test_appearance_requests_schedule_session_activity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.api import deps

    app = FastAPI()
    app.state.settings = Settings(database_url=DEAD_URL, secrets_key="k" * 32)
    app.include_router(appearance_prefs.router)
    session = SimpleNamespace(commit=AsyncMock())
    user = AuthenticatedUser(
        id=uuid4(), username="test", role="user", session_id=uuid4(), created_at=datetime.now(UTC)
    )
    verify = AsyncMock(return_value=user)
    toucher = SimpleNamespace(due=Mock(return_value=True), touch=AsyncMock())
    app.state.session_toucher = toucher
    app.state.session_factory = object()
    app.state.background_tasks = set()
    monkeypatch.setattr(deps, "verify_session", verify)
    monkeypatch.setattr(
        appearance_prefs.service, "read_prefs", AsyncMock(return_value=(False, DEFAULT_PREFS))
    )
    monkeypatch.setattr(
        appearance_prefs.service, "save_prefs", AsyncMock(return_value=DEFAULT_PREFS)
    )
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[require_same_origin] = lambda: None

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        client.cookies.set("tdt_session", "session-a")
        read = await client.get("/v1/me/appearance")
        assert read.status_code == 200
        await asyncio.gather(*app.state.background_tasks)
        toucher.touch.assert_awaited_once_with(
            app.state.session_factory, session_id=user.session_id, created_at=user.created_at
        )
        save = await client.put(
            "/v1/me/appearance",
            json={"time_preference": "auto"},
            headers={"X-Appearance-Token": read.json()["write_token"]},
        )
        assert save.status_code == 200
        await asyncio.gather(*app.state.background_tasks)
        assert toucher.touch.await_args_list == [
            call(app.state.session_factory, session_id=user.session_id, created_at=user.created_at),
            call(app.state.session_factory, session_id=user.session_id, created_at=user.created_at),
        ]
        assert verify.await_count == 2
