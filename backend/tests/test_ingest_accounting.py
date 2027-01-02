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
from thedailytea_sdk.sdk import ProviderCapabilities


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
    plugin = SimpleNamespace(
        manifest=SimpleNamespace(
            produces=(), consume_follows=False, capabilities=ProviderCapabilities()
        )
    )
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


async def test_a_budget_skip_is_stated_in_the_result_and_the_state_is_closed(
    monkeypatch,
) -> None:
    """The plugin's skipped_by_budget reaches the result; the state word names the debt."""
    from app.services import source_state

    state, reason, _ = source_state.ingest_state(
        status="ok", error_code=None, pending=0, skipped_by_budget=4, next_check_at=None
    )
    assert state == source_state.SKIPPED_BY_BUDGET
    assert reason == {"kind": "budget", "code": "skipped", "params": {"count": 4}}

    pending_state, pending_reason, _ = source_state.ingest_state(
        status="ok", error_code=None, pending=2, skipped_by_budget=4, next_check_at=None
    )
    assert pending_state == source_state.PENDING
    assert pending_reason == {
        "kind": "story_frontier",
        "code": "queued",
        "params": {"pending": 2},
    }
    failed_state, failed_reason, _ = source_state.ingest_state(
        status="failed",
        error_code="unreachable",
        pending=0,
        skipped_by_budget=0,
        next_check_at=None,
    )
    assert failed_state == source_state.FAILED
    assert failed_reason == {"kind": "fetch", "code": "unreachable"}
    ok_state, ok_reason, _ = source_state.ingest_state(
        status="ok", error_code=None, pending=0, skipped_by_budget=0, next_check_at=None
    )
    assert (ok_state, ok_reason) == (source_state.OK, None)


def test_owed_pictures_are_an_unmeasured_reason_not_a_silent_ok() -> None:
    """Owed pictures name the debt: `unmeasured` with the count, never a bare `ok`."""
    import datetime as dt

    from app.services import source_state

    now = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.UTC)
    state, reason = source_state.persisted_state(
        last_status="ok",
        last_error=None,
        next_fetch_at=None,
        pending=0,
        owed_pictures=2,
        now=now,
    )
    assert state == source_state.OWED
    assert reason == {"kind": "picture", "code": "unmeasured", "params": {"count": 2}}


def test_a_deferred_source_is_named_not_silent() -> None:
    import datetime as dt

    from app.services import source_state

    now = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.UTC)
    when = now + dt.timedelta(seconds=120)
    state, reason = source_state.persisted_state(
        last_status="ok",
        last_error=None,
        next_fetch_at=when,
        pending=0,
        owed_pictures=0,
        now=now,
    )
    assert state == source_state.DEFERRED
    assert reason is not None
    assert reason["kind"] == "fetch" and reason["code"] == "deferred"
    assert reason["params"]["deferred_s"] == 120
    assert reason["params"]["next_check_at"] == when.isoformat()


async def test_a_plugins_skipped_budget_and_the_run_state_reach_the_result(monkeypatch) -> None:
    """A plugin budget (header skip / capped story / unread length) is counted and named."""
    source_id = uuid.uuid4()
    source = SimpleNamespace(enabled=True, archived=False, plugin_id="test", config={})

    async def fake_fetch(*args: object, **kwargs: object) -> list[object]:
        ctx = cast(Any, kwargs["ctx"])
        ctx.state["accounting"] = {"offered": 5, "skipped_by_budget": 3}
        ctx.state["next_check_at"] = "2026-12-17T12:05:00+00:00"
        return []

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
    pictures = MagicMock()
    pictures.stats.return_value = {"reads": 0, "deduped": 0, "skipped": 2}
    monkeypatch.setattr("app.services.ingest.budget_for", MagicMock(return_value=pictures))
    plugin = SimpleNamespace(
        manifest=SimpleNamespace(
            produces=(), consume_follows=False, capabilities=ProviderCapabilities()
        )
    )
    result = await run_ingest(
        AsyncMock(),
        user_id=uuid.uuid4(),
        source_id=source_id,
        plugins=cast("dict[str, Any]", {"test": plugin}),
        http=MagicMock(),
    )
    assert result.skipped_by_budget == 5, "header skipped (2) plus the plugin's (3)"
    assert result.state == "skipped_by_budget"
    assert result.reason == {"kind": "budget", "code": "skipped", "params": {"count": 5}}
