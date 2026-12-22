"""The by-number lookup contract on hand-authored PostgreSQL rows."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from tests.compose_fixtures import seed_profile
from tests.edition_lookup_fixtures import (
    COOKIE,
    NOW,
    assert_summary,
    auth,
    domain_statements,
    seed_cut,
    seed_edition,
    seed_placement,
    seed_versions,
)
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401
from tests.support import make_user

pytestmark = pytest.mark.slow


async def test_lookup_matches_gaps_with_exact_summaries_and_one_statement(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    versions = await seed_versions(session, user_id=user, count=3)
    e1 = await seed_edition(
        session,
        user_id=user,
        profile_id=profile,
        number=1,
        composed_at=NOW - timedelta(hours=3),
        cut_window_count=2,
        cut_seen_count=1,
    )
    e4 = await seed_edition(
        session,
        user_id=user,
        profile_id=profile,
        number=4,
        composed_at=NOW - timedelta(hours=1),
        cut_window_count=5,
        cut_seen_count=3,
    )
    e7 = await seed_edition(
        session,
        user_id=user,
        profile_id=profile,
        number=7,
        composed_at=NOW - timedelta(hours=2),
        cut_window_count=4,
        cut_seen_count=4,
    )
    await seed_placement(session, user_id=user, edition_id=e1, version_id=versions[0], position=0)
    await seed_placement(session, user_id=user, edition_id=e1, version_id=versions[1], position=1)
    await seed_cut(session, user_id=user, edition_id=e1, item_version_id=versions[0])
    await seed_placement(session, user_id=user, edition_id=e4, version_id=versions[2], position=0)
    await seed_cut(session, user_id=user, edition_id=e7)
    await seed_cut(session, user_id=user, edition_id=e7, item_version_id=versions[0])
    await auth(client, session, user)

    async with domain_statements(client, monkeypatch) as statements:
        response = await client.get(f"/v1/profiles/{profile}/editions/by-number/4")
    assert len(statements) == 1, [statement[:80] for statement in statements]
    assert response.status_code == 200, response.text
    body = response.json()
    assert_summary(
        body["edition"],
        edition_id=e4,
        number=4,
        composed_at=NOW - timedelta(hours=1),
        item_count=1,
        cut_window_count=5,
        cut_seen_count=3,
        cut_count=0,
    )
    assert_summary(
        body["previous"],
        edition_id=e1,
        number=1,
        composed_at=NOW - timedelta(hours=3),
        item_count=2,
        cut_window_count=2,
        cut_seen_count=1,
        cut_count=1,
    )
    assert_summary(
        body["next"],
        edition_id=e7,
        number=7,
        composed_at=NOW - timedelta(hours=2),
        item_count=0,
        cut_window_count=4,
        cut_seen_count=4,
        cut_count=2,
    )
    assert [row["number"] for row in body["recent"]] == [4, 7, 1]
    assert body["recent"][0] == body["edition"]
    assert body["recent"][1] == body["next"]
    assert body["recent"][2] == body["previous"]
    assert body["has_more"] is False

    first = await client.get(f"/v1/profiles/{profile}/editions/by-number/1")
    assert first.status_code == 200
    first_body = first.json()
    assert first_body["edition"]["id"] == str(e1)
    assert first_body["previous"] is None
    assert first_body["next"]["id"] == str(e4)
    assert_summary(
        first_body["edition"],
        edition_id=e1,
        number=1,
        composed_at=NOW - timedelta(hours=3),
        item_count=2,
        cut_window_count=2,
        cut_seen_count=1,
        cut_count=1,
    )

    last = await client.get(f"/v1/profiles/{profile}/editions/by-number/7")
    assert last.status_code == 200
    last_body = last.json()
    assert last_body["edition"]["id"] == str(e7)
    assert last_body["previous"]["id"] == str(e4)
    assert last_body["next"] is None
    assert_summary(
        last_body["edition"],
        edition_id=e7,
        number=7,
        composed_at=NOW - timedelta(hours=2),
        item_count=0,
        cut_window_count=4,
        cut_seen_count=4,
        cut_count=2,
    )

    async with domain_statements(client, monkeypatch) as statements:
        missing = await client.get(f"/v1/profiles/{profile}/editions/by-number/2")
    assert missing.status_code == 404
    assert len(statements) == 1


async def test_lookup_orders_ties_by_uuid_and_keeps_overlapping_roles_once(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    id1 = uuid.UUID("11111111-1111-4111-8111-111111111111")
    id2 = uuid.UUID("33333333-3333-4333-8333-333333333333")
    id3 = uuid.UUID("22222222-2222-4222-8222-222222222222")
    for number, edition_id in ((1, id1), (2, id2), (3, id3)):
        await seed_edition(
            session,
            user_id=user,
            profile_id=profile,
            number=number,
            edition_id=edition_id,
            composed_at=NOW,
            cut_window_count=number,
            cut_seen_count=number,
        )
    await auth(client, session, user)

    full = await client.get(f"/v1/profiles/{profile}/editions/by-number/2")
    assert full.status_code == 200, full.text
    body = full.json()
    assert body["edition"]["id"] == str(id2)
    assert body["previous"]["id"] == str(id1)
    assert body["next"]["id"] == str(id3)
    assert [row["id"] for row in body["recent"]] == [str(id2), str(id3), str(id1)]
    assert body["recent"][0] == body["edition"]
    assert body["recent"][1] == body["next"]
    assert body["recent"][2] == body["previous"]
    assert body["has_more"] is False

    limited = await client.get(f"/v1/profiles/{profile}/editions/by-number/2?limit=1")
    assert limited.status_code == 200
    limited_body = limited.json()
    assert limited_body["edition"]["id"] == str(id2)
    assert limited_body["previous"]["id"] == str(id1)
    assert limited_body["next"]["id"] == str(id3)
    assert [row["id"] for row in limited_body["recent"]] == [str(id2)]
    assert limited_body["recent"][0] == limited_body["edition"]
    assert limited_body["has_more"] is True

    second = await client.get(f"/v1/profiles/{profile}/editions/by-number/3?limit=1")
    assert second.status_code == 200
    second_body = second.json()
    assert second_body["edition"]["id"] == str(id3)
    assert second_body["previous"]["id"] == str(id2)
    assert second_body["next"] is None
    assert [row["id"] for row in second_body["recent"]] == [str(id2)]
    assert second_body["recent"][0] == second_body["previous"]
    assert second_body["has_more"] is True


async def test_lookup_counts_distinct_versions_and_cuts_independently(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    versions = await seed_versions(session, user_id=user, count=2)
    e1 = await seed_edition(
        session,
        user_id=user,
        profile_id=profile,
        number=1,
        composed_at=NOW - timedelta(hours=1),
        cut_window_count=5,
        cut_seen_count=2,
    )
    e2 = await seed_edition(
        session,
        user_id=user,
        profile_id=profile,
        number=2,
        composed_at=NOW - timedelta(hours=2),
        cut_window_count=1,
        cut_seen_count=0,
    )
    await seed_placement(
        session,
        user_id=user,
        edition_id=e1,
        version_id=versions[0],
        position=0,
        block_key="split-a",
        part=1,
        parts=1,
    )
    await seed_placement(
        session,
        user_id=user,
        edition_id=e1,
        version_id=versions[0],
        position=1,
        block_key="split-b",
        part=1,
        parts=1,
    )
    await seed_placement(session, user_id=user, edition_id=e1, version_id=versions[1], position=2)
    await seed_cut(session, user_id=user, edition_id=e1, item_version_id=versions[0])
    await seed_cut(session, user_id=user, edition_id=e1)
    await seed_cut(session, user_id=user, edition_id=e2)
    await auth(client, session, user)

    cut_only = await client.get(f"/v1/profiles/{profile}/editions/by-number/2")
    assert cut_only.status_code == 200, cut_only.text
    body = cut_only.json()
    assert_summary(
        body["edition"],
        edition_id=e2,
        number=2,
        composed_at=NOW - timedelta(hours=2),
        item_count=0,
        cut_window_count=1,
        cut_seen_count=0,
        cut_count=1,
    )
    assert_summary(
        body["previous"],
        edition_id=e1,
        number=1,
        composed_at=NOW - timedelta(hours=1),
        item_count=2,
        cut_window_count=5,
        cut_seen_count=2,
        cut_count=2,
    )
    assert [row["id"] for row in body["recent"]] == [str(e1), str(e2)]
    assert body["recent"][0] == body["previous"]
    assert body["recent"][1] == body["edition"]
    assert body["next"] is None

    picked = await client.get(f"/v1/profiles/{profile}/editions/by-number/1")
    assert picked.status_code == 200
    picked_body = picked.json()
    assert_summary(
        picked_body["edition"],
        edition_id=e1,
        number=1,
        composed_at=NOW - timedelta(hours=1),
        item_count=2,
        cut_window_count=5,
        cut_seen_count=2,
        cut_count=2,
    )


async def test_lookup_stays_on_its_own_paper_and_owner(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    other = await make_user(session)
    paper_a = await seed_profile(session, user_id=owner)
    paper_b = await seed_profile(session, user_id=owner)
    paper_c = await seed_profile(session, user_id=other)
    a_ids = {n: uuid.uuid4() for n in (1, 2, 3)}
    b_ids = {n: uuid.uuid4() for n in (1, 2, 3, 5)}
    c_id = uuid.uuid4()
    for number, edition_id in a_ids.items():
        await seed_edition(
            session,
            user_id=owner,
            profile_id=paper_a,
            number=number,
            edition_id=edition_id,
            composed_at=NOW + timedelta(minutes=number),
            cut_window_count=number * 10,
            cut_seen_count=number,
        )
    for number, edition_id in b_ids.items():
        await seed_edition(
            session,
            user_id=owner,
            profile_id=paper_b,
            number=number,
            edition_id=edition_id,
            composed_at=NOW + timedelta(minutes=number),
            cut_window_count=number * 100,
            cut_seen_count=number * 2,
        )
    await seed_edition(
        session,
        user_id=other,
        profile_id=paper_c,
        number=2,
        edition_id=c_id,
        composed_at=NOW,
        cut_window_count=7,
        cut_seen_count=6,
    )
    await auth(client, session, owner)

    a = await client.get(f"/v1/profiles/{paper_a}/editions/by-number/2")
    assert a.status_code == 200, a.text
    a_body = a.json()
    assert a_body["edition"]["id"] == str(a_ids[2])
    assert a_body["previous"]["id"] == str(a_ids[1])
    assert a_body["next"]["id"] == str(a_ids[3])
    assert [row["id"] for row in a_body["recent"]] == [
        str(a_ids[3]),
        str(a_ids[2]),
        str(a_ids[1]),
    ]
    assert a_body["edition"]["cut_window_count"] == 20

    b = await client.get(f"/v1/profiles/{paper_b}/editions/by-number/2")
    assert b.status_code == 200
    b_body = b.json()
    assert b_body["edition"]["id"] == str(b_ids[2])
    assert b_body["previous"]["id"] == str(b_ids[1])
    assert b_body["next"]["id"] == str(b_ids[3])
    assert [row["id"] for row in b_body["recent"]] == [
        str(b_ids[5]),
        str(b_ids[3]),
        str(b_ids[2]),
        str(b_ids[1]),
    ]
    assert b_body["edition"]["cut_window_count"] == 200

    assert (await client.get(f"/v1/profiles/{paper_a}/editions/by-number/5")).status_code == 404
    assert (
        await client.get(f"/v1/profiles/{uuid.uuid4()}/editions/by-number/2")
    ).status_code == 404

    await auth(client, session, other)
    assert (await client.get(f"/v1/profiles/{paper_c}/editions/by-number/2")).status_code == 200
    assert (await client.get(f"/v1/profiles/{paper_a}/editions/by-number/2")).status_code == 404


async def test_lookup_limits_has_more_validation_and_auth(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    ids = []
    for number in (1, 2, 3):
        ids.append(
            await seed_edition(
                session,
                user_id=user,
                profile_id=profile,
                number=number,
                composed_at=NOW + timedelta(minutes=number),
            )
        )
    singleton = await seed_profile(session, user_id=user)
    single_id = await seed_edition(
        session, user_id=user, profile_id=singleton, number=1, composed_at=NOW
    )
    await auth(client, session, user)

    one = await client.get(f"/v1/profiles/{profile}/editions/by-number/2?limit=1")
    assert one.status_code == 200
    assert [row["number"] for row in one.json()["recent"]] == [3]
    assert one.json()["has_more"] is True

    exact = await client.get(f"/v1/profiles/{profile}/editions/by-number/2?limit=3")
    assert exact.status_code == 200
    assert [row["number"] for row in exact.json()["recent"]] == [3, 2, 1]
    assert exact.json()["has_more"] is True

    above = await client.get(f"/v1/profiles/{profile}/editions/by-number/2?limit=4")
    assert above.status_code == 200
    assert [row["number"] for row in above.json()["recent"]] == [3, 2, 1]
    assert above.json()["has_more"] is False

    maximum = await client.get(f"/v1/profiles/{profile}/editions/by-number/2?limit=100")
    assert maximum.status_code == 200
    assert maximum.json()["has_more"] is False

    async with domain_statements(client, monkeypatch) as statements:
        only = await client.get(f"/v1/profiles/{singleton}/editions/by-number/1?limit=1")
    assert only.status_code == 200
    assert len(statements) == 1
    only_body = only.json()
    assert only_body["edition"]["id"] == str(single_id)
    assert only_body["previous"] is None
    assert only_body["next"] is None
    assert [row["id"] for row in only_body["recent"]] == [str(single_id)]
    assert only_body["has_more"] is True

    bounded = await client.get(f"/v1/profiles/{profile}/editions/by-number/2?limit=1")
    from app.repositories.edition_lookup import EditionLookupRepo

    rows = await EditionLookupRepo(session).opening(
        profile_id=profile, user_id=user, number=2, recent_limit=1
    )
    assert len(rows) <= 4
    assert len({row["id"] for row in rows}) == len(rows)
    assert len(bounded.json()["recent"]) == 1

    for query in ("limit=0", "limit=101", "limit=-1", "limit=abc"):
        assert (
            await client.get(f"/v1/profiles/{profile}/editions/by-number/2?{query}")
        ).status_code == 422
    assert (await client.get(f"/v1/profiles/{profile}/editions/by-number/abc")).status_code == 422

    client.cookies.clear()
    async with domain_statements(client, monkeypatch) as statements:
        assert (await client.get(f"/v1/profiles/{profile}/editions/by-number/2")).status_code == 401
    assert statements == []

    client.cookies.set(COOKIE, "not-a-session")
    async with domain_statements(client, monkeypatch) as statements:
        assert (await client.get(f"/v1/profiles/{profile}/editions/by-number/2")).status_code == 401
    assert statements == []

    expired_raw, expired_digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user, "h": expired_digest, "e": datetime.now(UTC) - timedelta(minutes=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, expired_raw)
    async with domain_statements(client, monkeypatch) as statements:
        assert (await client.get(f"/v1/profiles/{profile}/editions/by-number/2")).status_code == 401
    assert statements == []


async def test_lookup_etag_304_cache_and_freshness(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    for number in (1, 2, 3):
        await seed_edition(
            session,
            user_id=user,
            profile_id=profile,
            number=number,
            composed_at=NOW + timedelta(minutes=number),
        )
    await auth(client, session, user)
    url = f"/v1/profiles/{profile}/editions/by-number/3?limit=4"

    first = await client.get(url)
    assert first.status_code == 200, first.text
    etag = first.headers["etag"]
    assert etag.startswith('W/"') and etag.endswith('"')
    cache_control = first.headers["cache-control"]
    assert "private" in cache_control
    assert "max-age=60" in cache_control
    assert "immutable" not in cache_control
    assert "accept-encoding" in first.headers.get("vary", "").lower()
    first_body = first.json()
    assert first_body["next"] is None
    assert [row["number"] for row in first_body["recent"]] == [3, 2, 1]
    assert first_body["has_more"] is False

    for tag in (etag, etag[2:], f'"other", {etag}', "*"):
        conditional = await client.get(url, headers={"if-none-match": tag})
        assert conditional.status_code == 304, tag
        assert conditional.content == b""
        assert conditional.headers["etag"] == etag
        assert conditional.headers["cache-control"] == cache_control
        assert conditional.headers["vary"] == first.headers["vary"]
        assert conditional.headers.get("content-encoding") is None

    async with domain_statements(client, monkeypatch) as statements:
        conditional = await client.get(url, headers={"if-none-match": etag})
    assert conditional.status_code == 304
    assert len(statements) == 1

    stale = await client.get(url, headers={"if-none-match": '"some-other-body"'})
    assert stale.status_code == 200
    assert stale.content

    await seed_edition(
        session,
        user_id=user,
        profile_id=profile,
        number=4,
        composed_at=NOW + timedelta(minutes=10),
    )
    await session.commit()
    fresh = await client.get(url, headers={"if-none-match": etag})
    assert fresh.status_code == 200, fresh.text
    fresh_body = fresh.json()
    assert fresh.headers["etag"] != etag
    assert fresh_body["next"]["number"] == 4
    assert [row["number"] for row in fresh_body["recent"]] == [4, 3, 2, 1]
    assert fresh_body["has_more"] is True
