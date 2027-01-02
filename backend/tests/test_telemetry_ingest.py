"""Per-source fetch and storage timings reach the ingestion consumer."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from app.services.ingest import run_ingest
from thedailytea_sdk.sdk import ProviderCapabilities


async def test_ingest_emits_fetch_and_storage_timings(monkeypatch):
    source_id = uuid.uuid4()
    source = SimpleNamespace(enabled=True, archived=False, plugin_id="test", config={})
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
    monkeypatch.setattr("app.services.ingest.fetch_with_auth_retry", AsyncMock(return_value=[]))
    monkeypatch.setattr("app.services.ingest.store_batch", AsyncMock(return_value=0))
    monkeypatch.setattr("app.services.ingest.budget_for", MagicMock())
    plugin = SimpleNamespace(
        manifest=SimpleNamespace(
            produces=(), consume_follows=False, capabilities=ProviderCapabilities()
        )
    )
    callback = MagicMock()
    await run_ingest(
        AsyncMock(),
        user_id=uuid.uuid4(),
        source_id=source_id,
        plugins={"test": plugin},  # type: ignore[bad-assignment]
        http=MagicMock(),
        on_stage=callback,
    )
    assert {call.args[0] for call in callback.call_args_list} == {"fetch", "store"}
    assert all(call.args[1] >= 0 and call.args[2] == "ok" for call in callback.call_args_list)
