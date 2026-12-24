from __future__ import annotations

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from tests.compose_fixtures import seed_profile
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401
from tests.job_api_support import auth_cookie, counts, insert_job, paper_with_item
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)


async def _seed_user_paper(session: AsyncSession) -> tuple[uuid.UUID, uuid.UUID]:
    user = await make_user(session)
    paper = await seed_profile(session, user_id=user)
    return user, paper


async def _enqueue(
    session: AsyncSession, user_id: uuid.UUID, profile_id: uuid.UUID, slot: str
) -> int:
    from app.services.job_enqueue import enqueue_compose

    job_id = await enqueue_compose(
        session, user_id=user_id, profile_id=profile_id, slot=slot, now=NOW
    )
    await session.commit()
    return job_id


def _fake_runner():
    from app.services.jobs import finish_job

    async def fake(
        session_factory,
        session,
        job,
        user_id,
        wid,
        now,
        plugins,
        http,
        lead,
        secrets_key,
        attempt,
        render=None,
        provider_apps=None,
        telemetry=None,
        *,
        policy=None,
    ):
        finished = await finish_job(
            session,
            job.id,
            ok=True,
            worker=wid,
            user_id=user_id,
            attempt=attempt,
            now=now,
        )
        await session.commit()
        return finished

    return fake


async def _states(database: Database, ids: list[int]) -> dict[int, str]:
    async with database.session_factory() as check:
        rows = await check.execute(
            text("SELECT id, state FROM jobs WHERE id = ANY(:ids)"), {"ids": ids}
        )
        return {int(row_id): str(state) for row_id, state in rows.all()}


async def _tick(
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
    *,
    max_jobs: int = 4,
    max_claims: int = 32,
    should_stop=None,
) -> None:
    from app import worker
    from app.core.scheduler_policy import DEFAULT_POLICY

    schedule = AsyncMock(return_value=None)
    monkeypatch.setattr("app.services.scheduler.schedule_due", schedule)
    monkeypatch.setattr(worker, "_run_compose", _fake_runner())
    await worker.work_tick(
        database.session_factory,
        "bounds-worker",
        NOW,
        plugins={},
        http=None,
        policy=DEFAULT_POLICY,
        max_jobs=max_jobs,
        max_claims=max_claims,
        should_stop=should_stop,
    )


async def test_stop_before_tick_claims_and_schedules_nothing(
    database: Database, monkeypatch: pytest.MonkeyPatch, session: AsyncSession
) -> None:
    from app import worker
    from app.core.scheduler_policy import DEFAULT_POLICY

    user, paper = await _seed_user_paper(session)
    job_id = await _enqueue(session, user, paper, "stopped")
    schedule = AsyncMock(return_value=None)
    monkeypatch.setattr("app.services.scheduler.schedule_due", schedule)
    monkeypatch.setattr(worker, "_run_compose", _fake_runner())
    await worker.work_tick(
        database.session_factory,
        "bounds-worker",
        NOW,
        plugins={},
        http=None,
        policy=DEFAULT_POLICY,
        should_stop=lambda: True,
    )
    assert (await _states(database, [job_id]))[job_id] == "pending"
    schedule.assert_not_awaited()


async def test_stop_mid_tick_starts_no_new_claim_and_finishes_in_flight(
    database: Database, monkeypatch: pytest.MonkeyPatch, session: AsyncSession
) -> None:
    import app.services.job_claims as claims_service

    ids: list[int] = []
    for index in range(5):
        user, paper = await _seed_user_paper(session)
        ids.append(await _enqueue(session, user, paper, f"stop-{index}"))
    flag = {"stop": False}
    original = claims_service.claim_batch
    calls = {"n": 0}

    async def stop_after_first_batch(*args, **kwargs):
        calls["n"] += 1
        claims = await original(*args, **kwargs)
        if calls["n"] == 1:
            flag["stop"] = True
        return claims

    monkeypatch.setattr(claims_service, "claim_batch", stop_after_first_batch)
    await _tick(
        database,
        monkeypatch,
        max_jobs=2,
        max_claims=10,
        should_stop=lambda: flag["stop"],
    )
    states = await _states(database, ids)
    assert calls["n"] == 1
    assert list(states.values()).count("succeeded") == 2
    assert list(states.values()).count("pending") == 3


async def test_tick_claim_cap_bounds_total_work(
    database: Database, monkeypatch: pytest.MonkeyPatch, session: AsyncSession
) -> None:
    from app import worker

    assert worker.MAX_JOBS_PER_TICK >= 1
    ids: list[int] = []
    for index in range(6):
        user, paper = await _seed_user_paper(session)
        ids.append(await _enqueue(session, user, paper, f"cap-{index}"))
    await _tick(database, monkeypatch, max_jobs=2, max_claims=3)
    states = await _states(database, ids)
    assert list(states.values()).count("succeeded") == 3
    assert list(states.values()).count("pending") == 3


async def test_post_compose_refuses_when_queue_is_saturated(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services.job_admission import AdmissionPolicy

    monkeypatch.setattr(
        "app.services.job_admission.DEFAULT_ADMISSION_POLICY",
        AdmissionPolicy(max_pending_jobs=1, max_pending_per_user=100, retry_after_s=7),
    )
    other = await make_user(session)
    other_profile = await paper_with_item(session, other, alias="other")
    await insert_job(session, user_id=other, profile_id=other_profile, state="pending")
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)

    response = await client.post(f"/v1/profiles/{profile}/editions")
    assert response.status_code == 503, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.headers["Retry-After"] == "7"
    body = response.json()
    assert body["code"] == "queue_saturated"
    assert body["category"] == "dependency"
    assert body["retryable"] is True
    assert await counts(session, user) == (0, 0)


async def test_post_compose_rate_limits_a_users_pending_jobs(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services.job_admission import AdmissionPolicy

    monkeypatch.setattr(
        "app.services.job_admission.DEFAULT_ADMISSION_POLICY",
        AdmissionPolicy(max_pending_jobs=1_000_000, max_pending_per_user=1, retry_after_s=9),
    )
    user = await make_user(session)
    existing_profile = await paper_with_item(session, user, alias="alpha")
    await insert_job(session, user_id=user, profile_id=existing_profile, state="pending")
    target_profile = await paper_with_item(session, user, alias="beta")
    await auth_cookie(client, session, user)

    response = await client.post(f"/v1/profiles/{target_profile}/editions")
    assert response.status_code == 429, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.headers["Retry-After"] == "9"
    body = response.json()
    assert body["code"] == "rate_limited"
    assert body["category"] == "rate_limit"
    assert body["retryable"] is True
    assert await counts(session, user) == (1, 0)


async def test_replay_is_not_blocked_by_admission(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services.job_admission import AdmissionPolicy

    monkeypatch.setattr(
        "app.services.job_admission.DEFAULT_ADMISSION_POLICY",
        AdmissionPolicy(max_pending_jobs=1_000_000, max_pending_per_user=100, retry_after_s=7),
    )
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)
    first = await client.post(
        f"/v1/profiles/{profile}/editions", headers={"Idempotency-Key": "replay-admission"}
    )
    assert first.status_code == 202, first.text
    monkeypatch.setattr(
        "app.services.job_admission.DEFAULT_ADMISSION_POLICY",
        AdmissionPolicy(max_pending_jobs=1_000_000, max_pending_per_user=1, retry_after_s=7),
    )
    replay = await client.post(
        f"/v1/profiles/{profile}/editions", headers={"Idempotency-Key": "replay-admission"}
    )
    assert replay.status_code == 409, replay.text
    assert replay.json()["code"] == "job_in_flight"
    assert await counts(session, user) == (1, 1)
