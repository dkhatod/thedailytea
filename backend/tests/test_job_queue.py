"""Job queue: enqueue, claim, finish, reap (TASK-DK0003).

**Written before the implementation** (TDD, TASK-DK0003). Marked `slow`:
`FOR UPDATE SKIP LOCKED` claiming and the partial unique dedupe index are
Postgres behaviour. The `jobs` table already exists in the baseline schema
with `state IN ('pending', 'running', 'succeeded', 'failed', 'dead')`, an
active-dedupe unique index over `dedupe_key` (pending + running), and a
stale-running reclaim index — this task adds the code around it, not the
table.

Contract:

- Enqueue is idempotent per `dedupe_key`: a second enqueue while the first is
  pending/running returns the existing job, never a duplicate.
- Exactly one worker claims a job: the claim flips pending → running in the
  same statement that locks it.
- A worker that dies mid-job leaves it `running`; the reaper re-queues it
  (incrementing `attempts`) and gives up (`dead`) at `max_attempts`.
- Every query is scoped by `user_id`.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from tests.support import make_user
from tests.test_pictures_api import _no_committed_row_leaks  # noqa: F401 - autouse fixture

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)
WORKER_A = "worker-a"
WORKER_B = "worker-b"


async def _enqueue(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    slot: str = "manual",
) -> int:
    from app.services.jobs import enqueue_compose

    job_id = await enqueue_compose(
        session, user_id=user_id, profile_id=profile_id, slot=slot, now=NOW
    )
    await session.commit()
    return job_id


async def _jobs(session: AsyncSession, user_id: uuid.UUID) -> list[dict]:
    result = await session.execute(
        text(
            "SELECT id, kind, state, dedupe_key, locked_by, attempts, last_error, result"
            " FROM jobs WHERE user_id = :u ORDER BY id"
        ),
        {"u": user_id},
    )
    return [dict(r) for r in result.mappings().all()]


async def _profile(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    from tests.compose_fixtures import seed_profile

    return await seed_profile(session, user_id=user_id)


# --- Schema ------------------------------------------------------------------


async def test_claim_source_uses_partial_index_with_generic_plan(session: AsyncSession) -> None:
    """The load-bearing fact is that the state predicate is a **literal**, not a parameter.

    A partial index's predicate is provable only when the compared value is a constant under a
    generic plan. So the invariant is two-sided, and both sides are cheap to measure: with the
    literal the partial index is reachable; with a bound parameter it is not.

    What this test does **not** claim is that the planner prefers the partial index for the
    per-user claim query. It does not, and it need not: `claim_next` filters by `user_id`, and
    `jobs_user_id_idx` is selective for that shape (measured: 5.2 tuples per scan over 78k rows,
    17k users). Asserting a cost choice made the test depend on row distribution and failed on any
    database with different data.
    """
    from app.services.job_lifecycle import JobState, transition

    claim = transition(JobState.PENDING, JobState.RUNNING)
    await session.execute(text("SET LOCAL plan_cache_mode = force_generic_plan"))
    await session.execute(text("SET LOCAL enable_seqscan = off"))

    async def plan_for(predicate: str, *, with_param: bool) -> str:
        name = "dk0167_literal" if not with_param else "dk0167_param"
        signature = "(timestamptz, text)" if with_param else "(timestamptz)"
        await session.execute(
            text(
                f"PREPARE {name} {signature} AS SELECT id FROM jobs "  # noqa: S608
                f"WHERE state = {predicate} AND run_at <= $1 "
                "AND attempts < max_attempts ORDER BY run_at, id LIMIT 1 FOR UPDATE SKIP LOCKED"
            )
        )
        try:
            args = f"now(), {claim.source_literal}" if with_param else "now()"
            rows = await session.execute(text(f"EXPLAIN EXECUTE {name} ({args})"))
            return "\n".join(rows.scalars())
        finally:
            await session.execute(text(f"DEALLOCATE {name}"))

    literal = await plan_for(claim.source_literal, with_param=False)
    assert "jobs_pending_run_at_idx" in literal, (
        "with a literal state predicate the partial index must be reachable"
    )

    parameterised = await plan_for("$2", with_param=True)  # $2: state, $1: run_at
    assert "jobs_pending_run_at_idx" not in parameterised, (
        "with a bound parameter the partial predicate is unprovable, so the index must not be used"
    )

    predicate = await session.execute(
        text(
            "SELECT pg_get_expr(indpred, indrelid) FROM pg_index i "
            "JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = 'jobs_pending_run_at_idx'"
        )
    )
    assert "pending" in (predicate.scalar() or ""), (
        "the index must still be partial on the pending state"
    )


async def test_active_graph_matches_migrated_dedupe_index(session: AsyncSession) -> None:
    import re

    from app.services.job_lifecycle import active_state_literals

    predicate = (
        await session.execute(
            text(
                "SELECT pg_get_expr(indpred, indrelid) FROM pg_index"
                " WHERE indexrelid = 'jobs_dedupe_active_uq'::regclass"
            )
        )
    ).scalar_one()
    assert set(re.findall(r"'([^']+)'", predicate)) == set(
        re.findall(r"'([^']+)'", active_state_literals())
    )


async def test_migrated_jobs_check_matches_lifecycle_states(session: AsyncSession) -> None:
    import re

    from app.services.job_lifecycle import JobState

    assert (await session.execute(text("SELECT version_num FROM alembic_version"))).scalar_one()
    definition = (
        await session.execute(
            text(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint"
                " WHERE conrelid = 'jobs'::regclass AND conname = 'jobs_state_check'"
            )
        )
    ).scalar_one()
    assert set(re.findall(r"'([^']+)'::text", definition)) == {state.value for state in JobState}


# --- Enqueue -----------------------------------------------------------------


async def test_enqueue_creates_a_pending_compose_job(session: AsyncSession) -> None:
    user = await make_user(session)
    profile = await _profile(session, user)
    job_id = await _enqueue(session, user_id=user, profile_id=profile)

    rows = await _jobs(session, user)
    assert len(rows) == 1
    assert rows[0]["id"] == job_id
    assert rows[0]["kind"] == "compose"
    assert rows[0]["state"] == "pending"
    assert rows[0]["dedupe_key"] == f"compose:{user}:{profile}:manual"


async def test_enqueue_is_idempotent_per_dedupe_key(session: AsyncSession) -> None:
    user = await make_user(session)
    profile = await _profile(session, user)
    first = await _enqueue(session, user_id=user, profile_id=profile)
    second = await _enqueue(session, user_id=user, profile_id=profile)

    rows = await _jobs(session, user)
    assert len(rows) == 1
    assert first == second


async def test_enqueue_key_is_isolated_per_user(session: AsyncSession) -> None:
    """Slice F14: the same paper+slot enqueued by two readers is two jobs,
    never the other reader's returned by ON CONFLICT."""
    user = await make_user(session)
    other = await make_user(session)
    profile = await _profile(session, user)
    first = await _enqueue(session, user_id=user, profile_id=profile)
    second = await _enqueue(session, user_id=other, profile_id=profile)
    assert first != second
    assert len(await _jobs(session, user)) == 1
    assert len(await _jobs(session, other)) == 1


async def test_enqueue_allows_a_new_job_after_the_previous_one_finished(
    session: AsyncSession,
) -> None:
    """The active-dedupe index covers pending + running only: a finished job
    frees the key for the next compose."""
    from app.services.jobs import finish_job

    user = await make_user(session)
    profile = await _profile(session, user)
    first = await _enqueue(session, user_id=user, profile_id=profile)
    claimed = await _claim(session, WORKER_A, user)
    assert claimed == first
    await finish_job(session, first, ok=True, worker=WORKER_A, user_id=user, attempt=1, now=NOW)
    await session.commit()

    second = await _enqueue(session, user_id=user, profile_id=profile)
    rows = await _jobs(session, user)
    assert len(rows) == 2
    assert second != first


async def test_enqueue_is_scoped_per_user(session: AsyncSession) -> None:
    """Another user's pending job does not block this user's enqueue."""
    user_a = await make_user(session)
    user_b = await make_user(session)
    profile_a = await _profile(session, user_a)
    profile_b = await _profile(session, user_b)
    job_a = await _enqueue(session, user_id=user_a, profile_id=profile_a)
    job_b = await _enqueue(session, user_id=user_b, profile_id=profile_b)

    assert job_a != job_b
    assert len(await _jobs(session, user_a)) == 1
    assert len(await _jobs(session, user_b)) == 1


# --- Claim ---------------------------------------------------------------------


async def _claim(session: AsyncSession, worker: str, user: uuid.UUID) -> int | None:
    from app.services.jobs import claim_next

    claim = await claim_next(session, user_id=user, worker=worker, now=NOW)
    return claim.id if claim else None


async def test_claim_flips_pending_to_running(session: AsyncSession) -> None:
    user = await make_user(session)
    profile = await _profile(session, user)
    job_id = await _enqueue(session, user_id=user, profile_id=profile)

    claimed = await _claim(session, WORKER_A, user)
    await session.commit()

    assert claimed == job_id
    rows = await _jobs(session, user)
    assert rows[0]["state"] == "running"
    assert rows[0]["locked_by"] == WORKER_A


async def test_claim_dead_letters_exhausted_jobs_and_runs_next(session: AsyncSession) -> None:
    from app.services.jobs import claim_next

    user = await make_user(session)
    profile = await _profile(session, user)
    exhausted = await _enqueue(session, user_id=user, profile_id=profile, slot="exhausted")
    eligible = await _enqueue(session, user_id=user, profile_id=profile, slot="eligible")
    await session.execute(
        text("UPDATE jobs SET attempts = max_attempts WHERE id = :id AND user_id = :u"),
        {"id": exhausted, "u": user},
    )
    await session.commit()

    claim = await claim_next(session, user_id=user, worker=WORKER_A, now=NOW)
    assert claim is not None and claim.id == eligible
    rows = {row["id"]: row for row in await _jobs(session, user)}
    assert rows[exhausted]["state"] == "dead"
    assert rows[exhausted]["last_error"] == "attempts_exhausted"
    assert rows[eligible]["state"] == "running"


async def test_exhausted_repair_is_user_scoped_and_releases_dedupe(session: AsyncSession) -> None:
    from app.services.jobs import claim_next

    user = await make_user(session)
    other_user = await make_user(session)
    profile = await _profile(session, user)
    other_profile = await _profile(session, other_user)
    exhausted = await _enqueue(session, user_id=user, profile_id=profile)
    other = await _enqueue(session, user_id=other_user, profile_id=other_profile)
    await session.execute(
        text("UPDATE jobs SET attempts = max_attempts WHERE id IN (:a, :b)"),
        {"a": exhausted, "b": other},
    )
    await session.commit()

    assert await claim_next(session, user_id=user, worker=WORKER_A, now=NOW) is None
    await session.commit()
    assert (await _jobs(session, user))[0]["state"] == "dead"
    assert (await _jobs(session, other_user))[0]["state"] == "pending"
    assert await _enqueue(session, user_id=user, profile_id=profile) != exhausted


async def test_claim_returns_none_when_nothing_is_pending(session: AsyncSession) -> None:
    user = await make_user(session)
    profile = await _profile(session, user)
    await _enqueue(session, user_id=user, profile_id=profile)
    job_id = (await _jobs(session, user))[0]["id"]
    assert await _claim(session, WORKER_A, user) == job_id
    await session.commit()
    assert await _claim(session, WORKER_A, user) is None


async def test_two_concurrent_claimers_exactly_one_wins(
    session: AsyncSession, database: Database
) -> None:
    """`FOR UPDATE SKIP LOCKED`: two workers claim the same job at the same
    instant; exactly one gets it."""
    import asyncio

    user = await make_user(session)
    profile = await _profile(session, user)
    job_id = await _enqueue(session, user_id=user, profile_id=profile)

    async def claim_as(worker: str) -> int | None:
        async with database.session_factory() as s:
            from app.services.jobs import claim_next

            result = await claim_next(s, user_id=user, worker=worker, now=NOW)
            await s.commit()
            return result.id if result else None

    a, b = await asyncio.gather(claim_as(WORKER_A), claim_as(WORKER_B))
    assert sorted(x for x in (a, b) if x is not None) == [job_id]


async def test_claim_is_scoped_per_user(session: AsyncSession) -> None:
    """Worker claiming for user B must not take user A's job."""
    user_a = await make_user(session)
    user_b = await make_user(session)
    profile_a = await _profile(session, user_a)
    profile_b = await _profile(session, user_b)
    await _enqueue(session, user_id=user_a, profile_id=profile_a)
    await _enqueue(session, user_id=user_b, profile_id=profile_b)

    claimed = await _claim(session, WORKER_A, user_b)
    await session.commit()
    rows_b = [r for r in await _jobs(session, user_b) if r["state"] == "running"]
    assert len(rows_b) == 1
    assert claimed == rows_b[0]["id"]


# --- Finish ----------------------------------------------------------------------


async def test_finish_ok_marks_the_job_succeeded(session: AsyncSession) -> None:
    from app.services.jobs import finish_job

    user = await make_user(session)
    profile = await _profile(session, user)
    job_id = await _enqueue(session, user_id=user, profile_id=profile)
    await _claim(session, WORKER_A, user)
    await finish_job(session, job_id, ok=True, worker=WORKER_A, user_id=user, attempt=1, now=NOW)
    await session.commit()

    row = (await _jobs(session, user))[0]
    assert row["state"] == "succeeded"
    assert row["locked_by"] is None


async def test_finish_failure_records_an_error_code(session: AsyncSession) -> None:
    from app.services.jobs import finish_job

    user = await make_user(session)
    profile = await _profile(session, user)
    job_id = await _enqueue(session, user_id=user, profile_id=profile)
    await _claim(session, WORKER_A, user)
    await finish_job(
        session,
        job_id,
        ok=False,
        worker=WORKER_A,
        user_id=user,
        attempt=1,
        error="compose_failed",
        now=NOW,
    )
    await session.commit()

    row = (await _jobs(session, user))[0]
    assert row["state"] == "failed"
    assert row["last_error"] == "compose_failed"


async def test_old_claim_cannot_finish_a_new_attempt_from_same_worker(
    session: AsyncSession,
) -> None:
    """Worker identity alone cannot distinguish a stale claim from a later attempt."""
    from app.services.jobs import claim_next, finish_job, reap_stale_running

    user = await make_user(session)
    profile = await _profile(session, user)
    job_id = await _enqueue(session, user_id=user, profile_id=profile)
    old_claim = await claim_next(session, user_id=user, worker=WORKER_A, now=NOW)
    assert old_claim is not None
    await session.commit()
    await reap_stale_running(session, now=NOW + timedelta(minutes=20))
    await session.commit()
    new_claim = await claim_next(
        session, user_id=user, worker=WORKER_A, now=NOW + timedelta(minutes=20)
    )
    assert new_claim is not None
    await session.commit()

    finished = await finish_job(
        session,
        job_id,
        ok=True,
        worker=WORKER_A,
        user_id=user,
        attempt=old_claim.attempt,
        now=NOW + timedelta(minutes=21),
    )
    row = next(r for r in await _jobs(session, user) if r["id"] == job_id)
    assert not finished
    assert row["state"] == "running"
    assert row["attempts"] == new_claim.attempt
    assert await finish_job(
        session,
        job_id,
        ok=True,
        worker=WORKER_A,
        user_id=user,
        attempt=new_claim.attempt,
        now=NOW + timedelta(minutes=21),
    )
    assert not await finish_job(
        session,
        job_id,
        ok=False,
        worker=WORKER_A,
        user_id=user,
        attempt=new_claim.attempt,
        now=NOW + timedelta(minutes=21),
    )
    row = next(r for r in await _jobs(session, user) if r["id"] == job_id)
    assert row["state"] == "succeeded"


async def test_finish_and_reaper_race_has_one_winner(
    session: AsyncSession, database: Database
) -> None:
    import asyncio

    from app.services.jobs import claim_next, finish_job, reap_stale_running

    user = await make_user(session)
    profile = await _profile(session, user)
    job_id = await _enqueue(session, user_id=user, profile_id=profile)
    claim = await claim_next(session, user_id=user, worker=WORKER_A, now=NOW)
    assert claim is not None
    await session.commit()

    async def finish() -> bool:
        async with database.session_factory() as s:
            won = await finish_job(
                s,
                job_id,
                ok=True,
                worker=WORKER_A,
                user_id=user,
                attempt=claim.attempt,
                now=NOW + timedelta(minutes=20),
            )
            await s.commit()
            return won

    async def reap() -> list[int]:
        async with database.session_factory() as s:
            ids = await reap_stale_running(s, now=NOW + timedelta(minutes=20))
            await s.commit()
            return ids

    finished, reaped = await asyncio.gather(finish(), reap())
    assert finished != (job_id in reaped)
    row = next(r for r in await _jobs(session, user) if r["id"] == job_id)
    assert row["state"] == ("succeeded" if finished else "pending")


async def test_finish_cannot_update_another_users_job(session: AsyncSession) -> None:
    from app.services.jobs import claim_next, finish_job

    user = await make_user(session)
    other_user = await make_user(session)
    profile = await _profile(session, user)
    job_id = await _enqueue(session, user_id=user, profile_id=profile)
    claim = await claim_next(session, user_id=user, worker=WORKER_A, now=NOW)
    assert claim is not None
    assert not await finish_job(
        session,
        job_id,
        ok=True,
        worker=WORKER_A,
        user_id=other_user,
        attempt=claim.attempt,
        now=NOW,
    )
    assert (await _jobs(session, user))[0]["state"] == "running"


# --- Stale-running reaper -----------------------------------------------------------


async def test_reaper_requeues_a_stale_running_job(session: AsyncSession) -> None:
    """A worker that died mid-compose leaves the job `running`; the reaper
    puts it back to pending and counts the attempt."""
    from app.services.jobs import reap_stale_running

    user = await make_user(session)
    profile = await _profile(session, user)
    job_id = await _enqueue(session, user_id=user, profile_id=profile)
    await _claim(session, WORKER_A, user)
    await session.commit()

    # The claim's `locked_at` is NOW; reaping at NOW + timeout finds it stale.
    timeout = timedelta(minutes=5)
    reaped = await reap_stale_running(session, now=NOW + timedelta(minutes=10), stale_after=timeout)
    await session.commit()

    assert job_id in reaped
    row = next(r for r in await _jobs(session, user) if r["id"] == job_id)
    assert row["state"] == "pending"
    assert row["attempts"] == 1
    assert row["locked_by"] is None


async def test_reaper_skips_locked_jobs_and_recovers_other_stale_work(
    session: AsyncSession, database: Database
) -> None:
    import asyncio

    from app.services.jobs import reap_stale_running

    user = await make_user(session)
    profile = await _profile(session, user)
    locked = await _enqueue(session, user_id=user, profile_id=profile, slot="locked")
    available = await _enqueue(session, user_id=user, profile_id=profile, slot="available")
    assert await _claim(session, WORKER_A, user) == locked
    assert await _claim(session, WORKER_B, user) == available
    await session.commit()

    async with database.session_factory() as locker, database.session_factory() as reaper:
        await locker.execute(
            text("SELECT id FROM jobs WHERE id = :id AND user_id = :u FOR UPDATE"),
            {"id": locked, "u": user},
        )
        try:
            recovered = await asyncio.wait_for(
                reap_stale_running(reaper, now=NOW + timedelta(minutes=20)), timeout=5
            )
            await reaper.commit()
        finally:
            await locker.rollback()

    assert available in recovered
    assert locked not in recovered


async def test_reaper_leaves_fresh_running_jobs_alone(session: AsyncSession) -> None:
    from app.services.jobs import reap_stale_running

    user = await make_user(session)
    profile = await _profile(session, user)
    await _enqueue(session, user_id=user, profile_id=profile)
    await _claim(session, WORKER_A, user)
    await session.commit()

    timeout = timedelta(minutes=5)
    reaped = await reap_stale_running(session, now=NOW + timedelta(seconds=30), stale_after=timeout)
    await session.commit()
    assert reaped == []
    assert (await _jobs(session, user))[0]["state"] == "running"


async def test_reaper_gives_up_at_max_attempts(session: AsyncSession) -> None:
    """Attempts exhausted: the job goes `dead`, not back to pending."""
    from app.services.jobs import reap_stale_running

    user = await make_user(session)
    profile = await _profile(session, user)
    job_id = await _enqueue(session, user_id=user, profile_id=profile)
    await session.execute(
        text("UPDATE jobs SET attempts = max_attempts - 1 WHERE id = :id"), {"id": job_id}
    )
    await _claim(session, WORKER_A, user)
    await session.commit()

    timeout = timedelta(minutes=5)
    reaped = await reap_stale_running(session, now=NOW + timedelta(minutes=10), stale_after=timeout)
    await session.commit()

    row = next(r for r in await _jobs(session, user) if r["id"] == job_id)
    assert row["state"] == "dead"
    assert job_id in reaped
