"""Saved-reading search (ADR-0028, ADR-0035); real database and HTTP."""

from __future__ import annotations

import base64
import json
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.pool import PoolRepository
from tests.compose_fixtures import seed_source
from tests.item_search_fixtures import item, reader, reader_for_owner

pytestmark = pytest.mark.slow


async def test_owned_unattached_archived_results_and_duplicate_identity(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    owner = await reader(api, session, cleanup)
    archived = await seed_source(session, user_id=owner, alias="Archived journal", enabled=False)
    await session.execute(
        text("UPDATE sources SET removed_at = now() WHERE id = :id AND user_id = :u"),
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


async def test_search_matches_source_name_and_mixed_source_body_terms(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    owner = await reader(api, session, cleanup)
    source = await seed_source(session, user_id=owner, alias="Orchid Gazette")
    other = await seed_source(session, user_id=owner, alias="Other Journal")
    matching, _ = await item(
        session,
        owner,
        source,
        title="unrelated",
        payload={"body": [{"kind": "paragraph", "text": "otherword"}]},
    )
    await item(session, owner, other, title="alpha", payload={})
    for query, expected in [
        ("gazette", {str(matching)}),
        ("gazette otherword", {str(matching)}),
        ("otherword gazette", {str(matching)}),
        ("gazette missingword", set()),
        ("alphagazette", set()),
    ]:
        response = await api.post("/v1/items/search", json={"query": query, "seen_only": False})
        assert response.status_code == 200
        assert {row["item_id"] for row in response.json()["items"]} == expected


async def test_search_prose_terms_do_not_cross_field_or_block_boundaries(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    owner = await reader(api, session, cleanup)
    source = await seed_source(session, user_id=owner, alias="Boundary Journal")
    matching, _ = await item(
        session,
        owner,
        source,
        title="left",
        payload={
            "summary": "middle",
            "body": [
                {"kind": "paragraph", "text": "right"},
                {"kind": "list", "items": ["upper", "lower"]},
            ],
        },
    )
    for query, expected in [
        ("leftright", set()),
        ("middleright", set()),
        ("upper lower", {str(matching)}),
        ("left middle right", {str(matching)}),
        ("right lower", {str(matching)}),
        ("middle lower", {str(matching)}),
    ]:
        response = await api.post("/v1/items/search", json={"query": query, "seen_only": False})
        assert response.status_code == 200
        assert {row["item_id"] for row in response.json()["items"]} == expected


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
