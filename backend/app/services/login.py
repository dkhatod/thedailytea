"""Login and logout (docs/auth-and-api.md §1).

Login counts the attempt first. The caller commits right after the count, so a
failed login still counts. It then checks the credential and opens a session in
the caller's transaction.
"""

from __future__ import annotations

import asyncio
import datetime as dt
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.auth.errors import InvalidUsernameError
from app.core.auth.passwords import hash_password, needs_rehash
from app.core.auth.provider import PasswordAuthProvider, create_session
from app.core.auth.service import revoke_session
from app.core.auth.signup_rules import normalize_username
from app.repositories.users import Account, UserRepository
from app.services.throttle import check_login_rate


@dataclass(frozen=True)
class LoginResult:
    account: Account
    raw_token: str
    expires_at: dt.datetime


def throttle_name(raw: str) -> str:
    """The username as the throttle key: trimmed and lowercased, valid or not."""
    return raw.strip().lower()


async def count_login_attempt(
    session: AsyncSession, settings: Settings, *, client: str, username: str
) -> None:
    await check_login_rate(
        session,
        client=client,
        username=throttle_name(username),
        ip_limit=settings.login_attempts_per_ip_per_hour,
        user_limit=settings.login_attempts_per_user_per_hour,
    )


async def login(
    session: AsyncSession,
    *,
    username: str,
    password: str,
    previous_token: str | None = None,
) -> LoginResult:
    """Check the credential and open a new session.

    A malformed username is the same `InvalidCredentialsError` as a wrong
    password, so the format rules cannot be probed. A session token that came
    with the request is revoked: login always issues a fresh token.
    """
    provider = PasswordAuthProvider()
    try:
        name = normalize_username(username)
    except InvalidUsernameError:
        # No account has the empty name, so this fails like any unknown user,
        # after the same hash work.
        name = ""
    account = await provider.authenticate_account(session, name, password)

    if needs_rehash(account.password_hash):
        fresh = await asyncio.to_thread(hash_password, password)
        await UserRepository(session).set_password_hash(account.id, fresh)

    if previous_token:
        await revoke_session(session, previous_token)
    raw_token, record = await create_session(session, account.id)
    return LoginResult(account=account, raw_token=raw_token, expires_at=record.expires_at)


async def logout(session: AsyncSession, *, token: str | None) -> None:
    """Delete the session behind `token`. A missing or unknown token is fine."""
    if token:
        await revoke_session(session, token)
