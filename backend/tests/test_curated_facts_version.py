"""The stored version reaches facts and the memo identity: type@version, never type alone.

A generic item is recognized by the pair it states. An episode or album names the facts
its contract requires; a pair without them is refused with the missing facet, never
silently rebuilt as an article. The same payload under two schema versions is two memo
entries, and the repository projects the column the contract reads.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.item_ref import ItemRef
from app.curated.facts import StoredVersion
from app.repositories.editions import EditionReadRepo, PoolCandidate, Source
from app.services import curated_compose, curated_facts

NOW = datetime(2026, 12, 21, 7, 0, tzinfo=UTC)


class _Rows:
    def __init__(self, rows: list[dict[str, object]]) -> None:
        self._rows = rows

    def mappings(self):
        return iter(self._rows)


class _Session:
    def __init__(self, rows: list[dict[str, object]]) -> None:
        self.rows = rows
        self.sql: list[str] = []

    async def execute(self, statement: object, params: object) -> _Rows:
        self.sql.append(str(statement))
        return _Rows(self.rows)


def _candidate(source_id: uuid.UUID, *, schema_version: int = 2) -> PoolCandidate:
    return PoolCandidate(
        ref=ItemRef(
            item_id=uuid.uuid4(),
            item_version_id=uuid.uuid4(),
            canonical_url=None,
            published_at=NOW,
            first_seen_at=NOW,
            source_alias="alpha",
            kind="episode",
        ),
        source_id=source_id,
        title="An episode",
        url="https://example.test/episode",
        payload={"title": "An episode", "series": "A show", "series_id": "s1", "episode": 2},
        item_type="episode",
        schema_version=schema_version,
    )


def _stored(schema_version: int) -> StoredVersion:
    return StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="src1",
        plugin_id="rss",
        type="article",
        schema_version=schema_version,
        payload={
            "title": "A title",
            "author": "Ana Ruiz",
            "body": [{"kind": "paragraph", "text": "A sentence long enough to print."}],
        },
        title="A title",
        url="https://example.test/a",
        published_at=NOW,
        outlet="Outlet",
    )


@pytest.mark.asyncio
async def test_the_pool_projects_the_versions_schema_version() -> None:
    source_id, item_id, version_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    session = _Session(
        [
            {
                "id": version_id,
                "item_id": item_id,
                "canonical_url": None,
                "published_at": NOW,
                "created_at": NOW,
                "type": "episode",
                "schema_version": 2,
                "title": "An episode",
                "url": "https://example.test/episode",
                "fetched_at": NOW,
                "payload": {"title": "An episode"},
                "source_id": source_id,
                "alias": "alpha",
            }
        ]
    )
    pool = await EditionReadRepo(cast(AsyncSession, session)).load_pool(
        profile_id=uuid.uuid4(), user_id=uuid.uuid4(), source_ids=[source_id], now=NOW
    )
    assert "v.schema_version" in " ".join(session.sql)
    assert [candidate.schema_version for candidate in pool.candidates] == [2]


def test_the_stored_version_carries_the_candidates_schema_version() -> None:
    candidate = _candidate(uuid.uuid4())
    stored = curated_facts._stored(candidate, outlet="Outlet", plugin_id="a_new_plugin")
    assert (stored.type, stored.schema_version) == ("episode", 2)


def test_the_memo_key_separates_schema_versions_of_one_payload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    curated_facts._FACTS.clear()
    calls: list[int] = []
    real = curated_facts.build_facts

    def counting(stored: StoredVersion, **kwargs: Any):
        calls.append(stored.schema_version)
        return real(stored, **kwargs)

    monkeypatch.setattr(curated_facts, "build_facts", counting)
    first = curated_facts.facts_with_memo(
        _stored(1), siblings=(), source_pictures={}, named_hosts={}
    )
    second = curated_facts.facts_with_memo(
        _stored(2), siblings=(), source_pictures={}, named_hosts={}
    )
    assert first == second
    assert calls == [1, 2]
    assert curated_facts.facts_key(_stored(1), siblings=(), context_key="c") != (
        curated_facts.facts_key(_stored(2), siblings=(), context_key="c")
    )


@pytest.mark.asyncio
async def test_a_generic_refusal_names_its_missing_facet_in_the_left_out_reason() -> None:
    source_id = uuid.uuid4()
    candidate = PoolCandidate(
        ref=ItemRef(
            item_id=uuid.uuid4(),
            item_version_id=uuid.uuid4(),
            canonical_url=None,
            published_at=NOW,
            first_seen_at=NOW,
            source_alias="alpha",
            kind="episode",
        ),
        source_id=source_id,
        title="An episode",
        url="https://example.test/episode",
        payload={"title": "An episode", "series_id": "s1", "episode": 2},
        item_type="episode",
    )
    service = curated_compose.CuratedComposeService(AsyncMock(), user_id=uuid.uuid4())
    service._plugins.plugins = AsyncMock(return_value={source_id: "a_new_plugin"})
    built, left_out = await service.facts(
        [candidate], [Source(source_id, "Source", "alpha", 1, ())]
    )
    assert built == {}
    assert left_out == [
        {
            "item_id": str(candidate.ref.item_id),
            "reason": {
                "kind": "refusal",
                "code": "facts",
                "params": {"error_type": "FactsError", "facet": "series"},
            },
        }
    ]
