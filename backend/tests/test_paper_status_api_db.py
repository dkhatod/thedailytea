"""`GET /v1/profiles/{id}/status` against a real database (TASK-U0004).

Seeds the state each status is derived from (jobs through the real `enqueue`,
editions through the real composer) and checks the API reports it. The worker
heartbeat is patched: it is global, and other tests' workers would leak in.

Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text

from app.db import Database
from app.services.jobs import COMPOSE, enqueue, enqueue_compose
from tests.feeds import sign_up

pytestmark = pytest.mark.slow


@pytest.fixture(autouse=True)
def _worker_alive(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _alive(_: object) -> bool:
        return True

    monkeypatch.setattr("app.services.paper_status.worker_is_alive", _alive)


async def _paper(api: httpx.AsyncClient, users: list[str]) -> str:
    await sign_up(api, users)
    return (await api.get("/v1/profiles/default")).json()["id"]


async def _owner(database: Database, paper: str) -> uuid.UUID:
    async with database.session_factory() as s:
        return (
            await s.execute(text("SELECT user_id FROM profiles WHERE id = :p"), {"p": paper})
        ).scalar_one()


async def _scheduled_job(
    database: Database, paper: str, *, slot: datetime, state: str, error: str | None = None
) -> int:
    user_id = await _owner(database, paper)
    async with database.session_factory() as s:
        job_id = await enqueue(
            s,
            kind=COMPOSE,
            user_id=user_id,
            profile_id=uuid.UUID(paper),
            slot=slot.isoformat(),
            run_at=slot,
            payload={"trigger": "schedule", "slot": slot.isoformat()},
        )
        await s.execute(
            text("UPDATE jobs SET state = :st, last_error = :e WHERE id = :id"),
            {"st": state, "e": error, "id": job_id},
        )
        await s.commit()
    return job_id


async def _compose(database: Database, paper: str, *, now: datetime, trigger: str) -> None:
    from app.services.compose import ComposeService

    async with database.session_factory() as s:
        await ComposeService(s).compose(uuid.UUID(paper), now=now, trigger=trigger)
        await s.commit()


async def _status(api: httpx.AsyncClient, paper: str) -> dict:
    r = await api.get(f"/v1/profiles/{paper}/status")
    assert r.status_code == 200, r.text
    return r.json()


async def test_a_new_paper_has_no_status(api: httpx.AsyncClient, users: list[str]) -> None:
    paper = await _paper(api, users)
    assert await _status(api, paper) == {"status": None, "notes": []}


async def test_worker_down_is_press_stopped(
    api: httpx.AsyncClient, users: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _dead(_: object) -> bool:
        return False

    monkeypatch.setattr("app.services.paper_status.worker_is_alive", _dead)
    paper = await _paper(api, users)
    body = await _status(api, paper)
    assert body["status"] == {"kind": "paper_status", "code": "press_stopped", "params": {}}


async def test_a_due_pending_job_is_running_late(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    paper = await _paper(api, users)
    slot = datetime.now(UTC) - timedelta(minutes=3)
    await _scheduled_job(database, paper, slot=slot, state="pending")
    body = await _status(api, paper)
    assert body["status"]["code"] == "running_late"


async def test_a_job_not_yet_due_is_ignored(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    paper = await _paper(api, users)
    await _scheduled_job(
        database, paper, slot=datetime.now(UTC) + timedelta(minutes=10), state="pending"
    )
    assert (await _status(api, paper))["status"] is None


async def test_a_failed_compose_is_edition_failed(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    paper = await _paper(api, users)
    slot = datetime.now(UTC) - timedelta(hours=1)
    await _scheduled_job(database, paper, slot=slot, state="failed", error="compose_failed")
    body = await _status(api, paper)
    assert body["status"]["code"] == "edition_failed"
    assert "next_compose_at" in body["status"]["params"]


async def test_a_dead_job_is_unavailable_with_a_ref(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    paper = await _paper(api, users)
    slot = datetime.now(UTC) - timedelta(hours=1)
    job_id = await _scheduled_job(database, paper, slot=slot, state="dead", error="stale_running")
    body = await _status(api, paper)
    assert body["status"] == {
        "kind": "paper_status",
        "code": "unavailable",
        "params": {"ref": f"dead:{job_id}"},
    }


async def test_no_next_slot_is_unavailable(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    paper = await _paper(api, users)
    async with database.session_factory() as s:
        await s.execute(
            text("UPDATE profiles SET next_compose_at = NULL WHERE id = :p"), {"p": paper}
        )
        await s.commit()
    body = await _status(api, paper)
    assert body["status"]["params"] == {"ref": "no_schedule"}


async def test_a_manual_failure_is_not_a_scheduled_status(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    """The reader's own "Generate my paper" reports on the sources page."""
    paper = await _paper(api, users)
    user_id = await _owner(database, paper)
    async with database.session_factory() as s:
        job_id = await enqueue_compose(
            s,
            user_id=user_id,
            profile_id=uuid.UUID(paper),
            slot="manual",
            now=datetime.now(UTC) - timedelta(minutes=1),
        )
        await s.execute(
            text("UPDATE jobs SET state = 'failed', last_error = 'compose_failed' WHERE id = :id"),
            {"id": job_id},
        )
        await s.commit()
    assert (await _status(api, paper))["status"] is None


async def test_a_later_manual_edition_settles_a_failure(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    paper = await _paper(api, users)
    slot = datetime.now(UTC) - timedelta(hours=1)
    await _scheduled_job(database, paper, slot=slot, state="failed", error="compose_failed")
    await _compose(database, paper, now=datetime.now(UTC), trigger="manual")
    assert await _status(api, paper) == {"status": None, "notes": []}


async def test_a_catchup_edition_carries_a_note(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    paper = await _paper(api, users)
    await _compose(database, paper, now=datetime.now(UTC), trigger="catchup")
    body = await _status(api, paper)
    assert body["status"] is None
    [note] = body["notes"]
    assert note["kind"] == "edition_note"
    assert note["code"] == "catchup"
    assert note["params"]["edition_number"] == 1


async def test_another_users_paper_is_404(api: httpx.AsyncClient, users: list[str]) -> None:
    paper = await _paper(api, users)
    api.cookies.clear()
    await sign_up(api, users)
    r = await api.get(f"/v1/profiles/{paper}/status")
    assert r.status_code == 404, r.text
