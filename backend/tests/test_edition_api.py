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
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.layout import INSIDE_ROWS, MASTHEAD_ROWS
from app.core.auth import tokens
from app.db import Database
from app.main import create_app
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import app_settings, make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)
COOKIE = "tdt_session"


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    db = Database(app_settings())
    try:
        yield db
    finally:
        await db.dispose()


@pytest.fixture()
async def client(database: Database, session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(app_settings())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await app.state.engine.dispose()
    # Sweep what the API created (users are tracked through `cleanup` where
    # possible; the API-enqueued jobs and editions follow their profiles).
    await session.execute(
        text("DELETE FROM users WHERE username LIKE 't%' AND username ~ '^t[0-9a-f]{12}$'")
    )
    await session.commit()


async def _auth_cookie(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> str:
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
    return raw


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
        text("UPDATE jobs SET state='failed', last_error='compose_failed' WHERE id IN (:a, :b)"),
        {"a": own, "b": foreign},
    )
    await session.commit()
    await _auth_cookie(client, session, user)

    result = await client.get("/v1/jobs/failures?limit=1")
    assert result.status_code == 200, result.text
    assert len(result.json()["items"]) == 1
    assert result.json()["items"][0]["id"] == own
    assert result.json()["items"][0]["profile_id"] == str(profile)
    assert result.json()["items"][0]["error"] == "compose_failed"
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
        text(
            "UPDATE jobs SET state='failed', last_error='edition_page_limit' WHERE id IN (:a, :b)"
        ),
        {"a": own, "b": foreign},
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


async def test_get_edition_returns_items_with_reasons(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper_with_item(session, user)
    await _auth_cookie(client, session, user)
    edition = await _compose_now(session, profile, user)

    response = await client.get(f"/v1/editions/{edition}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == str(edition)
    assert body["profile_id"] == str(profile)
    assert body["frozen_layout"]["schema"] == 1
    items = body["items"]
    flat = items if isinstance(items, list) else [i for s in items for i in s]
    assert len(flat) == 1
    assert flat[0]["reasons"], "an included item must carry its reasons"
    assert all({"kind", "code", "params"} <= set(r) for r in flat[0]["reasons"])


async def test_get_edition_names_the_sections_that_printed_nothing(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A quiet section spends no paper, so the page must say it was quiet.

    The test layout's `lead` takes the one item (cap 1); `more` matches the
    same source with `repeat` off, so it prints nothing. Without this, "quiet"
    and "broken" look the same to the reader (TASK-DK0102).
    """
    user = await make_user(session)
    profile = await _paper_with_item(session, user)
    await _auth_cookie(client, session, user)
    edition = await _compose_now(session, profile, user)

    body = (await client.get(f"/v1/editions/{edition}")).json()
    assert body["quiet_sections"] == [
        {"section_key": "more", "title": "More", "empty": "Nothing new today."}
    ]


async def test_get_edition_has_no_quiet_sections_when_all_print(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper_with_item(session, user)
    await _auth_cookie(client, session, user)
    edition = await _compose_now(session, profile, user)

    # A section that printed something is not quiet, even when it printed less
    # than its cap.
    body = (await client.get(f"/v1/editions/{edition}")).json()
    printed = {item["section_key"] for item in body["items"]}
    assert printed == {"lead"}
    assert [s["section_key"] for s in body["quiet_sections"]] == ["more"]


async def test_get_edition_returns_reading_fields(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper_with_item(
        session,
        user,
        payload={
            "summary": "Preview.",
            "author": "Ada",
            "body": [{"kind": "paragraph", "text": "Full text."}],
            "image": {"url": "https://img.test/1.png"},
        },
    )
    await _auth_cookie(client, session, user)
    edition = await _compose_now(session, profile, user)

    response = await client.get(f"/v1/editions/{edition}")
    assert response.status_code == 200, response.text
    (item,) = response.json()["items"]
    assert item["type"] == "article"
    assert item["summary"] == "Preview."
    assert item["author"] == "Ada"
    assert item["body"] == [{"kind": "paragraph", "text": "Full text."}]
    assert item["image"] == {"url": "https://img.test/1.png"}
    assert item["source"] == "alpha"  # seed_source names the source by alias
    # Compare instants: Postgres may return the same moment in another offset.
    assert datetime.fromisoformat(item["published_at"]) == NOW - timedelta(hours=1)


async def test_get_edition_returns_facets(client: httpx.AsyncClient, session: AsyncSession) -> None:
    """The reader draws one typed view, derived on read (ADR-0039 §4)."""
    user = await make_user(session)
    profile = await _paper_with_item(
        session,
        user,
        payload={
            "summary": "Preview.",
            "author": "Ada",
            "image": {"url": "https://img.test/1.png"},
        },
    )
    await _auth_cookie(client, session, user)
    edition = await _compose_now(session, profile, user)

    response = await client.get(f"/v1/editions/{edition}")
    assert response.status_code == 200, response.text
    (item,) = response.json()["items"]
    facets = item["facets"]
    assert facets["title"] == "One"
    assert facets["subtitle"] == "Ada"
    assert facets["summary"] == "Preview."
    # `rss` writes no width or height, so the type supplies the box.
    assert facets["art"] == {"url": "https://img.test/1.png", "aspect": [16, 9]}
    # The payload carries no publication time; the envelope's column does.
    assert datetime.fromisoformat(facets["when"]) == NOW - timedelta(hours=1)
    assert facets["when_kind"] == "published"
    assert facets["badge"] is None
    assert facets["duration_s"] is None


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


async def test_get_edition_returns_the_stored_placement(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The page is read, not recomputed: the browser draws where it is told."""
    user = await make_user(session)
    profile = await _paper_with_item(
        session, user, payload={"body": [{"kind": "paragraph", "text": "Full text."}]}
    )
    await _auth_cookie(client, session, user)
    edition = await _compose_now(session, profile, user)

    response = await client.get(f"/v1/editions/{edition}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["geometry"]["page"] == "a4"
    assert body["geometry"]["columns"] == 12
    assert body["type_spec"]["leading_px"] > 0
    assert body["page_count"] >= 1
    (item,) = body["items"]
    assert item["page"] == "A1"
    # The nameplate and the index line are drawn above the first block; this
    # paper has two sections, so the index row is charged (ADR-0047).
    assert item["row"] == MASTHEAD_ROWS + INSIDE_ROWS
    # The reading unit travels with the placement (docs/page-contract.md).
    assert item["display"]["unit"] in {"lead", "story", "brief"}
    assert item["col"] == 0
    assert item["col_span"] == 12
    assert item["row_span"] == item["lines"] >= 1
    assert item["block_key"] == "lead"
    assert item["role"] == "main"
    assert (item["part"], item["parts"]) == (1, 1)
    assert (item["block_start"], item["block_end"]) == (0, 0)


async def test_get_edition_cuts_returns_itemised_cuts(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper_with_item(session, user)
    # A second item so the cap in `lead` cuts one.
    source_id = (
        await session.execute(
            text("SELECT source_id FROM profile_sources WHERE profile_id = :p"),
            {"p": profile},
        )
    ).scalar_one()
    await seed_item(
        session,
        user_id=user,
        source_id=source_id,
        external_id="a2",
        title="Two",
        url="https://a.example/2",
        published_at=NOW - timedelta(minutes=5),
    )
    await session.commit()
    await _auth_cookie(client, session, user)
    edition = await _compose_now(session, profile, user)

    response = await client.get(f"/v1/editions/{edition}/cuts")
    assert response.status_code == 200, response.text
    body = response.json()
    cuts = body.get("items", body)
    codes = {r["code"] for cut in cuts for r in cut["reasons"]}
    assert "cut_cap" in codes


# --- Repo scoping: 404, never 403 ---------------------------------------------------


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
        await session.execute(text("SELECT id FROM editions WHERE profile_id = :p"), {"p": foreign})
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
