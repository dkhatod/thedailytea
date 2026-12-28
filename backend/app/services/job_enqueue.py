"""Idempotent job insertion: one active job per paper slot."""

from __future__ import annotations

import json
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.job_keys import dedupe_key
from app.services.job_lifecycle import JobState, active_state_literals

# why: compose builds an edition; ingest fetches sources a lead time before · ADR-0088
COMPOSE = "compose"
INGEST = "ingest"


@dataclass(frozen=True)
class JobEnqueue:
    kind: str
    user_id: uuid.UUID
    profile_id: uuid.UUID
    slot: str
    run_at: datetime
    payload: dict[str, object] | None = None


async def enqueue_many(session: AsyncSession, jobs: Sequence[JobEnqueue]) -> list[tuple[int, bool]]:
    """Enqueue every job in one idempotent insert; return (id, created) per job."""
    if not jobs:
        return []
    values: list[str] = []
    params: dict[str, object] = {"pending": JobState.PENDING.value}
    for index, job in enumerate(jobs):
        values.append(
            f"(:kind_{index}, :payload_{index}, :pending, :run_at_{index},"
            f" :user_{index}, :key_{index})"
        )
        params[f"kind_{index}"] = job.kind
        params[f"payload_{index}"] = json.dumps(
            {"profile_id": str(job.profile_id), **(job.payload or {})}
        )
        params[f"run_at_{index}"] = job.run_at
        params[f"user_{index}"] = job.user_id
        params[f"key_{index}"] = dedupe_key(job.kind, job.user_id, job.profile_id, job.slot)
    row = await session.execute(
        text(
            "INSERT INTO jobs (kind, payload, state, run_at, user_id, dedupe_key)"  # noqa: S608
            f" VALUES {', '.join(values)}"
            " ON CONFLICT (dedupe_key)"
            f" WHERE (state IN ({active_state_literals()}) AND dedupe_key IS NOT NULL)"
            " DO UPDATE SET updated_at = EXCLUDED.updated_at"
            " RETURNING id, (xmax = 0) AS inserted"
        ),
        params,
    )
    return [(int(job_id), bool(inserted)) for job_id, inserted in row.all()]


async def enqueue_row(
    session: AsyncSession,
    *,
    kind: str,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    slot: str,
    run_at: datetime,
    payload: dict[str, object] | None = None,
) -> tuple[int, bool]:
    """Enqueue `kind` for a paper's slot; return (id, whether a new row was created)."""
    rows = await enqueue_many(
        session,
        [
            JobEnqueue(
                kind=kind,
                user_id=user_id,
                profile_id=profile_id,
                slot=slot,
                run_at=run_at,
                payload=payload,
            )
        ],
    )
    return rows[0]


async def enqueue(
    session: AsyncSession,
    *,
    kind: str,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    slot: str,
    run_at: datetime,
    payload: dict[str, object] | None = None,
) -> int:
    """Enqueue a `kind` job for a paper's slot, or return the active one for its key."""
    job_id, _ = await enqueue_row(
        session,
        kind=kind,
        user_id=user_id,
        profile_id=profile_id,
        slot=slot,
        run_at=run_at,
        payload=payload,
    )
    return job_id


async def enqueue_compose_row(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    slot: str,
    now: datetime,
) -> tuple[int, bool]:
    """Enqueue a manual compose, returning (id, created) for replay status."""
    return await enqueue_row(
        session,
        kind=COMPOSE,
        user_id=user_id,
        profile_id=profile_id,
        slot=slot,
        run_at=now,
        payload={"trigger": "manual", **({"first_edition": True} if slot == "onboarding" else {})},
    )


async def enqueue_compose(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    slot: str,
    now: datetime,
) -> int:
    """Enqueue a manual compose job, or return the active one for this key."""
    job_id, _ = await enqueue_compose_row(
        session, user_id=user_id, profile_id=profile_id, slot=slot, now=now
    )
    return job_id
