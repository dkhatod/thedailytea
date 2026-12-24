"""S2-E E1 cancellation: owned writer, terminal refusal and late-writer fences."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.repositories.pool import PoolRepository
from app.services.ingest_store import store_batch, version_row
from app.services.job_failures import error_json
from app.services.jobs import enqueue_compose, finish_job
from app.worker import _Job, _run_compose
from tests.compose_fixtures import seed_source
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401 - autouse fixture
from tests.job_api_support import (
    auth_cookie,
    counts,
    insert_job,
    paper_with_item,
)
from tests.support import make_user

pytestmark = pytest.mark.slow

CANCELLED = {"code": "cancelled", "category": "cancelled", "retryable": False}


async def _claim(session: AsyncSession, *, user: uuid.UUID, worker: str, now: datetime) -> Any:
    row = await session.execute(
        text(
            "UPDATE jobs SET state = 'running', locked_by = :w, locked_at = :now,"
            " attempts = attempts + 1 WHERE id = ("
            " SELECT id FROM jobs WHERE user_id = :u AND state = 'pending'"
            " ORDER BY id DESC LIMIT 1) RETURNING id, attempts"
        ),
        {"w": worker, "now": now, "u": user},
    )
    job_id, attempts = row.one()
    return SimpleNamespace(id=int(job_id), attempt=int(attempts), user_id=user)


async def _job_row(session: AsyncSession, job_id: int) -> dict[str, object]:
    row = await session.execute(
        text(
            "SELECT state, error, result, locked_by, locked_at, attempts FROM jobs WHERE id = :id"
        ),
        {"id": job_id},
    )
    return dict(row.mappings().one())


async def _enqueue_pending(
    session: AsyncSession, client: httpx.AsyncClient, user: uuid.UUID, profile: uuid.UUID
) -> int:
    await auth_cookie(client, session, user)
    response = await client.post(f"/v1/profiles/{profile}/editions")
    assert response.status_code == 202, response.text
    return int(response.json()["job_id"])


async def test_cancel_pending_job_is_owned_idempotent_and_typed(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    job_id = await _enqueue_pending(session, client, user, profile)

    first = await client.post(f"/v1/jobs/{job_id}/cancel")
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["status"] == "cancelled"
    assert body["error"] == CANCELLED
    row = await _job_row(session, job_id)
    assert row["state"] == "cancelled"
    assert row["error"] == CANCELLED
    assert row["locked_by"] is None and row["locked_at"] is None and row["result"] is None

    second = await client.post(f"/v1/jobs/{job_id}/cancel")
    assert second.status_code == 200
    assert second.json() == body
    assert await counts(session, user) == (1, 0)

    status = await client.get(f"/v1/jobs/{job_id}")
    assert status.status_code == 200
    assert status.json() == body


async def test_cancel_running_job_fences_the_old_worker_finish(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    job_id = await _enqueue_pending(session, client, user, profile)
    now = datetime.now(UTC)
    claimed = await _claim(session, user=user, worker="w1", now=now)
    assert claimed.id == job_id and claimed.attempt == 1
    await session.commit()

    response = await client.post(f"/v1/jobs/{job_id}/cancel")
    assert response.status_code == 200, response.text
    row = await _job_row(session, job_id)
    assert row["state"] == "cancelled"
    assert row["error"] == CANCELLED
    assert row["locked_by"] is None and row["locked_at"] is None

    for ok in (True, False):
        finished = await finish_job(
            session,
            job_id,
            ok=ok,
            worker="w1",
            user_id=user,
            attempt=1,
            now=datetime.now(UTC),
            error=error_json("compose_failed") if not ok else None,
            result={"edition_id": str(uuid.uuid4())} if ok else None,
        )
        assert finished is False
        await session.commit()
        row = await _job_row(session, job_id)
        assert row["state"] == "cancelled"
        assert row["error"] == CANCELLED
        assert row["result"] is None


async def test_cancel_terminal_job_is_refused_and_never_relabelled(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)
    for state in ("succeeded", "failed", "dead"):
        job_id = await insert_job(
            session,
            user_id=user,
            profile_id=profile,
            state=state,
            error=error_json("compose_failed") if state != "succeeded" else None,
            result={"edition_id": str(uuid.uuid4())} if state == "succeeded" else None,
        )
        response = await client.post(f"/v1/jobs/{job_id}/cancel")
        assert response.status_code == 409, (state, response.text)
        assert response.json()["code"] == "job_not_cancellable"
        row = await _job_row(session, job_id)
        assert row["state"] == state


async def test_cancel_foreign_or_missing_is_404_and_unauthenticated_is_401(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    other = await make_user(session)
    mine = await paper_with_item(session, user)
    foreign = await paper_with_item(session, other)
    job_id = await insert_job(session, user_id=user, profile_id=mine)
    foreign_job = await insert_job(session, user_id=other, profile_id=foreign)
    await auth_cookie(client, session, user)

    for target in (foreign_job, 999_999_999):
        response = await client.post(f"/v1/jobs/{target}/cancel")
        assert response.status_code == 404, response.text
    assert (await _job_row(session, foreign_job))["state"] == "pending"
    assert (await _job_row(session, job_id))["state"] == "pending"

    client.cookies.clear()
    assert (await client.post(f"/v1/jobs/{job_id}/cancel")).status_code == 401
    assert (await _job_row(session, job_id))["state"] == "pending"


async def test_cancelling_a_running_job_before_publication_writes_nothing(
    client: httpx.AsyncClient,
    session: AsyncSession,
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services.compose import ComposeService

    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)
    now = datetime.now(UTC)
    job_id = await enqueue_compose(
        session, user_id=user, profile_id=profile, slot="manual", now=now
    )
    await session.commit()
    claimed = await _claim(session, user=user, worker="worker-c", now=now)
    assert claimed.id == job_id
    await session.commit()
    cancel_statuses: list[int] = []
    real = ComposeService.compose

    async def cancel_then_compose(self: ComposeService, profile_id: uuid.UUID, **kwargs: Any):
        response = await client.post(f"/v1/jobs/{job_id}/cancel")
        cancel_statuses.append(response.status_code)
        return await real(self, profile_id, **kwargs)

    monkeypatch.setattr(ComposeService, "compose", cancel_then_compose)
    job = _Job(job_id, "compose", profile, "manual", None)
    async with database.session_factory() as worker_session:
        await _run_compose(
            database.session_factory,
            worker_session,
            job,
            user,
            "worker-c",
            now,
            None,
            None,
            timedelta(),
            None,
            1,
        )

    assert cancel_statuses == [200]
    async with database.session_factory() as check:
        assert (
            await check.scalar(
                text("SELECT count(*) FROM editions WHERE user_id = :u"), {"u": user}
            )
        ) == 0
        assert (
            await check.scalar(
                text(
                    "SELECT count(*) FROM publication_requests WHERE user_id = :u"
                    " AND request_key = :k"
                ),
                {"u": user, "k": f"job:{job_id}"},
            )
        ) == 0
        row = await _job_row(check, job_id)
        assert row["state"] == "cancelled"
        assert row["error"] == CANCELLED
        assert row["result"] is None


async def test_cancel_waits_for_an_uncommitted_publication_and_then_refuses(
    client: httpx.AsyncClient,
    session: AsyncSession,
    database: Database,
) -> None:
    from app.services.compose import ComposeService

    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)
    now = datetime.now(UTC)
    job_id = await enqueue_compose(
        session, user_id=user, profile_id=profile, slot="manual", now=now
    )
    await session.commit()
    claimed = await _claim(session, user=user, worker="worker-u", now=now)
    assert claimed.id == job_id
    await session.commit()
    async with database.session_factory() as publisher:
        edition = await ComposeService(publisher).compose(
            profile,
            user_id=user,
            now=now,
            trigger="manual",
            request_key=f"job:{job_id}",
            fence=(job_id, "worker-u", claimed.attempt),
        )
        task = asyncio.create_task(client.post(f"/v1/jobs/{job_id}/cancel"))
        await asyncio.sleep(0.2)
        assert not task.done()
        await publisher.commit()
    response = await asyncio.wait_for(task, timeout=5)
    assert response.status_code == 409, response.text
    assert response.json()["code"] == "job_not_cancellable"
    async with database.session_factory() as check:
        assert (
            await check.scalar(
                text(
                    "SELECT edition_id FROM publication_requests"
                    " WHERE user_id = :u AND request_key = :k"
                ),
                {"u": user, "k": f"job:{job_id}"},
            )
        ) == edition
        assert (await _job_row(check, job_id))["state"] == "running"


async def test_cancel_refuses_a_job_whose_publication_committed(
    client: httpx.AsyncClient,
    session: AsyncSession,
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import jobs as jobs_module

    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)
    now = datetime.now(UTC)
    job_id = await enqueue_compose(
        session, user_id=user, profile_id=profile, slot="manual", now=now
    )
    await session.commit()
    claimed = await _claim(session, user=user, worker="worker-p", now=now)
    assert claimed.id == job_id
    await session.commit()

    async def lose_finish(*_args: object, **_kwargs: object) -> bool:
        return False

    original = jobs_module.finish_job
    monkeypatch.setattr("app.services.jobs.finish_job", lose_finish)
    job = _Job(job_id, "compose", profile, "manual", None)
    async with database.session_factory() as worker_session:
        await _run_compose(
            database.session_factory,
            worker_session,
            job,
            user,
            "worker-p",
            now,
            None,
            None,
            timedelta(),
            None,
            1,
        )
    monkeypatch.setattr("app.services.jobs.finish_job", original)

    response = await client.post(f"/v1/jobs/{job_id}/cancel")
    assert response.status_code == 409, response.text
    assert response.json()["code"] == "job_not_cancellable"
    async with database.session_factory() as check:
        assert (
            await check.scalar(
                text("SELECT count(*) FROM editions WHERE user_id = :u"), {"u": user}
            )
        ) == 1
        assert (await _job_row(check, job_id))["state"] == "running"


async def test_cancel_refuses_a_reaped_pending_job_whose_publication_committed(
    client: httpx.AsyncClient,
    session: AsyncSession,
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import jobs as jobs_module
    from app.services.jobs import reap_stale_running

    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)
    now = datetime.now(UTC)
    job_id = await enqueue_compose(
        session, user_id=user, profile_id=profile, slot="manual", now=now
    )
    await session.commit()
    claimed = await _claim(session, user=user, worker="worker-r", now=now)
    assert claimed.id == job_id
    await session.commit()

    async def lose_finish(*_args: object, **_kwargs: object) -> bool:
        return False

    original = jobs_module.finish_job
    monkeypatch.setattr("app.services.jobs.finish_job", lose_finish)
    job = _Job(job_id, "compose", profile, "manual", None)
    async with database.session_factory() as worker_session:
        await _run_compose(
            database.session_factory,
            worker_session,
            job,
            user,
            "worker-r",
            now,
            None,
            None,
            timedelta(),
            None,
            1,
        )
    monkeypatch.setattr("app.services.jobs.finish_job", original)

    async with database.session_factory() as reaper:
        reaped = await reap_stale_running(reaper, now=now + timedelta(minutes=20))
        await reaper.commit()
    assert job_id in reaped
    async with database.session_factory() as check:
        row = await _job_row(check, job_id)
        assert row["state"] == "pending"
        assert row["attempts"] == 1
        assert (
            await check.scalar(
                text("SELECT count(*) FROM editions WHERE user_id = :u"), {"u": user}
            )
        ) == 1
        assert (
            await check.scalar(
                text(
                    "SELECT count(*) FROM publication_requests WHERE user_id = :u"
                    " AND request_key = :k"
                ),
                {"u": user, "k": f"job:{job_id}"},
            )
        ) == 1

    response = await client.post(f"/v1/jobs/{job_id}/cancel")
    assert response.status_code == 409, response.text
    assert response.json()["code"] == "job_not_cancellable"
    async with database.session_factory() as check:
        row = await _job_row(check, job_id)
        assert row["state"] == "pending"
        assert row["error"] != CANCELLED
        assert row["result"] is None


async def test_ingest_store_fence_requires_a_current_claim_and_rejects_a_cancelled_one(
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    source = await seed_source(session, user_id=user, alias="fence")
    raw = {
        "external_id": "fence-1",
        "type": "article",
        "schema_version": 1,
        "title": "One",
        "url": "https://fence.example/1",
        "payload": {},
        "published_at": None,
    }
    rows = [version_row(raw)]
    fetched_at = datetime.now(UTC)

    running = await insert_job(
        session, user_id=user, profile_id=user, state="running", worker="w1", attempts=1
    )
    pool = PoolRepository(session, user_id=user)
    written = await store_batch(pool, source, rows, fetched_at, fence=(running, "w1", 1))
    await session.commit()
    assert written == 1

    cancelled = await insert_job(
        session, user_id=user, profile_id=user, state="cancelled", error=CANCELLED
    )
    late = version_row({**raw, "external_id": "fence-2", "url": "https://fence.example/2"})
    written_late = await store_batch(
        PoolRepository(session, user_id=user),
        source,
        [late],
        fetched_at,
        fence=(cancelled, "w1", 1),
    )
    await session.commit()
    assert written_late == 0
    versions = await session.scalar(
        text("SELECT count(*) FROM item_versions WHERE user_id = :u"), {"u": user}
    )
    assert versions == 1


async def test_ingest_store_holds_the_job_row_lock_so_cancellation_serializes(
    session: AsyncSession, database: Database
) -> None:
    user = await make_user(session)
    source = await seed_source(session, user_id=user, alias="serial")
    raw = {
        "external_id": "serial-1",
        "type": "article",
        "schema_version": 1,
        "title": "One",
        "url": "https://serial.example/1",
        "payload": {},
        "published_at": None,
    }
    job_id = await insert_job(
        session, user_id=user, profile_id=user, state="running", worker="w1", attempts=1
    )

    async def cancel_writer() -> int:
        async with database.session_factory() as other:
            result = await other.execute(
                text(
                    "UPDATE jobs SET state = 'cancelled', locked_by = NULL, locked_at = NULL"
                    " WHERE id = :id"
                ),
                {"id": job_id},
            )
            await other.commit()
            return int(getattr(result, "rowcount", 0) or 0)

    async with database.session_factory() as store:
        written = await store_batch(
            PoolRepository(store, user_id=user),
            source,
            [version_row(raw)],
            datetime.now(UTC),
            fence=(job_id, "w1", 1),
        )
        assert written == 1
        task = asyncio.create_task(cancel_writer())
        await asyncio.sleep(0.2)
        assert not task.done(), "cancellation must wait for the ingest store transaction"
        await store.commit()
    assert await asyncio.wait_for(task, timeout=5) == 1
    row = await _job_row(session, job_id)
    assert row["state"] == "cancelled"
    versions = await session.scalar(
        text("SELECT count(*) FROM item_versions WHERE user_id = :u"), {"u": user}
    )
    assert versions == 1
