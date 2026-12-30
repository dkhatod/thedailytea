"""The product run applies the source cap before the facts builder."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.core.item_ref import ItemRef
from app.repositories.curated_history import CuratedMemory
from app.repositories.editions import PoolCandidate, PoolRead, Profile, Source
from app.services import curated_compose as compose
from app.services import curated_inputs


@pytest.mark.asyncio
async def test_run_caps_before_facts_and_hands_count_to_editor(monkeypatch) -> None:
    now = datetime(2026, 11, 16, tzinfo=UTC)
    source_id, user_id, profile_id = uuid4(), uuid4(), uuid4()
    source = Source(source_id, "Source", "source", 1, ())
    pool = [
        PoolCandidate(
            ItemRef(uuid4(), uuid4(), None, now - timedelta(minutes=n), now, "source", "article"),
            source_id,
            "title",
            None,
            {},
            content_hash=bytes([n]) * 32,
        )
        for n in range(43)
    ]
    service = compose.CuratedComposeService(AsyncMock(), user_id=user_id)
    service._reads.load_sources = AsyncMock(return_value=[source])
    service._reads.load_pool = AsyncMock(return_value=PoolRead(pool, [], {}))
    service._history.read = AsyncMock(return_value=CuratedMemory())
    service._desks.list = AsyncMock(return_value=[])
    service._plugins.plugins = AsyncMock(return_value={source_id: "test"})
    service.facts = AsyncMock(return_value=({}, []))
    service.editorial_set = AsyncMock(return_value=MagicMock())
    monkeypatch.setattr(
        curated_inputs, "edition_header", AsyncMock(return_value=(1, now.date(), {}))
    )
    monkeypatch.setattr(curated_inputs, "source_configs", AsyncMock(return_value={}))
    monkeypatch.setattr(curated_inputs, "credits_for_sources", AsyncMock(return_value={}))
    monkeypatch.setattr(curated_inputs, "load_plugin_declarations", AsyncMock(return_value={}))
    monkeypatch.setattr(curated_inputs, "frozen_style", lambda _: {"intercepted": True})
    monkeypatch.setattr(compose, "compose_plans", lambda **_: MagicMock())
    profile = Profile(profile_id, user_id, "Paper", {"timezone": "UTC"})
    result = await service.run(profile, now=now)
    assert len(service.facts.await_args_list[0].args[0]) == 40
    assert service.editorial_set.await_args_list[0].kwargs["capped"] == {str(source_id): 3}
    assert len(result.left_out) == 3
    assert result.frozen_layout == {"intercepted": True}
