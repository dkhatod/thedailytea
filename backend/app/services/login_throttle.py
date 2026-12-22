"""Login throttle accounting shared by login and password-change routes."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.services.throttle import check_login_rate


def throttle_name(raw: str) -> str:
    """The username as the throttle key: trimmed and lowercased, valid or not."""
    return raw.strip().lower()


async def count_login_attempt(
    session: AsyncSession, settings: Settings, *, client: str, username: str
) -> None:
    if not settings.auth_throttles_on:
        return
    await check_login_rate(
        session,
        client=client,
        username=throttle_name(username),
        ip_limit=settings.login_attempts_per_ip_per_hour,
        user_limit=settings.login_attempts_per_user_per_hour,
    )
