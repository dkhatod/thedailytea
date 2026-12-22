"""`GET`/`PUT /v1/profiles/{id}/schedule` (TASK-U0003; docs/auth-and-api.md).

A paper's schedule is weekdays plus one local time. The timezone is the
account's, never the request's. Every response carries `next_compose_at`, so
the settings page and the edition page can say when the next edition comes.
Another user's paper is 404 (repo scoping).

**Written before the implementation.** Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx2 as httpx
import pytest
from sqlalchemy import text

from app.db import Database
from tests.feeds import sign_up

pytestmark = pytest.mark.slow


async def _paper(api: httpx.AsyncClient, users: list[str]) -> str:
    await sign_up(api, users)
    return (await api.get("/v1/profiles/default")).json()["id"]


async def test_a_new_paper_has_the_default_schedule_and_a_next_run(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    paper = await _paper(api, users)
    r = await api.get(f"/v1/profiles/{paper}/schedule")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["days"] == [1, 2, 3, 4, 5]
    assert body["time"] == "07:00"
    assert body["timezone"] == "UTC"  # sign_up sends no timezone
    nxt = datetime.fromisoformat(body["next_compose_at"])
    assert nxt > datetime.now(UTC)
    assert (nxt.hour, nxt.minute) == (7, 0)
    assert nxt.isoweekday() in {1, 2, 3, 4, 5}


async def test_put_stores_days_and_time_and_recomputes_next_run(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    paper = await _paper(api, users)
    async with database.session_factory() as s:
        await s.execute(
            text(
                "UPDATE users SET timezone = 'America/New_York'"
                " WHERE id = (SELECT user_id FROM profiles WHERE id = :p)"
            ),
            {"p": paper},
        )
        await s.commit()

    r = await api.put(f"/v1/profiles/{paper}/schedule", json={"days": [6, 7], "time": "09:30"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body == {**body, "days": [6, 7], "time": "09:30", "timezone": "America/New_York"}
    nxt = datetime.fromisoformat(body["next_compose_at"]).astimezone(ZoneInfo("America/New_York"))
    assert (nxt.hour, nxt.minute) == (9, 30)
    assert nxt.isoweekday() in {6, 7}
    assert nxt - datetime.now(UTC) <= timedelta(days=7)

    again = (await api.get(f"/v1/profiles/{paper}/schedule")).json()
    assert again == body


async def test_put_sorts_and_dedupes_days(api: httpx.AsyncClient, users: list[str]) -> None:
    paper = await _paper(api, users)
    r = await api.put(f"/v1/profiles/{paper}/schedule", json={"days": [5, 1, 5], "time": "06:00"})
    assert r.status_code == 200, r.text
    assert r.json()["days"] == [1, 5]


@pytest.mark.parametrize(
    "body",
    [
        {"days": [], "time": "07:00"},
        {"days": [0], "time": "07:00"},
        {"days": [8], "time": "07:00"},
        {"days": [1], "time": "7:00"},
        {"days": [1], "time": "24:00"},
        {"days": [1], "time": "07:60"},
        {"days": [1]},
        {"time": "07:00"},
        {"days": [1], "time": "07:00", "timezone": "Asia/Tokyo"},  # not the request's
        {"days": [1], "time": "07:00", "every_minutes": 60},  # no intervals
    ],
)
async def test_put_rejects_a_bad_schedule(
    api: httpx.AsyncClient, users: list[str], body: dict
) -> None:
    paper = await _paper(api, users)
    before = (await api.get(f"/v1/profiles/{paper}/schedule")).json()
    r = await api.put(f"/v1/profiles/{paper}/schedule", json=body)
    assert r.status_code == 422, r.text
    assert (await api.get(f"/v1/profiles/{paper}/schedule")).json() == before


async def test_another_users_paper_is_404(api: httpx.AsyncClient, users: list[str]) -> None:
    theirs = await _paper(api, users)
    await _paper(api, users)  # now signed in as someone else
    assert (await api.get(f"/v1/profiles/{theirs}/schedule")).status_code == 404
    r = await api.put(f"/v1/profiles/{theirs}/schedule", json={"days": [1], "time": "07:00"})
    assert r.status_code == 404


async def test_signed_out_is_401(api: httpx.AsyncClient, users: list[str]) -> None:
    paper = await _paper(api, users)
    api.cookies.clear()
    assert (await api.get(f"/v1/profiles/{paper}/schedule")).status_code == 401
