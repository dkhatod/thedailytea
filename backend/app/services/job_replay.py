"""Request replay for the compose command: one transaction, 24h TTL, safe responses."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.job_digest import compose_digest, valid_idempotency_key
from app.core.job_errors import (
    IdempotencyKeyMismatchError,
    InvalidIdempotencyKeyError,
    JobInFlightError,
)
from app.repositories.job_requests import JobRequestRecord, JobRequestRepository
from app.services.job_admission import admit_job
from app.services.job_enqueue import COMPOSE, enqueue_compose_row
from app.services.job_lifecycle import JobState, active_states
from app.services.job_status import read_job_status

REPLAY_TTL = timedelta(hours=24)


@dataclass(frozen=True)
class ComposeOutcome:
    status_code: int
    body: dict[str, object]


def _response(record: JobRequestRecord) -> dict[str, object]:
    stored = record.response
    job_id = stored.get("job_id")
    if set(stored) == {"job_id"} and isinstance(job_id, int) and not isinstance(job_id, bool):
        return {"job_id": job_id}
    return {"job_id": record.job_id}


async def _replay(
    session: AsyncSession, *, user_id: uuid.UUID, record: JobRequestRecord, digest: str
) -> ComposeOutcome:
    if record.request_digest != digest:
        raise IdempotencyKeyMismatchError()
    status = await read_job_status(session, job_id=record.job_id, user_id=user_id)
    if status is not None and JobState(status.state) in active_states():
        raise JobInFlightError()
    return ComposeOutcome(status_code=record.response_status, body=_response(record))


async def submit_compose(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    idempotency_key: str | None,
    now: datetime,
) -> ComposeOutcome:
    """Enqueue or coalesce a compose; with a key, replay the stored safe response."""
    if idempotency_key is None:
        await admit_job(session, user_id=user_id)
        job_id, created = await enqueue_compose_row(
            session, user_id=user_id, profile_id=profile_id, slot="manual", now=now
        )
        return ComposeOutcome(status_code=202 if created else 200, body={"job_id": job_id})
    if not valid_idempotency_key(idempotency_key):
        raise InvalidIdempotencyKeyError()
    digest = compose_digest(profile_id)
    requests = JobRequestRepository(session, user_id=user_id)
    record = await requests.find_for_update(
        verb=COMPOSE, resource_id=profile_id, idempotency_key=idempotency_key
    )
    if record is not None and record.expires_at > now:
        return await _replay(session, user_id=user_id, record=record, digest=digest)
    if record is not None:
        await requests.delete(verb=COMPOSE, resource_id=profile_id, idempotency_key=idempotency_key)
    await admit_job(session, user_id=user_id)
    job_id, created = await enqueue_compose_row(
        session, user_id=user_id, profile_id=profile_id, slot="manual", now=now
    )
    status_code = 202 if created else 200
    response: dict[str, object] = {"job_id": job_id}
    inserted = await requests.insert_or_ignore(
        verb=COMPOSE,
        resource_id=profile_id,
        idempotency_key=idempotency_key,
        request_digest=digest,
        response_status=status_code,
        response=response,
        job_id=job_id,
        created_at=now,
        expires_at=now + REPLAY_TTL,
    )
    if not inserted:
        winner = await requests.find_for_update(
            verb=COMPOSE, resource_id=profile_id, idempotency_key=idempotency_key
        )
        if winner is not None:
            return await _replay(session, user_id=user_id, record=winner, digest=digest)
    return ComposeOutcome(status_code=status_code, body=response)
