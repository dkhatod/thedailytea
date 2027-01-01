"""Default provisioning uses all configured examples without a running worker."""

from datetime import UTC, datetime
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
