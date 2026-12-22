"""Saved-reading search (ADR-0028, ADR-0035); real database and HTTP."""

from __future__ import annotations

import base64
import json
import uuid
from datetime import UTC, datetime, timedelta

import httpx2 as httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.repositories.pool import PoolRepository
from tests.compose_fixtures import seed_profile, seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow


async def reader(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> uuid.UUID:
    user_id = await make_user(session)
    cleanup.append(user_id)
    raw, digest = tokens.new_session_token()
    await session.execute(
        text("INSERT INTO sessions (user_id, token_hash, expires_at) VALUES (:u, :h, :e)"),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    api.cookies.set("tdt_session", raw)
    return user_id


async def item(
    session: AsyncSession,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    *,
    title: str | None = "Shared title",
    payload: dict | None = None,
    kind: str = "article",
) -> tuple[uuid.UUID, uuid.UUID]:
    repo = PoolRepository(session, user_id=user_id)
    item_id = await repo.item_id(source_id, uuid.uuid4().hex)
    version_id = await repo.insert_version(
        item_id=item_id,
        type=kind,
        schema_version=1,
        title=title,
        url="https://example.invalid/shared",
        canonical_url=None,
        canonical_url_version=None,
        published_at=None,
        payload=payload if payload is not None else {},
        content_hash=uuid.uuid4().bytes * 2,
        content_hash_version=1,
        fetched_at=datetime.now(UTC),
    )
    await session.commit()
    return item_id, version_id


async def test_owned_unattached_archived_results_and_duplicate_identity(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    owner = await reader(api, session, cleanup)
    archived = await seed_source(session, user_id=owner, alias="Archived journal", enabled=False)
    await session.execute(
        text("UPDATE sources SET archived_at = now() WHERE id = :id AND user_id = :u"),
        {"id": archived, "u": owner},
    )
    one, version = await item(session, owner, archived, kind="custom-kind")
    other_source = await seed_source(session, user_id=owner, alias="Another journal")
    two, _ = await item(session, owner, other_source)
    foreign = await reader(api, session, cleanup)
    foreign_source = await seed_source(session, user_id=foreign, alias="Foreign journal")
    await item(session, foreign, foreign_source)
    response = await api.post("/v1/items/search", json={"seen_only": False})
    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    await reader_for_owner(api, session, owner)
    response = await api.post("/v1/items/search", json={"seen_only": False})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    rows = response.json()["items"]
    assert {r["item_id"] for r in rows} == {str(one), str(two)}
    row = next(r for r in rows if r["item_id"] == str(one))
    assert row == {
        "item_id": str(one),
        "item_version_id": str(version),
        "source_id": str(archived),
        "source_name": "Archived journal",
        "type": "custom-kind",
        "title": "Shared title",
        "url": "https://example.invalid/shared",
        "published_at": None,
        "fetched_at": row["fetched_at"],
    }
    assert response.json()["next_cursor"] is None


async def reader_for_owner(
    api: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID
) -> None:
    raw, digest = tokens.new_session_token()
    await session.execute(
        text("INSERT INTO sessions (user_id, token_hash, expires_at) VALUES (:u, :h, :e)"),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    api.cookies.set("tdt_session", raw)


async def mark_seen(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    item_id: uuid.UUID,
) -> None:
    """What the composer writes when it prints a piece (docs/data-model.md §6)."""
    await session.execute(
        text(
            "INSERT INTO profile_item_seen (profile_id, item_id, user_id)"
            " VALUES (:p, :i, :u) ON CONFLICT DO NOTHING"
        ),
        {"p": profile_id, "i": item_id, "u": user_id},
    )
    await session.commit()


async def test_search_defaults_to_what_the_paper_printed(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    owner = await reader(api, session, cleanup)
    profile = await seed_profile(session, user_id=owner)
    source = await seed_source(session, user_id=owner, alias="Printed journal")
    printed, _ = await item(session, owner, source, title="Alpine cobalt")
    unprinted, _ = await item(session, owner, source, title="Alpine cobalt too")
    await mark_seen(session, user_id=owner, profile_id=profile, item_id=printed)

    # Default: printed reading only (ADR-0035).
    default = await api.post("/v1/items/search", json={"query": "alpine"})
    assert default.status_code == 200
    assert [row["item_id"] for row in default.json()["items"]] == [str(printed)]

    # The escape hatch is one explicit field away: the whole stored pool.
    everything = await api.post("/v1/items/search", json={"query": "alpine", "seen_only": False})
    assert {row["item_id"] for row in everything.json()["items"]} == {
        str(printed),
        str(unprinted),
    }

    # Discovery is account-wide: a second paper that printed the other piece
    # makes it "seen" too, without the first paper having printed it.
    second = await seed_profile(session, user_id=owner)
    await mark_seen(session, user_id=owner, profile_id=second, item_id=unprinted)
    again = await api.post("/v1/items/search", json={"query": "alpine"})
    assert {row["item_id"] for row in again.json()["items"]} == {
        str(printed),
        str(unprinted),
    }


async def test_search_requires_session_and_same_origin(api: httpx.AsyncClient) -> None:
    assert (await api.post("/v1/items/search", json={})).status_code == 401
    assert (
        await api.post("/v1/items/search", json={}, headers={"origin": "https://evil.invalid"})
    ).status_code == 403


async def test_search_text_latest_and_literal_terms(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    owner = await reader(api, session, cleanup)
    source = await seed_source(session, user_id=owner, alias="Orchid Gazette")
    matching, _ = await item(
        session,
        owner,
        source,
        title="Alpine",
        payload={
            "summary": "Cobalt",
            "body": [
                {"kind": "list", "items": ["literal 100%_match", 123]},
                {"kind": "image", "url": "https://image.invalid/secretneedle"},
            ],
            "hiddenneedle": "unused",
        },
    )
    obsolete, _ = await item(session, owner, source, title="oldmatch")
    repo = PoolRepository(session, user_id=owner)
    await repo.insert_version(
        item_id=obsolete,
        type="article",
        schema_version=1,
        title="replacement",
        url=None,
        canonical_url=None,
        canonical_url_version=None,
        published_at=None,
        payload={"body": "invalid"},
        content_hash=uuid.uuid4().bytes * 2,
        content_hash_version=1,
        fetched_at=datetime.now(UTC) + timedelta(seconds=1),
    )
    await session.commit()
    for query, expected in [
        ("  ALPINE   cobalt  orchid  100%_match  ", {str(matching)}),
        ("oldmatch", set()),
        ("secretneedle", set()),
        ("hiddenneedle", set()),
        ("100XYmatch", set()),
    ]:
        response = await api.post("/v1/items/search", json={"query": query, "seen_only": False})
        assert response.status_code == 200
        assert {row["item_id"] for row in response.json()["items"]} == expected


async def test_search_cursor_limits_and_invalid_requests(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    owner = await reader(api, session, cleanup)
    source = await seed_source(session, user_id=owner, alias="Pagination")
    ids = {str((await item(session, owner, source, title="needle"))[0]) for _ in range(3)}
    first = await api.post(
        "/v1/items/search", json={"query": "needle", "limit": 1, "seen_only": False}
    )
    assert first.status_code == 200
    cursor = first.json()["next_cursor"]
    assert cursor
    second = await api.post(
        "/v1/items/search",
        json={"query": " needle ", "limit": 2, "cursor": cursor, "seen_only": False},
    )
    assert second.status_code == 200
    assert second.json()["next_cursor"] is None
    assert {r["item_id"] for r in first.json()["items"] + second.json()["items"]} == ids
    for value in ["not-a-cursor", cursor]:
        bad = await api.post("/v1/items/search", json={"query": "other", "cursor": value})
        assert bad.status_code == 400 and bad.json()["code"] == "invalid_cursor"
    foreign = await reader(api, session, cleanup)
    assert foreign != owner
    bad = await api.post("/v1/items/search", json={"query": "needle", "cursor": cursor})
    assert bad.status_code == 400 and bad.json()["code"] == "invalid_cursor"
    for body in [
        {"query": "x" * 201},
        {"query": " ".join(["x"] * 13)},
        {"limit": 0},
        {"limit": 51},
        {"cursor": "x" * 2049},
    ]:
        assert (await api.post("/v1/items/search", json=body)).status_code == 422


async def test_latest_ties_and_textual_blocks(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    owner = await reader(api, session, cleanup)
    source = await seed_source(session, user_id=owner, alias="Publication")
    item_id, _ = await item(session, owner, source, title=None)
    timestamp = datetime.now(UTC) + timedelta(days=1)
    repo = PoolRepository(session, user_id=owner)
    versions = []
    for label in ["firsttie", "secondtie"]:
        versions.append(
            await repo.insert_version(
                item_id=item_id,
                type="article",
                schema_version=1,
                title=label,
                url=None,
                canonical_url=None,
                canonical_url_version=None,
                published_at=None,
                payload={
                    "body": [
                        {"kind": "paragraph", "text": "paragraphword"},
                        {"kind": "heading", "text": "headingword"},
                        {"kind": "quote", "text": "quoteword"},
                        {"kind": "code", "text": "codeword"},
                        {"kind": "list", "items": ["listword", {"text": "objectneedle"}]},
                    ]
                },
                content_hash=uuid.uuid4().bytes * 2,
                content_hash_version=1,
                fetched_at=timestamp,
            )
        )
    await session.commit()
    response = await api.post(
        "/v1/items/search",
        json={
            "query": "paragraphword headingword quoteword codeword listword",
            "seen_only": False,
        },
    )
    assert response.status_code == 200
    # Equal fetched_at ties resolve by revision (observation order, slice B),
    # not by random uuid: the second-inserted version is the latest.
    assert response.json()["items"][0]["item_version_id"] == str(versions[1])
    assert (
        await api.post("/v1/items/search", json={"query": "objectneedle", "seen_only": False})
    ).json()["items"] == []


async def test_cursor_rejects_decodable_invalid_shapes(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    await reader(api, session, cleanup)
    for data in [None, {}, [], [1, "x", "bad", "bad"], [True, "x", "bad", "bad"]]:
        cursor = base64.urlsafe_b64encode(json.dumps(data).encode()).decode()
        response = await api.post("/v1/items/search", json={"cursor": cursor})
        assert response.status_code == 400
        assert response.json()["code"] == "invalid_cursor"
    assert (await api.post("/v1/items/search", json={"limit": 50})).status_code == 200
    assert (
        await api.post("/v1/items/search", json={"query": " ".join(["x"] * 12)})
    ).status_code == 200


async def test_malformed_optional_fields_are_not_prose(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    owner = await reader(api, session, cleanup)
    source = await seed_source(session, user_id=owner, alias="No metadata")
    await item(
        session,
        owner,
        source,
        title=None,
        payload={
            "summary": {"text": "summaryobjectneedle"},
            "body": [
                None,
                "rawneedle",
                {"kind": "paragraph", "text": 42},
                {"kind": "list", "items": "notanarrayneedle"},
            ],
        },
    )
    await item(session, owner, source, title=None, payload={"summary": None, "body": None})
    for query in ["summaryobjectneedle", "rawneedle", "notanarrayneedle"]:
        response = await api.post("/v1/items/search", json={"query": query})
        assert response.status_code == 200 and response.json()["items"] == []
