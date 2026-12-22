"""Account mutations against real PostgreSQL, never SQLite."""

import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.errors import UsernameTakenError
from app.services.account import get_account, update_account
from tests.feeds import sign_up
from tests.support import make_user

pytestmark = pytest.mark.slow


async def test_account_api_updates_account_and_paper_timezone(api: httpx.AsyncClient, users):
    uid = await sign_up(api, users)
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    before = await api.get("/v1/account")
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
    result = await api.patch(
        "/v1/account", json={"username": name.upper(), "timezone": "Asia/Tokyo"}
    )
    assert result.status_code == 200, result.text
    assert result.json()["username"] == name
    assert result.json()["timezone"] == "Asia/Tokyo"
    schedule = (await api.get(f"/v1/profiles/{paper}/schedule")).json()
    assert schedule["timezone"] == "Asia/Tokyo"
    local = datetime.fromisoformat(schedule["next_compose_at"]).astimezone(ZoneInfo("Asia/Tokyo"))
    assert (local.hour, local.minute) == (7, 0)
    for value in [{"username": "admin"}, {"timezone": "not/a/zone"}, {"role": "admin"}]:
        assert (await api.patch("/v1/account", json=value)).status_code == 422
    assert (await api.get("/v1/account")).json() == result.json()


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
