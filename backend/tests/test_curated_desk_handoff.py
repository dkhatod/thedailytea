"""The compose service hands paper-specific membership to the editor."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.services import curated_compose
from tests.test_curated_contracts import editorial_plan


@pytest.mark.asyncio
async def test_editor_receives_source_membership(monkeypatch: pytest.MonkeyPatch) -> None:
    source_id, user_id, profile_id = uuid4(), uuid4(), uuid4()
    service = curated_compose.CuratedComposeService(AsyncMock(), user_id=user_id)
    service._history.read = AsyncMock(return_value=SimpleNamespace(featured={}, opened=set()))
    # The reader has stated no desk choice, so no section is hidden, moved or re-roomed.
    service._desks.list = AsyncMock(return_value=[])
    captured = []
    # The editor now prices what prints; the service passes the style's speed and fit lever.
    monkeypatch.setattr(
        curated_compose,
        "edit",
        lambda edition, **_kwargs: captured.append(edition) or editorial_plan(),
    )
    now = datetime(2026, 11, 16, tzinfo=UTC)
    profile = curated_compose.Profile(
        id=profile_id, user_id=user_id, name="Paper", layout={}, schedule={}
    )
    source = curated_compose.Source(
        source_id=source_id, name="News", alias="news", priority=3, tags=(), desk="local"
    )
    await service.editorial(
        profile=profile,
        now=now,
        day=now.date(),
        edition_id=uuid4(),
        facts={},
        sources=[source],
        cut_rule=HOUSE_RULE,
    )
    assert captured[0].source_desks == {str(source_id): "local"}
