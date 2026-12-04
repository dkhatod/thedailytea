"""First-edition refresh reports source outcomes, including deadline cancellation."""

import asyncio
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from app.services.refresh import refresh_profile_sources


async def test_cancelled_source_is_reported_without_content(monkeypatch):
    source_id = uuid.uuid4()
    linked = SimpleNamespace(source=SimpleNamespace(id=source_id, enabled=True), muted=False)
    repo = MagicMock()
    repo.list_for_profile = AsyncMock(return_value=[linked])
    monkeypatch.setattr("app.services.refresh.SourceRepository", MagicMock(return_value=repo))

    async def slow(*args, **kwargs):
        await asyncio.sleep(10)

    monkeypatch.setattr("app.services.refresh.run_ingest", slow)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=AsyncMock())
    context.__aexit__ = AsyncMock(return_value=None)
    callback = MagicMock()
    await refresh_profile_sources(
        MagicMock(return_value=context),
        user_id=uuid.uuid4(),
        profile_id=uuid.uuid4(),
        plugins={},
        http=MagicMock(),
        deadline_s=0.01,
        on_source=callback,
    )
    assert callback.call_args.args[0] == source_id
    assert callback.call_args.args[1] >= 0
    assert callback.call_args.args[2] == "cancelled"
