"""First-run onboarding prepare defaults only for a new account."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4


async def test_prepare_first_paper_adds_mixed_defaults_only_once(monkeypatch) -> None:
    from app.services import onboarding_prepare as onboarding

    user_id, profile_id, now = uuid4(), uuid4(), datetime(2026, 10, 13, tzinfo=UTC)
    profile = SimpleNamespace(id=profile_id)
    session = AsyncMock()
    session.execute.return_value = MagicMock()
    session.execute.return_value.mappings.return_value.first.return_value = {
        "timezone": "UTC",
        "onboarded_at": None,
    }
    profiles = SimpleNamespace(first=AsyncMock(side_effect=[None, profile]))
    monkeypatch.setattr(onboarding, "ProfileRepository", lambda *a, **k: profiles)
    create = AsyncMock(return_value=profile)
    monkeypatch.setattr(onboarding, "get_or_create_default", create)
    add_substack = AsyncMock()
    configured = AsyncMock()
    monkeypatch.setattr(onboarding, "add_substack", add_substack)
    monkeypatch.setattr(onboarding, "follow_configured_defaults", configured)

    await onboarding.prepare_first_paper(session, user_id=user_id, now=now)
    await onboarding.prepare_first_paper(session, user_id=user_id, now=now)

    create.assert_awaited_once_with(session, user_id=user_id, now=now)
    assert add_substack.await_count == len(onboarding.STARTER_SOURCES)
    configured.assert_awaited_once_with(session, user_id=user_id, profile_id=profile_id, now=now)


async def test_prepare_first_paper_leaves_an_existing_paper_untouched(monkeypatch) -> None:
    from app.services import onboarding_prepare as onboarding

    user_id, profile_id, now = uuid4(), uuid4(), datetime(2026, 10, 13, tzinfo=UTC)
    profile = SimpleNamespace(id=profile_id)
    session = AsyncMock()
    session.execute.return_value = MagicMock()
    session.execute.return_value.mappings.return_value.first.return_value = {
        "timezone": "UTC",
        "onboarded_at": None,
    }
    profiles = SimpleNamespace(first=AsyncMock(return_value=profile))
    monkeypatch.setattr(onboarding, "ProfileRepository", lambda *a, **k: profiles)
    create = AsyncMock()
    monkeypatch.setattr(onboarding, "get_or_create_default", create)
    add_substack = AsyncMock()
    configured = AsyncMock()
    monkeypatch.setattr(onboarding, "add_substack", add_substack)
    monkeypatch.setattr(onboarding, "follow_configured_defaults", configured)

    result = await onboarding.prepare_first_paper(session, user_id=user_id, now=now)

    assert result is profile
    create.assert_not_awaited()
    add_substack.assert_not_awaited()
    configured.assert_not_awaited()
