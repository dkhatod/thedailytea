from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.pool import PoolRepository
from tests.compose_fixtures import seed_profile, seed_source
from tests.item_search_fixtures import item, print_item, reader

pytestmark = pytest.mark.slow


async def test_search_defaults_to_what_the_paper_printed(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    owner = await reader(api, session, cleanup)
    profile = await seed_profile(session, user_id=owner)
    source = await seed_source(session, user_id=owner, alias="Printed journal")
    printed, printed_version = await item(session, owner, source, title="Alpine cobalt")
    unprinted, unprinted_version = await item(session, owner, source, title="Alpine cobalt too")
    await print_item(session, user_id=owner, profile_id=profile, version_id=printed_version)

    default = await api.post("/v1/items/search", json={"query": "alpine"})
    assert default.status_code == 200
    assert [row["item_id"] for row in default.json()["items"]] == [str(printed)]

    everything = await api.post("/v1/items/search", json={"query": "alpine", "seen_only": False})
    assert {row["item_id"] for row in everything.json()["items"]} == {
        str(printed),
        str(unprinted),
    }

    second = await seed_profile(session, user_id=owner)
    await print_item(
        session,
        user_id=owner,
        profile_id=second,
        version_id=unprinted_version,
        number=1,
        position=0,
    )
    again = await api.post("/v1/items/search", json={"query": "alpine"})
    assert {row["item_id"] for row in again.json()["items"]} == {
        str(printed),
        str(unprinted),
    }

    repo = PoolRepository(session, user_id=owner)
    later_version = await repo.insert_version(
        item_id=printed,
        type="article",
        schema_version=1,
        title="Alpine cobalt later",
        url="https://example.invalid/shared",
        canonical_url=None,
        canonical_url_version=None,
        published_at=None,
        payload={},
        content_hash=uuid.uuid4().bytes * 2,
        content_hash_version=1,
        fetched_at=datetime.now(UTC) + timedelta(seconds=2),
    )
    await session.commit()
    latest = await api.post("/v1/items/search", json={"query": "alpine"})
    assert {row["item_id"] for row in latest.json()["items"]} == {str(printed), str(unprinted)}
    row = next(row for row in latest.json()["items"] if row["item_id"] == str(printed))
    assert row["item_version_id"] == str(later_version)
