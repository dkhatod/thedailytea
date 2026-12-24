"""Weather session binding and activity."""

import hashlib
import hmac
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI

from app.api import deps
from app.api.deps import get_session, require_same_origin
from app.api.v1 import weather_prefs
from app.config import Settings
from app.core.auth.service import AuthenticatedUser
from app.core.weather_prefs import DEFAULT_PREFS
from app.export_openapi import DEAD_URL
from app.platform.errors import install_error_handlers


async def test_session_binding_and_activity(monkeypatch: pytest.MonkeyPatch) -> None:
    app = FastAPI()
    app.state.settings = Settings(database_url=DEAD_URL, secrets_key="k" * 32)
    install_error_handlers(app)
    app.include_router(weather_prefs.router)
    session = SimpleNamespace(commit=AsyncMock())
    user = AuthenticatedUser(id=uuid4(), username="test", role="user")
    verify = AsyncMock(return_value=user)
    touches = []
    save = AsyncMock(return_value=DEFAULT_PREFS)
    monkeypatch.setattr(deps, "verify_session", verify)
    monkeypatch.setattr(deps, "_schedule_touch", lambda request, caller: touches.append(caller))
    monkeypatch.setattr(
        weather_prefs.service, "read_prefs", AsyncMock(return_value=(False, DEFAULT_PREFS))
    )
    monkeypatch.setattr(weather_prefs.service, "save_prefs", save)
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[require_same_origin] = lambda: None
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        client.cookies.set("tdt_session", "first-session")
        first = await client.get("/v1/me/weather")
        token = first.json()["write_token"]
        assert (
            token
            == hmac.new(b"k" * 32, b"weather-write-v1\0first-session", hashlib.sha256).hexdigest()
        )
        assert first.json()["user_id"] == str(user.id)
        client.cookies.set("tdt_session", "second-session")
        mismatch = await client.put(
            "/v1/me/weather",
            json={"location": None, "unit": "F", "mode": "manual"},
            headers={"X-Weather-Token": token},
        )
        assert mismatch.status_code == 409
        save.assert_not_awaited()
        session.commit.assert_not_awaited()
        second = await client.get("/v1/me/weather")
        assert second.json()["write_token"] != token
        accepted = await client.put(
            "/v1/me/weather",
            json={"location": None, "unit": "F", "mode": "manual"},
            headers={"X-Weather-Token": second.json()["write_token"]},
        )
        assert accepted.status_code == 200
        save.assert_awaited_once()
        assert touches == [user] * 4
        assert verify.await_count == 4
