"""The read path's HTTP contract (read-path-1, scout study §4.2, §7.2c, §7.2e).

Measured before this lane (read-path-scout-2026-12-17 §4.2):

- `GET /v1/editions/{id}` and `/plan` advertise an `ETag` but answer **200** to
  `If-None-Match`, so the 955 KB plan travelled again on every conditional read.
- FastAPI had no compression middleware: the 955 KB plan crossed the internal hop raw.
- `findEdition` scanned the edition list to resolve `number -> edition_id` (3+ SQL each page).

These tests pin the fixed contract: a matching `If-None-Match` answers 304 with no body
and keeps `ETag`/`Cache-Control`/`Vary`; a gzip-capable client is answered gzip on the
internal hop; and the edition is resolved by number in one route
(`GET /v1/profiles/{id}/editions/by-number/{number}`), scoped to its owner (404, never 403).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)
COOKIE = "tdt_session"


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
    client.cookies.set(COOKIE, raw)


def payload(title: str) -> dict[str, object]:
    return {
        "title": title,
        "summary": f"{title}: the harbour board met.",
        "author": "Ana Ruiz",
        "published_at": "2026-11-13T07:00:00+00:00",
        "body": [{"kind": "paragraph", "text": f"{title}: the harbour board met on Tuesday."}],
    }


async def paper_with_item(
    session: AsyncSession, *, user_id: uuid.UUID, when: datetime = NOW
) -> tuple[uuid.UUID, uuid.UUID]:
    """A curated paper with one feed entry. Returns (profile_id, source_id)."""
    profile_id = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source_id}
    )
    await session.execute(
        text("UPDATE profiles SET composer = 'curated' WHERE id = :p"), {"p": profile_id}
    )
    await link_source(
        session, user_id=user_id, profile_id=profile_id, source_id=source_id, alias="alpha"
    )
    await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id="entry-1",
        title="Harbour note",
        url="https://example.test/entry-1",
        published_at=when - timedelta(hours=1),
        payload=payload("Harbour note"),
    )
    await session.flush()
    return profile_id, source_id


async def compose_on(
    session: AsyncSession, *, profile_id: uuid.UUID, when: datetime = NOW
) -> uuid.UUID:
    """Compose and commit the next edition of an existing paper."""
    from app.services.compose import ComposeService

    edition_id = await ComposeService(session).compose(profile_id, now=when, trigger="manual")
    await session.commit()
    return edition_id


async def compose_edition(
    session: AsyncSession, *, user_id: uuid.UUID, when: datetime = NOW
) -> tuple[uuid.UUID, uuid.UUID]:
    """Compose and commit one curated edition for a fresh paper. Returns (edition, profile)."""
    profile_id, _ = await paper_with_item(session, user_id=user_id, when=when)
    edition_id = await compose_on(session, profile_id=profile_id, when=when)
    return edition_id, profile_id


async def three_editions(
    session: AsyncSession, *, user_id: uuid.UUID
) -> tuple[uuid.UUID, list[uuid.UUID]]:
    """One paper with editions 1, 2 and 3. Returns (profile, [id1, id2, id3])."""
    profile_id, _ = await paper_with_item(session, user_id=user_id)
    ids: list[uuid.UUID] = []
    for index in range(3):
        ids.append(
            await compose_on(session, profile_id=profile_id, when=NOW + timedelta(minutes=index))
        )
    return profile_id, ids


# --- Conditional reads answer 304 ----------------------------------------------------


async def test_conditional_detail_answers_304_with_no_body(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    edition_id, _ = await compose_edition(session, user_id=user)
    await auth(client, session, user)

    first = await client.get(f"/v1/editions/{edition_id}")
    assert first.status_code == 200, first.text
    etag = first.headers["etag"]
    assert etag.startswith('W/"') and etag.endswith('"'), "a weak ETag shared across codings"
    assert "private" in first.headers["cache-control"]
    assert "immutable" in first.headers["cache-control"]
    assert "accept-encoding" in first.headers.get("vary", "").lower()

    second = await client.get(f"/v1/editions/{edition_id}", headers={"if-none-match": etag})
    assert second.status_code == 304, second.text
    assert second.content == b"", "a 304 carries no body"
    assert second.headers["etag"] == etag
    assert "immutable" in second.headers["cache-control"]
    assert "accept-encoding" in second.headers.get("vary", "").lower()

    # A strong form of the same opaque tag matches too (If-None-Match compares weakly).
    strong_form = await client.get(
        f"/v1/editions/{edition_id}", headers={"if-none-match": etag[2:]}
    )
    assert strong_form.status_code == 304
    assert strong_form.content == b""

    stale = await client.get(
        f"/v1/editions/{edition_id}", headers={"if-none-match": '"some-other-body"'}
    )
    assert stale.status_code == 200
    assert stale.content, "a different validator is served the body"


async def test_conditional_plan_answers_304_with_no_body(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    edition_id, _ = await compose_edition(session, user_id=user)
    await auth(client, session, user)

    first = await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "a4"})
    assert first.status_code == 200, first.text
    etag = first.headers["etag"]
    assert "private" in first.headers["cache-control"]
    assert "immutable" in first.headers["cache-control"]
    assert "accept-encoding" in first.headers.get("vary", "").lower()

    # Measure the bytes saved: the plan is the big read (955 KB on the 60-item dev edition).
    second = await client.get(
        f"/v1/editions/{edition_id}/plan",
        params={"frame": "a4"},
        headers={"if-none-match": etag},
    )
    assert second.status_code == 304, second.text
    assert second.content == b""
    assert second.headers["etag"] == etag

    other_frame = await client.get(
        f"/v1/editions/{edition_id}/plan",
        params={"frame": "phone"},
        headers={"if-none-match": etag},
    )
    assert other_frame.status_code == 200, "another frame is another representation"


async def test_conditional_list_and_cuts_answer_304(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile, _ = await three_editions(session, user_id=user)
    await auth(client, session, user)

    listing = await client.get(f"/v1/profiles/{profile}/editions")
    assert listing.status_code == 200
    assert "private" in listing.headers["cache-control"]
    again = await client.get(
        f"/v1/profiles/{profile}/editions",
        headers={"if-none-match": listing.headers["etag"]},
    )
    assert again.status_code == 304
    assert again.content == b""

    edition_id = listing.json()["items"][0]["id"]
    cuts = await client.get(f"/v1/editions/{edition_id}/cuts")
    assert cuts.status_code == 200
    assert "private" in cuts.headers["cache-control"]
    cuts_again = await client.get(
        f"/v1/editions/{edition_id}/cuts",
        headers={"if-none-match": cuts.headers["etag"]},
    )
    assert cuts_again.status_code == 304
    assert cuts_again.content == b""


async def test_gzip_and_identity_share_one_weak_etag(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A strong validator must name the exact bytes sent; the body travels gzip or identity.

    So the shared validator is weak (RFC 9110 §8.8.3.3) and 304 matches whichever coding
    the client stored.
    """
    user = await make_user(session)
    edition_id, _ = await compose_edition(session, user_id=user)
    await auth(client, session, user)
    url = f"/v1/editions/{edition_id}/plan"

    identity = await client.get(
        url, params={"frame": "a4"}, headers={"accept-encoding": "identity"}
    )
    gzip = await client.get(url, params={"frame": "a4"}, headers={"accept-encoding": "gzip"})
    assert identity.status_code == 200 and gzip.status_code == 200
    assert identity.headers.get("content-encoding") is None
    assert gzip.headers.get("content-encoding") == "gzip"
    assert identity.headers["etag"] == gzip.headers["etag"]
    assert identity.headers["etag"].startswith('W/"')

    for headers in (
        {"accept-encoding": "identity", "if-none-match": gzip.headers["etag"]},
        {"accept-encoding": "gzip", "if-none-match": identity.headers["etag"]},
        {"accept-encoding": "gzip", "if-none-match": f'"other", {gzip.headers["etag"]}'},
        {"accept-encoding": "gzip", "if-none-match": "*"},
    ):
        conditional = await client.get(url, params={"frame": "a4"}, headers=headers)
        assert conditional.status_code == 304, headers
        assert conditional.content == b""
        assert conditional.headers["etag"] == gzip.headers["etag"]


# --- Compression on the internal hop -------------------------------------------------


async def test_the_plan_is_gzipped_when_the_client_accepts_gzip(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    edition_id, _ = await compose_edition(session, user_id=user)
    await auth(client, session, user)

    response = await client.get(
        f"/v1/editions/{edition_id}/plan",
        params={"frame": "a4"},
        headers={"accept-encoding": "gzip"},
    )
    assert response.status_code == 200, response.text
    assert response.headers.get("content-encoding") == "gzip"
    assert response.json()["page_plan"]["pages"], "the compressed body still decodes to the plan"

    # A 304 stays bodiless and still names its encoding in Vary.
    conditional = await client.get(
        f"/v1/editions/{edition_id}/plan",
        params={"frame": "a4"},
        headers={"accept-encoding": "gzip", "if-none-match": response.headers["etag"]},
    )
    assert conditional.status_code == 304
    assert conditional.headers.get("content-encoding") is None
    assert "accept-encoding" in conditional.headers.get("vary", "").lower()


# --- By-number lookup: one route, scoped to the owner ------------------------------


async def test_by_number_lookup_returns_the_edition_its_neighbours_and_the_sidebar(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile, ids = await three_editions(session, user_id=user)
    await auth(client, session, user)

    response = await client.get(f"/v1/profiles/{profile}/editions/by-number/2")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["edition"]["id"] == str(ids[1])
    assert body["edition"]["number"] == 2
    assert body["previous"]["number"] == 1
    assert body["next"]["number"] == 3
    assert [row["number"] for row in body["recent"]] == [3, 2, 1]
    assert body["has_more"] is False
    # The payload carries the mutable `recent` sidebar, so it is private and short-lived,
    # never `immutable` (a new edition must show up on the next open).
    cache_control = response.headers["cache-control"]
    assert "private" in cache_control
    assert "immutable" not in cache_control
    assert "max-age=60" in cache_control
    assert response.headers["etag"]

    conditional = await client.get(
        f"/v1/profiles/{profile}/editions/by-number/2",
        headers={"if-none-match": response.headers["etag"]},
    )
    assert conditional.status_code == 304
    assert conditional.content == b""


async def test_by_number_lookup_answers_404_for_an_unknown_number(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile, _ = await three_editions(session, user_id=user)
    await auth(client, session, user)

    response = await client.get(f"/v1/profiles/{profile}/editions/by-number/9")
    assert response.status_code == 404


async def test_by_number_lookup_is_scoped_to_the_owner(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    profile, _ = await three_editions(session, user_id=owner)
    other = await make_user(session)
    await auth(client, session, other)

    assert (await client.get(f"/v1/profiles/{profile}/editions/by-number/1")).status_code == 404


async def test_by_number_lookup_requires_a_session(client: httpx.AsyncClient) -> None:
    profile = uuid.uuid4()
    response = await client.get(f"/v1/profiles/{profile}/editions/by-number/1")
    assert response.status_code == 401
