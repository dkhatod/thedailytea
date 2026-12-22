"""Weather session binding and activity."""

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
from app.core.pref_etag import preference_etag
from app.core.weather_prefs import DEFAULT_PREFS
from app.export_openapi import DEAD_URL
from app.platform.errors import install_error_handlers
from app.schemas.weather_prefs import WeatherPrefsPayload

URL = "/v1/account/weather"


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
    create = AsyncMock(return_value=True)
    monkeypatch.setattr(deps, "verify_session", verify)
    monkeypatch.setattr(deps, "_schedule_touch", lambda request, caller: touches.append(caller))
    monkeypatch.setattr(
        weather_prefs.service, "read_prefs", AsyncMock(return_value=(False, DEFAULT_PREFS))
    )
    monkeypatch.setattr(weather_prefs.service, "create_prefs_if_absent", create)
    monkeypatch.setattr(weather_prefs.service, "save_prefs", save)
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[require_same_origin] = lambda: None
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        client.cookies.set("tdt_session", "first-session")
        first = await client.get(URL)
        etag = first.headers["etag"]
        assert etag == preference_etag(
            "k" * 32,
            session_cookie="first-session",
            domain="weather-write-v1",
            user_id=str(user.id),
            saved=False,
            preferences=WeatherPrefsPayload.from_prefs(DEFAULT_PREFS).model_dump(mode="json"),
        )
        assert first.json() == {
            "user_id": str(user.id),
            "saved": False,
            "preferences": {"location": None, "unit": "F", "mode": "manual"},
        }
        client.cookies.set("tdt_session", "second-session")
        mismatch = await client.put(
            URL, json={"location": None, "unit": "F"}, headers={"If-Match": etag}
        )
        assert mismatch.status_code == 412
        assert mismatch.json()["code"] == "precondition_failed"
        save.assert_not_awaited()
        session.commit.assert_not_awaited()
        second = await client.get(URL)
        assert second.headers["etag"] != etag
        accepted = await client.put(
            URL,
            json={"location": None, "unit": "F"},
            headers={"If-None-Match": "*"},
        )
        assert accepted.status_code == 200
        create.assert_awaited_once()
        assert touches == [user] * 4
        assert verify.await_count == 4
