"""Fair bounded worker dispatch: rounds, arrivals, locks, reclaim, concurrent sessions."""

from __future__ import annotations

import asyncio
import json
import math
import time
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from tests.compose_fixtures import seed_profile
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)


async def _seed_user_paper(session: AsyncSession) -> tuple[uuid.UUID, uuid.UUID]:
    user = await make_user(session)
    paper = await seed_profile(session, user_id=user)
    return user, paper


async def _insert_job(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    slot: str,
    run_at: datetime = NOW,
    updated_at: datetime | None = None,
    created_at: datetime | None = None,
    state: str = "pending",
    attempts: int = 0,
) -> int:
    row = await session.execute(
        text(
            "INSERT INTO jobs (kind, payload, state, run_at, attempts, max_attempts,"
            " user_id, dedupe_key, updated_at, created_at)"
            " VALUES ('compose', CAST(:payload AS jsonb), :state, :run_at, :attempts, 5,"
            " :u, :key, :updated_at, :created_at) RETURNING id"
        ),
        {
            "payload": json.dumps({"profile_id": str(profile_id), "trigger": "manual"}),
            "state": state,
            "run_at": run_at,
            "attempts": attempts,
            "u": user_id,
            "key": f"fair:{user_id}:{slot}",
            "updated_at": updated_at or run_at,
            "created_at": created_at or run_at,
        },
    )
    return int(row.scalar_one())


async def _enqueue_compose(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    slot: str,
    run_at: datetime = NOW,
) -> int:
    from app.services.jobs import enqueue_compose

    job = await enqueue_compose(
        session, user_id=user_id, profile_id=profile_id, slot=slot, now=run_at
    )
    await session.commit()
    return job


async def _row(session: AsyncSession, job_id: int) -> dict:
    row = await session.execute(
        text(
            "SELECT id, user_id, kind, state, attempts, locked_by, error, payload"
            " FROM jobs WHERE id = :id"
        ),
        {"id": job_id},
    )
    return dict(row.mappings().one())


async def _finish_turn(session: AsyncSession, claims, worker: str, now: datetime = NOW) -> None:
    from app.services.jobs import finish_job

    for claim in claims:
        assert claim.user_id is not None
        assert await finish_job(
            session,
            claim.id,
            ok=True,
            worker=worker,
            user_id=claim.user_id,
            attempt=claim.attempt,
            now=now,
        )
    await session.commit()


async def _turn(
    session: AsyncSession, *, worker: str = "turn-worker", limit: int, per_user_limit: int = 1
):
    from app.services.job_claims import claim_batch

    claims = await claim_batch(
        session, worker=worker, now=NOW, limit=limit, per_user_limit=per_user_limit
    )
    await session.commit()
    return claims


@pytest.mark.parametrize(("users", "batch", "rounds"), [(5, 4, 2), (9, 4, 3)])
async def test_continuously_eligible_users_are_served_within_ceil_rounds(
    session: AsyncSession, users: int, batch: int, rounds: int
) -> None:
    seeded: list[tuple[uuid.UUID, uuid.UUID]] = []
    for index in range(users):
        user, paper = await _seed_user_paper(session)
        seeded.append((user, paper))
        for slot in range(rounds + 1):
            await _insert_job(
                session,
                user_id=user,
                profile_id=paper,
                slot=f"{index}-{slot}",
                run_at=NOW - timedelta(minutes=10),
                updated_at=NOW - timedelta(days=1),
            )
    await session.commit()
    first_seen: dict[uuid.UUID, int] = {}
    for turn in range(1, rounds + 1):
        claims = await _turn(session, limit=batch)
        assert len(claims) == batch
        for claim in claims:
            assert claim.user_id is not None
            first_seen.setdefault(claim.user_id, turn)
        await _finish_turn(session, claims, "turn-worker")
    assert set(first_seen) == {user for user, _ in seeded}
    assert max(first_seen.values()) <= math.ceil(users / batch) == rounds


async def test_newest_arrival_is_not_starved_by_a_continuous_backlog(
    session: AsyncSession,
) -> None:
    existing: list[tuple[uuid.UUID, uuid.UUID]] = []
    for index in range(8):
        user, paper = await _seed_user_paper(session)
        existing.append((user, paper))
        for slot in range(4):
            await _insert_job(
                session,
                user_id=user,
                profile_id=paper,
                slot=f"{index}-{slot}",
                run_at=NOW - timedelta(minutes=20),
                updated_at=NOW - timedelta(days=1),
            )
    await session.commit()
    turn1 = await _turn(session, limit=4)
    await _finish_turn(session, turn1, "turn-worker")
    served_turn1 = {claim.user_id for claim in turn1}

    newest_user, newest_paper = await _seed_user_paper(session)
    for slot in range(4):
        await _insert_job(
            session,
            user_id=newest_user,
            profile_id=newest_paper,
            slot=f"new-{slot}",
            run_at=NOW,
            updated_at=NOW,
        )
    await session.commit()

    first_seen = dict.fromkeys(served_turn1, 1)
    for turn in (2, 3):
        claims = await _turn(session, limit=4)
        for claim in claims:
            assert claim.user_id is not None
            first_seen.setdefault(claim.user_id, turn)
        await _finish_turn(session, claims, "turn-worker")
    assert newest_user in first_seen
    assert first_seen[newest_user] <= math.ceil(9 / 4)
    assert set(first_seen) == {user for user, _ in existing} | {newest_user}


async def test_exhausted_and_locked_rows_do_not_consume_the_fair_batch(
    session: AsyncSession, database: Database
) -> None:
    from app.services.job_claims import claim_batch

    eligible: list[int] = []
    for index in range(5):
        user, paper = await _seed_user_paper(session)
        job_id = await _insert_job(
            session,
            user_id=user,
            profile_id=paper,
            slot=f"eligible-{index}",
            updated_at=NOW - timedelta(days=1),
        )
        eligible.append(job_id)
    exhausted_user, exhausted_paper = await _seed_user_paper(session)
    exhausted = await _insert_job(
        session,
        user_id=exhausted_user,
        profile_id=exhausted_paper,
        slot="exhausted",
        attempts=5,
        updated_at=NOW - timedelta(days=1),
    )
    await session.commit()

    async with database.session_factory() as locker:
        locked_id = eligible[0]
        await locker.execute(
            text("SELECT id FROM jobs WHERE id = :id FOR UPDATE"), {"id": locked_id}
        )
        try:
            async with database.session_factory() as claimer:
                claims = await claim_batch(
                    claimer, worker="lock-aware", now=NOW, limit=4, per_user_limit=1
                )
                await claimer.commit()
        finally:
            await locker.rollback()

    claimed = {claim.id for claim in claims}
    assert len(claims) == 4
    assert locked_id not in claimed
    assert claimed <= set(eligible[1:])
    dead = await _row(session, exhausted)
    assert dead["state"] == "dead"
    assert dead["error"]["code"] == "attempts_exhausted"

    async with database.session_factory() as next_claimer:
        more = await claim_batch(
            next_claimer, worker="lock-aware", now=NOW, limit=4, per_user_limit=1
        )
        await next_claimer.commit()
    assert locked_id in {claim.id for claim in more}


async def test_two_workers_never_duplicate_and_respect_per_user_cap(
    session: AsyncSession, database: Database
) -> None:
    from app.services.job_claims import claim_batch

    users: list[uuid.UUID] = []
    for index in range(2):
        user, paper = await _seed_user_paper(session)
        users.append(user)
        for slot in range(4):
            await _insert_job(
                session,
                user_id=user,
                profile_id=paper,
                slot=f"{index}-{slot}",
                updated_at=NOW - timedelta(days=1),
            )
    await session.commit()

    async def claim_as(worker: str):
        async with database.session_factory() as claim_session:
            claims = await claim_batch(
                claim_session, worker=worker, now=NOW, limit=4, per_user_limit=2
            )
            await claim_session.commit()
            return claims

    left, right = await asyncio.gather(claim_as("w-left"), claim_as("w-right"))
    claimed = left + right
    ids = [claim.id for claim in claimed]
    assert len(ids) == len(set(ids)) == 4
    for user in users:
        user_claims = [claim for claim in claimed if claim.user_id == user]
        assert 1 <= len(user_claims) <= 2
    async with database.session_factory() as check:
        rows = (
            (
                await check.execute(
                    text("SELECT id, state, attempts FROM jobs WHERE user_id = ANY(:users)"),
                    {"users": users},
                )
            )
            .mappings()
            .all()
        )
    for row in rows:
        if row["id"] in ids:
            assert row["state"] == "running" and row["attempts"] == 1
        else:
            assert row["state"] == "pending" and row["attempts"] == 0


async def test_crash_reap_replay_and_stale_completion_cannot_win(
    session: AsyncSession,
) -> None:
    from app.services.job_claims import claim_batch
    from app.services.jobs import STALE_RUNNING_TIMEOUT, finish_job, reap_stale_running

    user, paper = await _seed_user_paper(session)
    job_id = await _insert_job(
        session, user_id=user, profile_id=paper, slot="crash", updated_at=NOW - timedelta(days=1)
    )
    await session.commit()
    old = await claim_batch(session, worker="w-old", now=NOW, limit=1, per_user_limit=1)
    await session.commit()
    assert [claim.id for claim in old] == [job_id]

    reaped = await reap_stale_running(
        session, now=NOW + STALE_RUNNING_TIMEOUT + timedelta(seconds=1)
    )
    await session.commit()
    assert reaped == [job_id]
    assert (await _row(session, job_id))["state"] == "pending"

    later = NOW + STALE_RUNNING_TIMEOUT + timedelta(minutes=6)
    new = await claim_batch(session, worker="w-new", now=later, limit=1, per_user_limit=1)
    await session.commit()
    assert [claim.id for claim in new] == [job_id]
    assert new[0].attempt == old[0].attempt + 1
    assert not await finish_job(
        session,
        job_id,
        ok=True,
        worker="w-old",
        user_id=user,
        attempt=old[0].attempt,
        now=later,
    )
    assert await finish_job(
        session,
        job_id,
        ok=True,
        worker="w-new",
        user_id=user,
        attempt=new[0].attempt,
        now=later,
    )
    await session.commit()
    row = await _row(session, job_id)
    assert row["state"] == "succeeded" and row["locked_by"] is None


async def test_claim_batch_queries_are_bounded(database: Database, session: AsyncSession) -> None:
    from sqlalchemy import event

    from app.services.job_claims import claim_batch

    for index in range(6):
        user, paper = await _seed_user_paper(session)
        await _insert_job(
            session,
            user_id=user,
            profile_id=paper,
            slot=f"q-{index}",
            updated_at=NOW - timedelta(days=1),
        )
    await session.commit()
    statements: list[str] = []

    def capture(conn, cursor, statement, parameters, context, executemany) -> None:
        statements.append(statement)

    event.listen(database.engine.sync_engine, "before_cursor_execute", capture)
    try:
        async with database.session_factory() as claim_session:
            claims = await claim_batch(
                claim_session, worker="counter", now=NOW, limit=4, per_user_limit=1
            )
            await claim_session.commit()
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", capture)
    assert len(claims) == 4
    assert len(statements) <= 4


async def _run_tick(
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
    *,
    max_jobs: int = 4,
    max_per_user: int = 1,
) -> None:
    from app import worker
    from app.core.scheduler_policy import DEFAULT_POLICY

    monkeypatch.setattr("app.services.scheduler.schedule_due", AsyncMock(return_value=None))
    await worker.work_tick(
        database.session_factory,
        "fair-worker",
        NOW,
        plugins={},
        http=None,
        policy=DEFAULT_POLICY,
        max_jobs=max_jobs,
        max_per_user=max_per_user,
    )


def _fake_runner(
    *,
    starts: dict[int, float] | None = None,
    finishes: dict[int, float] | None = None,
    slow_job_id: int | None = None,
    slow_s: float = 0.3,
    active: list[int] | None = None,
):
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
        if active is not None:
            active[0] += 1
            active[1] = max(active[1], active[0])
        if starts is not None:
            starts[job.id] = time.monotonic()
        try:
            if job.id == slow_job_id:
                await asyncio.sleep(slow_s)
            else:
                await asyncio.sleep(0)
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
        finally:
            if finishes is not None:
                finishes[job.id] = time.monotonic()
            if active is not None:
                active[0] -= 1

    return fake


async def test_real_worker_ticks_serve_b_plus_one_users_in_ceil_rounds(
    database: Database, monkeypatch: pytest.MonkeyPatch, session: AsyncSession
) -> None:
    from app import worker

    jobs: list[int] = []
    for index in range(5):
        user, paper = await _seed_user_paper(session)
        jobs.append(
            await _enqueue_compose(
                session,
                user_id=user,
                profile_id=paper,
                slot=f"tick-{index}",
                run_at=NOW - timedelta(seconds=index),
            )
        )
    starts: dict[int, float] = {}
    finishes: dict[int, float] = {}
    active = [0, 0]
    monkeypatch.setattr(
        worker,
        "_run_compose",
        _fake_runner(starts=starts, finishes=finishes, active=active),
    )
    import app.services.job_claims as jobs_service

    original = jobs_service.claim_batch
    rounds = [0]

    async def counting(*args, **kwargs):
        claims = await original(*args, **kwargs)
        if claims:
            rounds[0] += 1
        return claims

    monkeypatch.setattr(jobs_service, "claim_batch", counting)
    await _run_tick(database, monkeypatch, max_jobs=4, max_per_user=1)
    async with database.session_factory() as check:
        states = dict(
            (
                await check.execute(
                    text("SELECT id, state FROM jobs WHERE id = ANY(:ids)"),
                    {"ids": jobs},
                )
            ).all()
        )
    assert all(states[job_id] == "succeeded" for job_id in jobs)
    assert rounds[0] == math.ceil(5 / 4)
    assert active[1] <= 4


async def test_two_users_start_in_the_same_tick(
    database: Database, monkeypatch: pytest.MonkeyPatch, session: AsyncSession
) -> None:
    from app import worker

    first_user, first_paper = await _seed_user_paper(session)
    second_user, second_paper = await _seed_user_paper(session)
    slow_user, slow_paper, fast_user, fast_paper = (
        (first_user, first_paper, second_user, second_paper)
        if first_user < second_user
        else (second_user, second_paper, first_user, first_paper)
    )
    slow_job = await _enqueue_compose(
        session, user_id=slow_user, profile_id=slow_paper, slot="slow"
    )
    fast_job = await _enqueue_compose(
        session, user_id=fast_user, profile_id=fast_paper, slot="fast"
    )
    starts: dict[int, float] = {}
    finishes: dict[int, float] = {}
    monkeypatch.setattr(
        worker,
        "_run_compose",
        _fake_runner(starts=starts, finishes=finishes, slow_job_id=slow_job, slow_s=0.3),
    )
    await _run_tick(database, monkeypatch, max_jobs=2, max_per_user=1)
    assert starts[fast_job] - starts[slow_job] < 0.15
    assert finishes[slow_job] - starts[fast_job] > 0.15
    assert finishes[fast_job] < finishes[slow_job]
