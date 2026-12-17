"""The ingestion contract: declared items and durable plugin state (ADR-0069)."""

from __future__ import annotations

import types
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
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


async def test_an_unchanged_plugin_state_is_not_written_again(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A run that leaves the plugin's state as it found it writes no row.

    Measured on the 16-source pool: writing `source_state` back on every run cost up to
    0.7 s of one source's run (the full-story fetcher remembers up to 200 story bodies,
    229 kB of jsonb after five runs) while most runs changed nothing.
    """
    from app.repositories.sources import SourceRepository

    user_id = await make_user(session)
    source_id = await _source(session, user_id)
    await _run(session, user_id, source_id, _plugin(_item(), state={"cursor": "abc"}))

    writes: list[dict[str, object]] = []
    original = SourceRepository.set_plugin_state

    async def counting(self, source_id, state):  # type: ignore[no-untyped-def]
        writes.append(dict(state))
        return await original(self, source_id, state)

    monkeypatch.setattr(SourceRepository, "set_plugin_state", counting)
    # The second run's plugin reads the state and changes nothing.
    await _run(session, user_id, source_id, _plugin(_item()))
    assert writes == [], "an unchanged state was written back"
    rows = await session.execute(
        text("SELECT state FROM source_state WHERE source_id = :id"), {"id": source_id}
    )
    assert rows.scalar_one() == {"cursor": "abc"}


async def test_a_nested_change_to_the_plugin_state_is_persisted(session: AsyncSession) -> None:
    """A plugin that edits a nested map (`ctx.state["stories"][id] = …`) must not be skipped.

    The state handed to the plugin is a shallow copy of the row; a nested mutation changes
    both names alike, so the unchanged-state check compares against its own deep copy.
    """
    user_id = await make_user(session)
    source_id = await _source(session, user_id)

    def remember_plugin(key: str) -> LoadedPlugin:
        module = types.ModuleType("contractdemo")

        async def remember(ctx, config) -> object:
            ctx.state.setdefault("stories", {})[key] = {"fingerprint": key}
            return [_item()]

        module.fetch = remember  # type: ignore[attr-defined]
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

    await _run(session, user_id, source_id, remember_plugin("one"))
    await _run(session, user_id, source_id, remember_plugin("two"))
    rows = await session.execute(
        text("SELECT state FROM source_state WHERE source_id = :id"), {"id": source_id}
    )
    assert rows.scalar_one() == {
        "stories": {"one": {"fingerprint": "one"}, "two": {"fingerprint": "two"}}
    }
