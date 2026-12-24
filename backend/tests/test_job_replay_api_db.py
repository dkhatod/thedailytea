"""S2-E E1 request replay: Idempotency-Key on the compose command, 24h safe replay."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.job_failures import error_json
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401 - autouse fixture
from tests.job_api_support import (
    auth_cookie,
    counts,
    insert_job,
    insert_request,
    paper_with_item,
)
from tests.support import make_user

pytestmark = pytest.mark.slow


async def _post(
    client: httpx.AsyncClient,
    profile: uuid.UUID,
    key: str | None = None,
    **kwargs: Any,
) -> httpx.Response:
    headers = {"Idempotency-Key": key} if key is not None else None
    return await client.post(f"/v1/profiles/{profile}/editions", headers=headers, **kwargs)


async def _rows(session: AsyncSession, user_id: uuid.UUID) -> list[dict[str, Any]]:
    result = await session.execute(
        text(
            "SELECT idempotency_key, request_digest, response_status, response, job_id,"
            " created_at, expires_at FROM job_requests WHERE user_id = :u"
            " ORDER BY idempotency_key"
        ),
        {"u": user_id},
    )
    return [dict(row) for row in result.mappings().all()]


async def test_same_key_in_flight_is_409_then_replays_stored_response_after_terminal(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)

    first = await _post(client, profile, "retry-1")
    assert first.status_code == 202, first.text
    job_id = first.json()["job_id"]
    (row,) = await _rows(session, user)
    assert row["job_id"] == job_id
    assert row["response_status"] == 202
    assert row["response"] == {"job_id": job_id}
    digest = str(row["request_digest"])
    assert len(digest) == 64 and digest == digest.lower()
    assert row["expires_at"] - row["created_at"] == timedelta(hours=24)

    second = await _post(client, profile, "retry-1")
    assert second.status_code == 409, second.text
    assert second.headers.get("content-type", "").startswith("application/problem+json")
    assert second.json()["code"] == "job_in_flight"
    assert int(second.headers["Retry-After"]) >= 1
    assert await counts(session, user) == (1, 1)

    await session.execute(
        text("UPDATE jobs SET state = 'succeeded' WHERE id = :id"), {"id": job_id}
    )
    await session.commit()

    third = await _post(client, profile, "retry-1")
    assert third.status_code == 202, third.text
    assert third.json() == {"job_id": job_id}
    assert await counts(session, user) == (1, 1)


async def test_replay_survives_a_failed_terminal_state(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)
    created = await _post(client, profile, "fail-replay")
    job_id = created.json()["job_id"]
    await session.execute(
        text("UPDATE jobs SET state = 'failed', error = CAST(:e AS jsonb) WHERE id = :id"),
        {"id": job_id, "e": error_json("curated-failed")},
    )
    await session.commit()
    replayed = await _post(client, profile, "fail-replay")
    assert replayed.status_code == 202
    assert replayed.json() == {"job_id": job_id}
    assert await counts(session, user) == (1, 1)


async def test_same_key_with_a_different_digest_is_409_mismatch(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    job_id = await insert_job(session, user_id=user, profile_id=profile, state="succeeded")
    await insert_request(
        session,
        user_id=user,
        job_id=job_id,
        resource_id=profile,
        idempotency_key="clash",
        digest="b" * 64,
    )
    await auth_cookie(client, session, user)

    response = await _post(client, profile, "clash")
    assert response.status_code == 409, response.text
    assert response.json()["code"] == "idempotency_key_mismatch"
    assert "Retry-After" not in response.headers
    assert await counts(session, user) == (1, 1)


async def test_expired_key_replaces_its_row_and_creates_a_new_job(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    old_job = await insert_job(session, user_id=user, profile_id=profile, state="succeeded")
    now = datetime.now(UTC)
    await insert_request(
        session,
        user_id=user,
        job_id=old_job,
        resource_id=profile,
        idempotency_key="expired",
        created_at=now - timedelta(hours=25),
        expires_at=now - timedelta(hours=1),
    )
    await auth_cookie(client, session, user)

    response = await _post(client, profile, "expired")
    assert response.status_code == 202, response.text
    new_job = response.json()["job_id"]
    assert new_job != old_job
    (row,) = await _rows(session, user)
    assert row["job_id"] == new_job
    assert row["expires_at"] > now
    assert await counts(session, user) == (2, 1)


async def test_invalid_idempotency_keys_are_422_and_store_nothing(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)

    for key in ("", "x" * 129, "bad key"):
        response = await _post(client, profile, key)
        assert response.status_code == 422, (key, response.text)
        body = response.json()
        assert body["code"] == "validation_error"
        assert body["errors"] == [
            {"field": "Idempotency-Key", "code": "invalid_idempotency_key", "pointer": None}
        ]
        if key:
            assert key not in response.text
        assert await counts(session, user) == (0, 0)


async def test_missing_key_keeps_active_coalescence_and_stores_no_replay_row(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)
    first = await _post(client, profile)
    second = await _post(client, profile)
    assert first.status_code == 202 and second.status_code == 200
    assert first.json()["job_id"] == second.json()["job_id"]
    assert await counts(session, user) == (1, 0)


async def test_different_keys_coalesce_the_active_job_with_their_own_stored_status(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)
    first = await _post(client, profile, "key-a")
    second = await _post(client, profile, "key-b")
    assert first.status_code == 202 and second.status_code == 200
    job_id = first.json()["job_id"]
    assert second.json()["job_id"] == job_id
    rows = {row["idempotency_key"]: row for row in await _rows(session, user)}
    assert rows["key-a"]["response_status"] == 202
    assert rows["key-b"]["response_status"] == 200
    assert rows["key-a"]["job_id"] == rows["key-b"]["job_id"] == job_id

    await session.execute(
        text("UPDATE jobs SET state = 'succeeded' WHERE id = :id"), {"id": job_id}
    )
    await session.commit()
    replay_a = await _post(client, profile, "key-a")
    replay_b = await _post(client, profile, "key-b")
    assert (replay_a.status_code, replay_a.json()) == (202, {"job_id": job_id})
    assert (replay_b.status_code, replay_b.json()) == (200, {"job_id": job_id})
    assert await counts(session, user) == (1, 2)


async def test_same_key_on_another_paper_or_user_is_an_independent_identity(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    other = await make_user(session)
    first_paper = await paper_with_item(session, user)
    second_paper = await paper_with_item(session, user, alias="beta")
    other_paper = await paper_with_item(session, other)
    await auth_cookie(client, session, user)
    one = await _post(client, first_paper, "shared-key")
    two = await _post(client, second_paper, "shared-key")
    client.cookies.clear()
    await auth_cookie(client, session, other)
    three = await _post(client, other_paper, "shared-key")
    assert three.status_code == 202
    assert one.status_code == 202 and two.status_code == 202
    assert len({one.json()["job_id"], two.json()["job_id"], three.json()["job_id"]}) == 3
    assert len(await _rows(session, user)) == 2
    assert len(await _rows(session, other)) == 1


async def test_concurrent_same_key_creates_one_job_and_one_request_row(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)
    responses = await asyncio.gather(
        _post(client, profile, "race-key"),
        _post(client, profile, "race-key"),
    )
    statuses = sorted(response.status_code for response in responses)
    assert statuses == [202, 409], [r.text for r in responses]
    conflicted = next(r for r in responses if r.status_code == 409)
    assert conflicted.json()["code"] == "job_in_flight"
    assert int(conflicted.headers["Retry-After"]) >= 1
    assert await counts(session, user) == (1, 1)
    state = await session.scalar(text("SELECT state FROM jobs WHERE user_id = :u"), {"u": user})
    assert state == "pending"


async def test_replay_stores_no_raw_body_or_secret_marker(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)
    marker = "SECRET_MARKER_SHOULD_NOT_STORE"
    response = await _post(client, profile, "safe-key", json={"secret": marker})
    assert response.status_code == 202, response.text
    job_id = response.json()["job_id"]
    (row,) = await _rows(session, user)
    assert row["response"] == {"job_id": job_id}
    assert set(row["response"]) == {"job_id"}
    stored = json.dumps([{k: str(v) for k, v in row.items()}], default=str)
    payload = await session.scalar(
        text("SELECT payload::text FROM jobs WHERE id = :id AND user_id = :u"),
        {"id": job_id, "u": user},
    )
    assert marker not in stored and marker not in str(payload) and marker not in response.text


async def test_foreign_profile_with_a_key_is_404_and_stores_nothing(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    other = await make_user(session)
    foreign = await paper_with_item(session, other)
    await auth_cookie(client, session, user)
    response = await _post(client, foreign, "stolen-key")
    assert response.status_code == 404, response.text
    assert await counts(session, user) == (0, 0)
    assert await counts(session, other) == (0, 0)
