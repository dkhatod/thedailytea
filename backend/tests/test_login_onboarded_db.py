"""Login treats an existing live paper as past first-run onboarding."""

from __future__ import annotations

import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.passwords import hash_password
from tests.support import TEST_PASSWORD

pytestmark = pytest.mark.slow


async def test_login_reports_an_existing_paper_as_onboarded(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    name = f"t{uuid.uuid4().hex[:12]}"
    users.append(name)
    await session.execute(
        text("INSERT INTO users (username, password_hash) VALUES (:u, :h)"),
        {"u": name, "h": hash_password(TEST_PASSWORD)},
    )
    await session.execute(
        text(
            "INSERT INTO papers (user_id, name, schedule)"
            ' SELECT id, \'Restored paper\', CAST(\'{"schema": 1, "days": [1, 2, 3, 4, 5],'
            ' "time": "07:00", "timezone": "UTC"}\' AS jsonb)'
            " FROM users WHERE username = :u"
        ),
        {"u": name},
    )
    await session.commit()

    r = await api.post("/v1/login", json={"username": name, "password": TEST_PASSWORD})

    assert r.status_code == 200, r.text
    assert r.json()["onboarded"] is True
