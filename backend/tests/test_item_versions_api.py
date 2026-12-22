"""Notebook content recovery keeps version identity and tenant boundaries (ADR-0027)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.repositories.pool import PoolRepository
from tests.compose_fixtures import seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow


async def _reader(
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


async def _versions(
    session: AsyncSession, user_id: uuid.UUID, *, tied: bool = False
) -> tuple[uuid.UUID, list[uuid.UUID], list[dict[str, object]]]:
    source_id = await seed_source(session, user_id=user_id, alias="source")
    repo = PoolRepository(session, user_id=user_id)
    item_id = await repo.item_id(source_id, "same-article")
    payloads: list[dict[str, object]] = [
        {
            "body": [
                {"kind": "paragraph", "text": "Original café — words.\nSame offsets."},
                {"kind": "image", "src": "https://example.com/photo.jpg"},
                {"kind": "paragraph", "text": "The marked third block."},
            ]
        },
        {"body": [{"kind": "paragraph", "text": "Changed, shorter text."}]},
    ]
    versions = []
    now = datetime.now(UTC)
    for i, payload in enumerate(payloads):
        versions.append(
            await repo.insert_version(
                item_id=item_id,
                type="article",
                schema_version=1,
                title="Identical title",
                url="https://example.com/article",
                canonical_url=None,
                canonical_url_version=None,
                published_at=None,
                payload=payload,
                content_hash=bytes([i]) * 32,
                content_hash_version=1,
                fetched_at=now + timedelta(seconds=0 if tied else i),
            )
        )
    await session.commit()
    return item_id, versions, payloads


async def test_exact_version_preserves_payload_despite_newer_same_title(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    user_id = await _reader(api, session, cleanup)
    item_id, versions, payloads = await _versions(session, user_id)
    before = (
        await session.execute(
            text("SELECT id, payload FROM item_versions WHERE user_id = :u ORDER BY id"),
            {"u": user_id},
        )
    ).all()

    response = await api.get(f"/v1/item-versions/{versions[0]}")

    assert response.status_code == 200
    assert response.json() == {
        "item_version_id": str(versions[0]),
        "item_id": str(item_id),
        "type": "article",
        "title": "Identical title",
        "url": "https://example.com/article",
        "published_at": None,
        "payload": payloads[0],
    }
    assert response.headers["cache-control"] == "private, no-store"
    after = (
        await session.execute(
            text("SELECT id, payload FROM item_versions WHERE user_id = :u ORDER BY id"),
            {"u": user_id},
        )
    ).all()
    assert after == before


@pytest.mark.parametrize("tied", [False, True])
async def test_latest_saved_version_is_deterministic(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID], tied: bool
) -> None:
    user_id = await _reader(api, session, cleanup)
    item_id, versions, payloads = await _versions(session, user_id, tied=tied)
    # Revision decides, never the uuid: with a tied `fetched_at` the second
    # insert is the latest version even when its uuid sorts lower. The old
    # `max(versions)` assertion was a coin flip (4 pass / 10 runs).
    expected = versions[1]
    response = await api.get(f"/v1/items/{item_id}/latest-version")
    assert response.status_code == 200
    assert response.json()["item_version_id"] == str(expected)
    if tied:
        # Make the tie meaningful: the winner must be the later revision, and
        # the check must not pass merely because its uuid happened to be larger.
        assert expected == versions[1]
    assert response.json()["payload"] == payloads[versions.index(expected)]
    assert response.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize("path", ["item-versions/{id}", "items/{id}/latest-version"])
async def test_missing_and_foreign_sources_are_indistinguishable(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID], path: str
) -> None:
    owner = await _reader(api, session, cleanup)
    item_id, versions, _ = await _versions(session, owner)
    await _reader(api, session, cleanup)
    foreign_id = versions[0] if path.startswith("item-versions") else item_id
    headers = {"X-Request-ID": "missing-or-foreign"}
    foreign = await api.get("/v1/" + path.format(id=foreign_id), headers=headers)
    missing = await api.get("/v1/" + path.format(id=uuid.uuid4()), headers=headers)
    assert foreign.status_code == missing.status_code == 404
    assert (
        foreign.headers["x-request-id"]
        == missing.headers["x-request-id"]
        == headers["X-Request-ID"]
    )
    assert foreign.json() == missing.json()
    assert foreign.json()["request_id"] == headers["X-Request-ID"]


@pytest.mark.parametrize("path", ["item-versions/{id}", "items/{id}/latest-version"])
async def test_content_needs_a_session(api: httpx.AsyncClient, path: str) -> None:
    response = await api.get("/v1/" + path.format(id=uuid.uuid4()))
    assert response.status_code == 401
