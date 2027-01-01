"""The job status route reports the typed error code and its structured reason."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.services.job_failures import error_json
from tests.compose_fixtures import seed_profile
from tests.support import make_user

pytestmark = pytest.mark.slow


async def auth(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> None:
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


async def test_a_failed_job_reports_its_structured_reason(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The reader learns why a curated paper failed, not only that it did."""
    user = await make_user(session)
    await auth(client, session, user)
    profile_id = await seed_profile(session, user_id=user)
    reason = {
        "kind": "composer",
        "code": "curated-failed",
        "params": {"stage": "compose", "error": "flow"},
    }
    job_id = await session.scalar(
        text(
            "INSERT INTO jobs (user_id, kind, state, payload, error)"
            " VALUES (:u, 'compose', 'failed', CAST(:payload AS jsonb),"
            " CAST(:error AS jsonb)) RETURNING id"
        ),
        {
            "u": user,
            "payload": json.dumps({"profile_id": str(profile_id)}),
            "error": error_json("curated-failed", reason=reason),
        },
    )
    await session.commit()
    response = await client.get(f"/v1/jobs/{job_id}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "failed"
    assert body["error"] == {
        "code": "curated-failed",
        "category": "validation",
        "retryable": False,
        "reason": reason,
    }
    assert "reason" not in body


async def test_a_job_that_states_no_reason_reports_none(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Negative control: a legacy failure has a code and no structured reason."""
    user = await make_user(session)
    await auth(client, session, user)
    profile_id = await seed_profile(session, user_id=user)
    job_id = await session.scalar(
        text(
            "INSERT INTO jobs (user_id, kind, state, payload, error)"
            " VALUES (:u, 'compose', 'failed', CAST(:payload AS jsonb),"
            " CAST(:error AS jsonb)) RETURNING id"
        ),
        {
            "u": user,
            "payload": json.dumps({"profile_id": str(profile_id)}),
            "error": error_json("compose_failed"),
        },
    )
    await session.commit()
    body = (await client.get(f"/v1/jobs/{job_id}")).json()
    assert body["error"] == {
        "code": "compose_failed",
        "category": "internal",
        "retryable": False,
    }
    assert "reason" not in body
