"""S2-E E1 typed Job.error at the API and queue consumers."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.job_claims import claim_batch
from app.services.job_failures import error_json
from app.services.jobs import reap_stale_running
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401 - autouse fixture
from tests.job_api_support import (
    auth_cookie,
    insert_job,
    paper_with_item,
)
from tests.support import make_user

pytestmark = pytest.mark.slow

REASON = {
    "kind": "composer",
    "code": "curated-failed",
    "params": {"stage": "compose", "error": "flow"},
}


async def test_job_status_returns_the_typed_error_object_for_every_terminal_state(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    other = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)
    cases = {
        "failed": (
            error_json("curated-failed", reason=REASON),
            {
                "code": "curated-failed",
                "category": "validation",
                "retryable": False,
                "reason": REASON,
            },
        ),
        "dead": (
            error_json("stale_running"),
            {
                "code": "stale_running",
                "category": "dependency",
                "retryable": True,
            },
        ),
        "cancelled": (
            error_json("cancelled"),
            {
                "code": "cancelled",
                "category": "cancelled",
                "retryable": False,
            },
        ),
    }
    job_id = 0
    for state, (stored, expected) in cases.items():
        job_id = await insert_job(session, user_id=user, profile_id=profile, state=state)
        await session.execute(
            text("UPDATE jobs SET error = CAST(:e AS jsonb) WHERE id = :id"),
            {"id": job_id, "e": stored},
        )
        await session.commit()
        response = await client.get(f"/v1/jobs/{job_id}")
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["status"] == state
        assert body["error"] == expected
        assert "reason" not in body

    client.cookies.clear()
    assert (await client.get(f"/v1/jobs/{job_id}")).status_code == 401
    await auth_cookie(client, session, other)
    assert (await client.get(f"/v1/jobs/{job_id}")).status_code == 404


async def test_failed_jobs_list_carries_the_typed_error_and_hides_unknown_codes(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    await auth_cookie(client, session, user)
    page_limit = await insert_job(session, user_id=user, profile_id=profile, state="failed")
    await session.execute(
        text("UPDATE jobs SET error = CAST(:e AS jsonb) WHERE id = :id"),
        {"id": page_limit, "e": error_json("edition_page_limit")},
    )
    hidden = await insert_job(session, user_id=user, profile_id=profile, state="failed")
    await session.execute(
        text("UPDATE jobs SET error = CAST(:e AS jsonb) WHERE id = :id"),
        {
            "id": hidden,
            "e": '{"code":"internal_secret","category":"internal","retryable":false}',
        },
    )
    await session.commit()

    response = await client.get("/v1/jobs/failures?limit=10")
    assert response.status_code == 200, response.text
    body = response.json()
    by_id = {item["id"]: item for item in body["items"]}
    assert by_id[page_limit]["error"] == {
        "code": "edition_page_limit",
        "category": "validation",
        "retryable": False,
    }
    assert by_id[hidden]["error"] is None
    assert "internal_secret" not in response.text

    filtered = await client.get(
        f"/v1/jobs/failures?profile_id={profile}&unresolved=true&error_code=edition_page_limit"
    )
    assert [item["id"] for item in filtered.json()["items"]] == [page_limit]


async def test_claim_repair_and_reaper_store_the_typed_error(
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    profile = await paper_with_item(session, user)
    exhausted = await insert_job(
        session,
        user_id=user,
        profile_id=profile,
        state="pending",
        attempts=5,
        max_attempts=5,
    )
    stale = await insert_job(
        session,
        user_id=user,
        profile_id=profile,
        state="running",
        worker="dead-worker",
        attempts=1,
    )
    await session.execute(
        text("UPDATE jobs SET locked_at = now() - interval '1 hour' WHERE id = :id"),
        {"id": stale},
    )
    await session.commit()

    await claim_batch(
        session, worker="w2", now=datetime(2000, 1, 1, tzinfo=UTC), limit=1, per_user_limit=1
    )
    await reap_stale_running(session, now=datetime.now(UTC))
    await session.commit()

    repaired = await session.scalar(
        text("SELECT error FROM jobs WHERE id = :id"), {"id": exhausted}
    )
    assert repaired == {"code": "attempts_exhausted", "category": "dependency", "retryable": True}
    reaped = await session.scalar(text("SELECT error FROM jobs WHERE id = :id"), {"id": stale})
    assert reaped == {"code": "stale_running", "category": "dependency", "retryable": True}
