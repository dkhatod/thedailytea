from __future__ import annotations

import random
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.job_retry import RetryPolicy
from app.db import Database
from tests.compose_fixtures import seed_profile
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)


class FixedUniform:
    def __init__(self, ratio: float) -> None:
        self.ratio = ratio

    def uniform(self, low: float, high: float) -> float:
        return low + (high - low) * self.ratio


POLICY = RetryPolicy(
    base_delay=timedelta(seconds=10),
    factor=2,
    max_delay=timedelta(seconds=20),
    deadline=timedelta(hours=1),
)


async def _seed(session: AsyncSession) -> tuple[uuid.UUID, uuid.UUID, int]:
    from app.services.jobs import enqueue_compose

    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    job_id = await enqueue_compose(
        session, user_id=user, profile_id=profile, slot="manual", now=NOW
    )
    await session.commit()
    return user, profile, job_id


async def _claim(session: AsyncSession, worker: str = "worker-a") -> int:
    from app.services.job_claims import claim_batch

    claims = await claim_batch(session, worker=worker, now=NOW, limit=1, per_user_limit=1)
    await session.commit()
    assert len(claims) == 1
    return claims[0].attempt


async def _row(session: AsyncSession, job_id: int) -> dict:
    row = await session.execute(
        text(
            "SELECT state, attempts, max_attempts, locked_by, locked_at, run_at,"
            " created_at, error, result FROM jobs WHERE id = :id"
        ),
        {"id": job_id},
    )
    return dict(row.mappings().one())


async def test_retryable_failure_requeues_with_jitter_and_keeps_typed_error(
    session: AsyncSession,
) -> None:
    from app.services.jobs import finish_job

    user, _, job_id = await _seed(session)
    attempt = await _claim(session)
    await session.execute(
        text("UPDATE jobs SET created_at = :c WHERE id = :id"), {"c": NOW, "id": job_id}
    )
    await session.commit()

    finished = await finish_job(
        session,
        job_id,
        ok=False,
        worker="worker-a",
        user_id=user,
        attempt=attempt,
        now=NOW,
        error="provider_unavailable",
        policy=POLICY,
        rng=random.Random(11),  # noqa: S311 - seeded jitter, never a secret
    )
    await session.commit()
    assert finished
    row = await _row(session, job_id)
    assert row["state"] == "pending"
    assert row["locked_by"] is None and row["locked_at"] is None
    assert row["attempts"] == attempt
    assert row["error"]["code"] == "provider_unavailable"
    assert row["error"]["category"] == "dependency"
    expected = NOW + POLICY.delay(1, random.Random(11))  # noqa: S311 - seeded jitter
    assert row["run_at"] == expected
    assert NOW <= row["run_at"] <= NOW + POLICY.max_delay


async def test_permanent_failure_is_failed_without_retry(session: AsyncSession) -> None:
    from app.services.jobs import finish_job

    user, _, job_id = await _seed(session)
    attempt = await _claim(session)
    finished = await finish_job(
        session,
        job_id,
        ok=False,
        worker="worker-a",
        user_id=user,
        attempt=attempt,
        now=NOW,
        error="compose_failed",
        policy=POLICY,
    )
    await session.commit()
    assert finished
    row = await _row(session, job_id)
    assert row["state"] == "failed"
    assert row["error"]["code"] == "compose_failed"


async def test_retryable_failure_exhausted_attempts_goes_dead(session: AsyncSession) -> None:
    from app.services.jobs import finish_job

    user, _, job_id = await _seed(session)
    await session.execute(
        text("UPDATE jobs SET max_attempts = 1, created_at = :c WHERE id = :id"),
        {"c": NOW, "id": job_id},
    )
    await session.commit()
    attempt = await _claim(session)
    assert attempt == 1
    finished = await finish_job(
        session,
        job_id,
        ok=False,
        worker="worker-a",
        user_id=user,
        attempt=attempt,
        now=NOW,
        error="stale_running",
        policy=POLICY,
    )
    await session.commit()
    assert finished
    row = await _row(session, job_id)
    assert row["state"] == "dead"
    assert row["error"]["code"] == "stale_running"


async def test_retryable_failure_past_deadline_goes_dead(session: AsyncSession) -> None:
    from app.services.jobs import finish_job

    user, _, job_id = await _seed(session)
    attempt = await _claim(session)
    await session.execute(
        text("UPDATE jobs SET created_at = :c WHERE id = :id"),
        {"c": NOW - timedelta(hours=2), "id": job_id},
    )
    await session.commit()
    finished = await finish_job(
        session,
        job_id,
        ok=False,
        worker="worker-a",
        user_id=user,
        attempt=attempt,
        now=NOW,
        error="stale_running",
        policy=POLICY,
    )
    await session.commit()
    assert finished
    row = await _row(session, job_id)
    assert row["state"] == "dead"
    assert row["error"]["code"] == "stale_running"


async def test_stale_reaper_jitters_within_policy_and_dead_letters_past_deadline(
    session: AsyncSession,
) -> None:
    from app.services.job_claims import claim_batch
    from app.services.jobs import reap_stale_running

    user, profile, first = await _seed(session)
    await _claim(session)
    await session.execute(
        text("UPDATE jobs SET created_at = :c, locked_at = :l WHERE id = :id"),
        {"c": NOW, "l": NOW - timedelta(minutes=10), "id": first},
    )
    from app.services.jobs import enqueue_compose

    second = await enqueue_compose(
        session, user_id=user, profile_id=profile, slot="second", now=NOW
    )
    await session.commit()
    claims = await claim_batch(session, worker="worker-b", now=NOW, limit=2, per_user_limit=2)
    await session.commit()
    assert second in {claim.id for claim in claims}
    await session.execute(
        text("UPDATE jobs SET created_at = :c, locked_at = :l WHERE id = :id"),
        {"c": NOW - timedelta(hours=2), "l": NOW - timedelta(minutes=10), "id": second},
    )
    await session.commit()

    reaped = await reap_stale_running(
        session,
        now=NOW + timedelta(minutes=5),
        stale_after=timedelta(minutes=5),
        policy=POLICY,
        rng=FixedUniform(0.5),
    )
    await session.commit()
    assert set(reaped) == {first, second}
    first_row = await _row(session, first)
    second_row = await _row(session, second)
    assert first_row["state"] == "pending"
    assert first_row["error"]["code"] == "stale_running"
    assert first_row["run_at"] == NOW + timedelta(minutes=5, seconds=5)
    assert second_row["state"] == "dead"
    assert second_row["error"]["code"] == "stale_running"


async def test_claim_repair_dead_letters_expired_pending_and_claims_fresh(
    session: AsyncSession,
) -> None:
    from app.services.job_claims import claim_batch

    user, profile, expired = await _seed(session)
    await session.execute(
        text("UPDATE jobs SET created_at = :c WHERE id = :id"),
        {"c": NOW - timedelta(hours=2), "id": expired},
    )
    from app.services.jobs import enqueue_compose

    fresh = await enqueue_compose(session, user_id=user, profile_id=profile, slot="fresh", now=NOW)
    await session.execute(
        text("UPDATE jobs SET created_at = :c WHERE id = :id"), {"c": NOW, "id": fresh}
    )
    await session.commit()

    claims = await claim_batch(
        session, worker="worker-c", now=NOW, limit=2, per_user_limit=2, policy=POLICY
    )
    await session.commit()
    assert [claim.id for claim in claims] == [fresh]
    expired_row = await _row(session, expired)
    assert expired_row["state"] == "dead"
    assert expired_row["error"]["code"] == "deadline_exceeded"
    assert (await _row(session, fresh))["state"] == "running"


async def test_stale_attempt_cannot_retry_after_reclaim(
    session: AsyncSession, database: Database
) -> None:
    from app.services.job_claims import claim_batch
    from app.services.jobs import finish_job, reap_stale_running

    user, _, job_id = await _seed(session)
    await _claim(session, worker="old-worker")
    await reap_stale_running(
        session,
        now=NOW + timedelta(minutes=20),
        stale_after=timedelta(minutes=5),
        policy=POLICY,
        rng=FixedUniform(0.0),
    )
    await session.commit()
    assert (await _row(session, job_id))["state"] == "pending"
    async with database.session_factory() as next_session:
        claims = await claim_batch(
            next_session,
            worker="new-worker",
            now=NOW + timedelta(minutes=20),
            limit=1,
            per_user_limit=1,
            policy=POLICY,
        )
        await next_session.commit()
    assert len(claims) == 1
    new_attempt = claims[0].attempt
    async with database.session_factory() as stale_session:
        stale = await finish_job(
            stale_session,
            job_id,
            ok=False,
            worker="old-worker",
            user_id=user,
            attempt=1,
            now=NOW + timedelta(minutes=21),
            error="stale_running",
            policy=POLICY,
        )
        await stale_session.commit()
    assert stale is False
    async with database.session_factory() as check:
        row = await _row(check, job_id)
    assert row["state"] == "running"
    assert row["attempts"] == new_attempt
