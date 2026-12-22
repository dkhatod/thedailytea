"""Appearance session activity scheduling."""

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, call
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI

from app.api.deps import get_session, require_same_origin
from app.api.v1 import appearance_prefs
from app.config import Settings
from app.core.appearance_prefs import DEFAULT_PREFS
from app.core.auth.service import AuthenticatedUser
from app.export_openapi import DEAD_URL
from app.platform.errors import install_error_handlers

URL = "/v1/account/appearance"


async def test_appearance_requests_schedule_session_activity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.api import deps

    app = FastAPI()
    app.state.settings = Settings(database_url=DEAD_URL, secrets_key="k" * 32)
    install_error_handlers(app)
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
        appearance_prefs.service, "create_prefs_if_absent", AsyncMock(return_value=True)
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
        read = await client.get(URL)
        assert read.status_code == 200
        await asyncio.gather(*app.state.background_tasks)
        toucher.touch.assert_awaited_once_with(
            app.state.session_factory, session_id=user.session_id, created_at=user.created_at
        )
        save = await client.put(
            URL,
            json={"time_preference": "auto"},
            headers={"If-None-Match": "*"},
        )
        assert save.status_code == 200
        await asyncio.gather(*app.state.background_tasks)
        assert toucher.touch.await_args_list == [
            call(app.state.session_factory, session_id=user.session_id, created_at=user.created_at),
            call(app.state.session_factory, session_id=user.session_id, created_at=user.created_at),
        ]
        assert verify.await_count == 2
