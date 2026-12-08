"""The product run applies the source cap before the facts builder."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.composition.pipeline import ItemRef
from app.repositories.editions import PoolCandidate, Profile, Source
from app.services import curated_compose as compose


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
        )
        for n in range(43)
    ]
    service = compose.CuratedComposeService(AsyncMock(), user_id=user_id)
    service._reads.load_sources = AsyncMock(return_value=[source])
    service._reads.load_pool = AsyncMock(
        return_value=SimpleNamespace(candidates=pool, refused_counts={})
    )
    service.facts = AsyncMock(return_value=({}, []))
    # The editor hands a variant set to the composer (ADR-0088 amendment 16 draft §2).
    service.editorial_set = AsyncMock(return_value=MagicMock())
    monkeypatch.setattr(compose, "edition_header", AsyncMock(return_value=(1, now.date(), {})))
    monkeypatch.setattr(compose, "load_style", lambda _: MagicMock())
    # The run reads the reader's followed desks through a repository; this test is the cap.
    monkeypatch.setattr(compose, "followed_style", AsyncMock(return_value=MagicMock()))
    monkeypatch.setattr(compose, "frozen_style", lambda _: {})
    monkeypatch.setattr(compose, "compose_plans", lambda **_: MagicMock())
    profile = Profile(profile_id, user_id, "Paper", {}, {})
    result = await service.run(profile, now=now)
    assert len(service.facts.await_args_list[0].args[0]) == 40
    assert service.editorial_set.await_args_list[0].kwargs["capped"] == {str(source_id): 3}
    assert len(result.left_out) == 3
