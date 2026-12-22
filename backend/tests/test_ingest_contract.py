"""The ingestion contract: declared items and durable plugin state (ADR-0069)."""

from __future__ import annotations

import types
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx2 as httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.plugins.host import LoadedPlugin
from app.plugins.sdk import PluginManifest
from app.services.ingest import run_ingest
from tests.compose_fixtures import seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow


def _item(kind: str = "article", version: int = 1) -> dict[str, object]:
    return {
        "type": kind,
        "schema_version": version,
        "external_id": "one",
        "title": "One",
        "url": "https://example.com/one",
        "published_at": datetime(2026, 1, 1, tzinfo=UTC),
        "payload": {"body": [{"kind": "paragraph", "text": "Body."}]},
    }


def _plugin(item: dict[str, object], *, state: dict[str, object] | None = None) -> LoadedPlugin:
    module = types.ModuleType("contractdemo")

    async def fetch(ctx, config) -> object:
        if state is not None:
            ctx.state.update(state)
        return [item]

    module.fetch = fetch  # type: ignore[attr-defined]
    return LoadedPlugin(
        manifest=PluginManifest(
            id="contractdemo",
            name="Contract Demo",
            version="1",
            sdk=">=1.5",
            produces=("article@1",),
        ),
        module=module,
        source="builtin",
        path=Path("contractdemo"),
    )


async def _source(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    source_id = await seed_source(session, user_id=user_id, alias="contract")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'contractdemo' WHERE id = :id"), {"id": source_id}
    )
    return source_id


async def _run(
    session: AsyncSession,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    plugin: LoadedPlugin,
):
    async with httpx.AsyncClient() as http:
        result = await run_ingest(
            session,
            user_id=user_id,
            source_id=source_id,
            plugins={"contractdemo": plugin},
            http=http,
        )
    await session.commit()
    return result


async def test_an_item_outside_the_manifest_produces_is_dropped(
    session: AsyncSession,
) -> None:
    user_id = await make_user(session)
    source_id = await _source(session, user_id)
    result = await _run(session, user_id, source_id, _plugin(_item("event", 2)))
    assert result.status == "partial"
    assert result.items_invalid == 1
    rows = await session.execute(
        text("SELECT count(*) FROM item_versions WHERE user_id = :u"), {"u": user_id}
    )
    assert rows.scalar_one() == 0


async def test_plugin_state_round_trips_between_runs(session: AsyncSession) -> None:
    user_id = await make_user(session)
    source_id = await _source(session, user_id)
    await _run(session, user_id, source_id, _plugin(_item(), state={"cursor": "abc"}))
    rows = await session.execute(
        text("SELECT state FROM source_state WHERE source_id = :id"), {"id": source_id}
    )
    assert rows.scalar_one() == {"cursor": "abc"}

    # The second run receives the state the first one wrote.
    seen: dict[str, object] = {}

    async def fetch(ctx, config) -> object:
        seen.update(ctx.state)
        return [_item()]

    module = types.ModuleType("contractdemo")
    module.fetch = fetch  # type: ignore[attr-defined]
    second = LoadedPlugin(
        manifest=PluginManifest(
            id="contractdemo",
            name="Contract Demo",
            version="1",
            sdk=">=1.5",
            produces=("article@1",),
        ),
        module=module,
        source="builtin",
        path=Path("contractdemo"),
    )
    await _run(session, user_id, source_id, second)
    assert seen["cursor"] == "abc"
