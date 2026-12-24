"""Idempotent job insertion: one active job per paper slot."""

from __future__ import annotations

import json
import uuid
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.job_keys import dedupe_key
from app.services.job_lifecycle import JobState, active_state_literals

# why: compose builds an edition; ingest fetches sources a lead time before · ADR-0088
COMPOSE = "compose"
INGEST = "ingest"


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
    row = await session.execute(
        text(
            "INSERT INTO jobs (kind, payload, state, run_at, user_id, dedupe_key)"  # noqa: S608
            " VALUES (:kind, :payload, :pending, :run_at, :u, :key)"
            " ON CONFLICT (dedupe_key)"
            f" WHERE (state IN ({active_state_literals()}) AND dedupe_key IS NOT NULL)"
            " DO UPDATE SET updated_at = EXCLUDED.updated_at"
            " RETURNING id, (xmax = 0) AS inserted"
        ),
        {
            "kind": kind,
            "pending": JobState.PENDING.value,
            "payload": json.dumps({"profile_id": str(profile_id), **(payload or {})}),
            "run_at": run_at,
            "u": user_id,
            "key": dedupe_key(kind, user_id, profile_id, slot),
        },
    )
    job_id, inserted = row.one()
    return int(job_id), bool(inserted)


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
