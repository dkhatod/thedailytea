"""The ingest result carries the plugin's pending count (ADR-0091 am. 03).

Regression: the pending counter was initialised after the plugin ran, so a run with a
queued story frontier reported 0 pending.
"""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

from app.plugins.host import LoadedPlugin
from app.services.ingest import run_ingest
from app.services.ingest_context import HostContext


async def test_a_plugins_pending_count_survives_into_the_ingest_result(monkeypatch) -> None:
    source_id = uuid.uuid4()
    source = SimpleNamespace(enabled=True, archived=False, plugin_id="test", config={})

    async def fake_fetch(*args: object, **kwargs: Any) -> list[object]:
        ctx = cast(HostContext, kwargs["ctx"])
        ctx.state["accounting"] = {"offered": 3, "fetched": 1, "pending": 2, "expired": 0}
        ctx.state["next_check_at"] = "2026-12-17T12:05:00+00:00"
        return []  # the items were stored earlier; the accounting is the result under test

    sources = MagicMock()
    sources.get = AsyncMock(return_value=source)
    sources.get_plugin_state = AsyncMock(return_value={})
    sources.set_plugin_state = AsyncMock()
    sources.record_outcome = AsyncMock()
    pool = MagicMock()
    pool.start_run = AsyncMock(return_value=1)
    pool.finish_run = AsyncMock()
    monkeypatch.setattr("app.services.ingest.SourceRepository", MagicMock(return_value=sources))
    monkeypatch.setattr("app.services.ingest.SourceNameRepository", MagicMock())
    monkeypatch.setattr("app.services.ingest.PoolRepository", MagicMock(return_value=pool))
    monkeypatch.setattr("app.services.ingest._plugin_config", AsyncMock(return_value={}))
    monkeypatch.setattr(
        "app.services.ingest.prepare_for_plugin", AsyncMock(return_value=(None, {}))
    )
    monkeypatch.setattr(
        "app.services.ingest.fetch_with_auth_retry", AsyncMock(side_effect=fake_fetch)
    )
    monkeypatch.setattr("app.services.ingest.store_batch", AsyncMock(return_value=0))
    monkeypatch.setattr("app.services.ingest.budget_for", MagicMock())
    plugin = SimpleNamespace(manifest=SimpleNamespace(produces=()))
    result = await run_ingest(
        AsyncMock(),
        user_id=uuid.uuid4(),
        source_id=source_id,
        plugins={"test": cast(LoadedPlugin, plugin)},
        http=MagicMock(),
    )
    assert result.items_pending == 2
    assert result.next_check_at is not None
    assert result.next_check_at.hour == 12
    assert result.status == "ok"
