"""Default provisioning uses all configured examples without a running worker."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from app.onboarding.configured_defaults import CONFIGURED_DEFAULTS
from app.services import onboarding_setup


async def test_configured_defaults_are_followed_with_owner_and_profile(monkeypatch) -> None:
    follow = AsyncMock()
    monkeypatch.setattr(onboarding_setup, "_follow", follow)
    user_id, profile_id, now = uuid4(), uuid4(), datetime(2026, 10, 13, tzinfo=UTC)
    session = AsyncMock()
    session.execute.return_value = MagicMock()
    session.execute.return_value.mappings.return_value = []
    await onboarding_setup.follow_configured_defaults(
        session, user_id=user_id, profile_id=profile_id, now=now
    )
    assert follow.await_count == len(CONFIGURED_DEFAULTS)
    for call, source in zip(follow.await_args_list, CONFIGURED_DEFAULTS, strict=True):
        assert call.kwargs["user_id"] == user_id
        assert call.kwargs["profile_id"] == profile_id
        assert call.kwargs["plugin_id"] == source.plugin_id
        assert call.kwargs["config"] == source.config
        assert call.kwargs["alias"] == source.alias and call.kwargs["now"] == now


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
    profiles = SimpleNamespace(first=AsyncMock(return_value=None))
    sources = SimpleNamespace(ever_linked=AsyncMock(side_effect=[False, True]))
    monkeypatch.setattr(onboarding, "ProfileRepository", lambda *a, **k: profiles)
    monkeypatch.setattr(onboarding, "SourceRepository", lambda *a, **k: sources)
    monkeypatch.setattr(onboarding, "get_or_create_default", AsyncMock(return_value=profile))
    add_substack = AsyncMock()
    configured = AsyncMock()
    monkeypatch.setattr(onboarding, "add_substack", add_substack)
    monkeypatch.setattr(onboarding, "follow_configured_defaults", configured)

    await onboarding.prepare_first_paper(session, user_id=user_id, now=now)
    await onboarding.prepare_first_paper(session, user_id=user_id, now=now)

    assert add_substack.await_count == len(onboarding.STARTER_SOURCES)
    assert configured.await_count == 2
    configured.assert_awaited_with(session, user_id=user_id, profile_id=profile_id, now=now)
