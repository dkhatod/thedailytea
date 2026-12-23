"""Shared setup for the S2-E job replay, cancel and typed-error tests."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)


async def auth_cookie(
    client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID
) -> None:
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set("tdt_session", raw)


async def paper_with_item(
    session: AsyncSession, user_id: uuid.UUID, *, alias: str = "alpha"
) -> uuid.UUID:
    profile = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias=alias)
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias=alias
    )
    await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id=f"{alias}-1",
        title="One",
        url=f"https://{alias}.example/1",
        published_at=datetime.now(UTC) - timedelta(hours=1),
        payload=None,
    )
    await session.commit()
    return profile


async def insert_job(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    state: str = "pending",
    error: object = None,
    result: object = None,
    kind: str = "compose",
    worker: str | None = None,
    attempts: int = 0,
    max_attempts: int = 5,
    slot: str | None = None,
) -> int:
    payload = json.dumps({"profile_id": str(profile_id), "trigger": "manual"})
    if error is None:
        error_text = None
    elif isinstance(error, str):
        error_text = error
    else:
        error_text = json.dumps(error)
    result_text = json.dumps(result) if result is not None else None
    locked_at = datetime.now(UTC) if worker is not None else None
    dedupe = f"compose:{user_id}:{profile_id}:{slot or uuid.uuid4()}"
    job_id = await session.scalar(
        text(
            "INSERT INTO jobs (kind, payload, state, user_id, dedupe_key, error, result,"
            " locked_by, locked_at, attempts, max_attempts, run_at)"
            " VALUES (:kind, CAST(:payload AS jsonb), :state, :u, :dedupe,"
            " CAST(:error AS jsonb), CAST(:result AS jsonb), :worker, :locked_at,"
            " :attempts, :max, now())"
            " RETURNING id"
        ),
        {
            "kind": kind,
            "payload": payload,
            "state": state,
            "u": user_id,
            "dedupe": dedupe,
            "error": error_text,
            "result": result_text,
            "worker": worker,
            "locked_at": locked_at,
            "attempts": attempts,
            "max": max_attempts,
        },
    )
    await session.commit()
    return int(job_id)


async def insert_request(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    job_id: int,
    resource_id: uuid.UUID,
    idempotency_key: str,
    digest: str = "a" * 64,
    status: int = 202,
    response: dict[str, object] | None = None,
    created_at: datetime | None = None,
    expires_at: datetime | None = None,
) -> None:
    created = created_at or datetime.now(UTC)
    expires = expires_at or created + timedelta(hours=24)
    await session.execute(
        text(
            "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
            " request_digest, response_status, response, job_id, created_at, expires_at)"
            " VALUES (:u, 'compose', :res, :key, :digest, :status,"
            " CAST(:response AS jsonb), :job, :created, :expires)"
        ),
        {
            "u": user_id,
            "res": resource_id,
            "key": idempotency_key,
            "digest": digest,
            "status": status,
            "response": json.dumps(response if response is not None else {"job_id": job_id}),
            "job": job_id,
            "created": created,
            "expires": expires,
        },
    )
    await session.commit()


async def counts(session: AsyncSession, user_id: uuid.UUID) -> tuple[int, int]:
    jobs = await session.scalar(
        text("SELECT count(*) FROM jobs WHERE user_id = :u"), {"u": user_id}
    )
    requests = await session.scalar(
        text("SELECT count(*) FROM job_requests WHERE user_id = :u"), {"u": user_id}
    )
    return int(jobs or 0), int(requests or 0)
