"""Edition API (docs/auth-and-api.md §4; TASK-DK0003).

**Written before the implementation** (TDD, TASK-DK0003). Marked `slow`:
the endpoints write and read through a real Postgres.

Contract under test:

- `POST /v1/profiles/{id}/editions` enqueues a compose: 202 with a `job_id`.
  Idempotent while a compose is pending/running: 200 with the same id.
- `GET /v1/jobs/{job_id}` returns `{status, error}` for the caller's own jobs.
- Edition reads are immutable: long-lived `private` cache + ETag.
- Repo scoping: another user's profile, edition or job is 404, never 403.
- Unauthenticated requests are 401.

Auth: a session cookie (`tdt_session`) minted the same way the login flow
does — a `sessions` row keyed on the token digest. The login/logout PR
(#7) lands the endpoint; the cookie contract is what these tests pin.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.services.job_failures import error_json
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401 - autouse fixture
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)
COOKIE = "tdt_session"


async def _auth_cookie(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID):
    """Mint a session the way login does: token digest in `sessions`, raw
    token on the client's cookie jar."""
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        # Expires on the *real* clock: `NOW` is a fixed compose timestamp,
        # so `NOW + 1d` went stale and every request 401'd (session_expired).
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)


async def _paper_with_item(
    session: AsyncSession,
    user_id: uuid.UUID,
    payload: dict[str, object] | None = None,
) -> uuid.UUID:
    """A profile with one linked source and one fresh item. Returns the id."""
    profile = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias="alpha"
    )
    await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id="a1",
        title="One",
        url="https://a.example/1",
        published_at=NOW - timedelta(hours=1),
        payload=payload,
    )
    await session.commit()
    return profile


# --- Trigger -----------------------------------------------------------------


async def test_post_editions_returns_202_with_a_job_id(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper_with_item(session, user)
    await _auth_cookie(client, session, user)

    response = await client.post(f"/v1/profiles/{profile}/editions")
    assert response.status_code == 202, response.text
    body = response.json()
    assert "job_id" in body


async def test_post_editions_is_idempotent_while_a_compose_is_pending(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper_with_item(session, user)
    await _auth_cookie(client, session, user)

    first = await client.post(f"/v1/profiles/{profile}/editions")
    second = await client.post(f"/v1/profiles/{profile}/editions")
    assert first.status_code == 202
    assert second.status_code == 200
    assert first.json()["job_id"] == second.json()["job_id"]


async def test_post_editions_requires_authentication(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper_with_item(session, user)
    response = await client.post(f"/v1/profiles/{profile}/editions")
    assert response.status_code == 401


# --- Job status ------------------------------------------------------------------


async def test_recent_failed_jobs_are_bounded_and_scoped(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    from app.services.jobs import enqueue_compose

    user = await make_user(session)
    other = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    other_profile = await seed_profile(session, user_id=other)
    own = await enqueue_compose(session, user_id=user, profile_id=profile, slot="one", now=NOW)
    foreign = await enqueue_compose(
        session, user_id=other, profile_id=other_profile, slot="two", now=NOW
    )
    await session.execute(
        text("UPDATE jobs SET state='failed', error = CAST(:e AS jsonb) WHERE id IN (:a, :b)"),
        {"a": own, "b": foreign, "e": error_json("compose_failed")},
    )
    await session.commit()
    await _auth_cookie(client, session, user)

    result = await client.get("/v1/jobs/failures?limit=1")
    assert result.status_code == 200, result.text
    assert len(result.json()["items"]) == 1
    assert result.json()["items"][0]["id"] == own
    assert result.json()["items"][0]["profile_id"] == str(profile)
    assert result.json()["items"][0]["error"] == {
        "code": "compose_failed",
        "category": "internal",
        "retryable": False,
    }
    all_items = (await client.get("/v1/jobs/failures?limit=100")).json()["items"]
    assert [item["id"] for item in all_items] == [own]
    assert (await client.get("/v1/jobs/failures?limit=101")).status_code == 422
    client.cookies.clear()
    assert (await client.get("/v1/jobs/failures")).status_code == 401


async def test_unresolved_page_limit_failures_are_scoped_and_clear_after_success(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    from app.services.jobs import enqueue_compose

    user = await make_user(session)
    other = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    foreign_profile = await seed_profile(session, user_id=other)
    own = await enqueue_compose(session, user_id=user, profile_id=profile, slot="limit", now=NOW)
    foreign = await enqueue_compose(
        session, user_id=other, profile_id=foreign_profile, slot="foreign", now=NOW
    )
    await session.execute(
        text("UPDATE jobs SET state='failed', error = CAST(:e AS jsonb) WHERE id IN (:a, :b)"),
        {"a": own, "b": foreign, "e": error_json("edition_page_limit")},
    )
    await session.commit()
    await _auth_cookie(client, session, user)
    query = f"?profile_id={profile}&unresolved=true&error_code=edition_page_limit"
    result = await client.get(f"/v1/jobs/failures{query}")
    assert result.status_code == 200
    assert [item["id"] for item in result.json()["items"]] == [own]
    foreign_result = await client.get(
        f"/v1/jobs/failures?profile_id={foreign_profile}&unresolved=true&error_code=edition_page_limit"
    )
    assert foreign_result.status_code == 404

    success = await enqueue_compose(
        session, user_id=user, profile_id=profile, slot="success", now=NOW
    )
    await session.execute(text("UPDATE jobs SET state='succeeded' WHERE id=:id"), {"id": success})
    await session.commit()
    assert (await client.get(f"/v1/jobs/failures{query}")).json()["items"] == []


async def test_get_job_returns_status_for_its_owner(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper_with_item(session, user)
    await _auth_cookie(client, session, user)

    created = await client.post(f"/v1/profiles/{profile}/editions")
    job_id = created.json()["job_id"]

    response = await client.get(f"/v1/jobs/{job_id}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] in {"pending", "running", "succeeded", "failed", "dead"}
    assert "error" in body


# --- Edition reads -----------------------------------------------------------------


async def _compose_now(session: AsyncSession, profile_id: uuid.UUID, user: uuid.UUID) -> uuid.UUID:
    """Run the compose synchronously so the read endpoints have data."""
    from app.services.compose import ComposeService

    edition = await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")
    await session.commit()
    return edition


async def test_get_editions_lists_newest_first_with_cache_headers(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper_with_item(session, user)
    await _auth_cookie(client, session, user)
    edition = await _compose_now(session, profile, user)

    response = await client.get(f"/v1/profiles/{profile}/editions")
    assert response.status_code == 200, response.text
    assert "private" in response.headers.get("cache-control", "")
    assert response.headers.get("etag")
    body = response.json()
    editions = body.get("items", body)
    assert len(editions) == 1
    assert editions[0]["id"] == str(edition)
    assert editions[0]["number"] == 1


async def test_get_edition_returns_identity_fields(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The reader attaches by item_id and anchors marks by item_version_id."""
    user = await make_user(session)
    profile = await _paper_with_item(session, user)
    await _auth_cookie(client, session, user)
    edition = await _compose_now(session, profile, user)

    response = await client.get(f"/v1/editions/{edition}")
    assert response.status_code == 200, response.text
    (item,) = response.json()["items"]
    assert item["item_id"], "an included item must expose its item_id"
    assert item["item_version_id"], "an included item must expose its item_version_id"
    # Both resolve as UUIDs; the reader refuses to mark without the version.
    uuid.UUID(item["item_id"])
    uuid.UUID(item["item_version_id"])


async def _foreign_profile(session: AsyncSession) -> tuple[uuid.UUID, uuid.UUID]:
    """(other_user, other_user's profile with a composed edition)."""
    other = await make_user(session)
    profile = await _paper_with_item(session, other)
    await _compose_now(session, profile, other)
    return other, profile


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "/editions"),
        ("GET", "/editions"),
    ],
)
async def test_other_users_profile_is_404(
    client: httpx.AsyncClient, session: AsyncSession, method: str, path: str
) -> None:
    user = await make_user(session)
    await _auth_cookie(client, session, user)
    _other, foreign = await _foreign_profile(session)

    if method == "POST":
        response = await client.post(f"/v1/profiles/{foreign}{path}")
    else:
        response = await client.get(f"/v1/profiles/{foreign}{path}")
    assert response.status_code == 404, response.text


async def test_other_users_edition_is_404(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await make_user(session)
    await _auth_cookie(client, session, user)
    _other, foreign = await _foreign_profile(session)
    edition = (
        await session.execute(text("SELECT id FROM editions WHERE paper_id = :p"), {"p": foreign})
    ).scalar_one()

    for path in (f"/v1/editions/{edition}", f"/v1/editions/{edition}/cuts"):
        response = await client.get(path)
        assert response.status_code == 404, response.text


async def test_other_users_job_is_404(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await make_user(session)
    other, foreign = await _foreign_profile(session)
    await _auth_cookie(client, session, other)  # act as the owner first
    created = await client.post(f"/v1/profiles/{foreign}/editions")
    job_id = created.json()["job_id"]

    await _auth_cookie(client, session, user)  # then as a stranger
    response = await client.get(f"/v1/jobs/{job_id}")
    assert response.status_code == 404, response.text
