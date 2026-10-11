"""Signup (docs/auth-and-api.md §1-2, docs/user-flows.md §1).

Creates the account and its first session in the caller's transaction. The
caller commits, so a failure at any step leaves no user behind.
"""

from __future__ import annotations

import asyncio
import datetime as dt
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, SignupMode
from app.core.auth.errors import EmailTakenError, SignupClosedError
from app.core.auth.passwords import hash_password, validate_password
from app.core.auth.provider import create_session
from app.core.auth.signup_rules import normalize_email, normalize_username, resolve_timezone
from app.repositories.instance_settings import get_setting
from app.repositories.users import CreatedUser, UserRepository


@dataclass(frozen=True)
class SignupResult:
    user: CreatedUser
    raw_token: str
    expires_at: dt.datetime


async def _signup_mode(session: AsyncSession, settings: Settings) -> SignupMode:
    """`instance_settings.signup_mode`, else the first-start default (§2).

    An unreadable stored value means closed, not open.
    """
    stored = await get_setting(session, "signup_mode")
    if stored is None:
        return settings.signup_mode
    try:
        return SignupMode(stored)
    except ValueError:
        return SignupMode.CLOSED


async def signup(
    session: AsyncSession,
    settings: Settings,
    *,
    username: str,
    password: str,
    email: str | None = None,
    timezone: str | None = None,
) -> SignupResult:
    # Only `open` signs people up. Invites are not implemented, so `invite`
    # fails closed like `closed`.
    if await _signup_mode(session, settings) is not SignupMode.OPEN:
        raise SignupClosedError("signup is closed")

    username = normalize_username(username)
    email = normalize_email(email)
    timezone = resolve_timezone(timezone, default=settings.timezone)
    validate_password(password)

    # Argon2 is ~100 ms of CPU; keep it off the event loop.
    password_hash = await asyncio.to_thread(hash_password, password)

    users = UserRepository(session)
    try:
        user = await users.create(
            username=username, email=email, timezone=timezone, password_hash=password_hash
        )
    except EmailTakenError:
        # A taken email must not be visible to the caller (open decision 4).
        # Nothing in the MVP reads email, so the account is made without it.
        user = await users.create(
            username=username, email=None, timezone=timezone, password_hash=password_hash
        )
    raw_token, record = await create_session(session, user.id)
    return SignupResult(user=user, raw_token=raw_token, expires_at=record.expires_at)
