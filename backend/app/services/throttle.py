"""Fixed-window rate limits on signup and login attempts (docs/auth-and-api.md §1).

The counter lives in Postgres. The caller commits right after this returns, so
a rejected or failed signup still counts.
"""

from __future__ import annotations

import datetime as dt
import hashlib

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.errors import RateLimitedError
from app.repositories.auth_throttle import record_attempt

WINDOW = dt.timedelta(hours=1)
SIGNUP_SCOPE = "signup"
LOGIN_IP_SCOPE = "login_ip"
LOGIN_USER_SCOPE = "login_user"


def _key(value: str) -> str:
    # Hashed so the table never holds a raw address or username.
    return hashlib.sha256(value.encode()).hexdigest()


async def check_rate(
    session: AsyncSession,
    *,
    scope: str,
    subject: str,
    limit: int,
    now: dt.datetime | None = None,
) -> None:
    """Count one attempt for `subject` in `scope`. Raise when over `limit`."""
    now = now or dt.datetime.now(dt.UTC)
    start = now.replace(minute=0, second=0, microsecond=0)
    attempts = await record_attempt(
        session,
        scope=scope,
        key=_key(subject),
        window_start=start,
        purge_before=start - WINDOW,
    )
    if attempts > limit:
        retry_after = max(1, int((start + WINDOW - now).total_seconds()))
        raise RateLimitedError("too many attempts", retry_after=retry_after)


async def check_signup_rate(
    session: AsyncSession, *, client: str, limit: int, now: dt.datetime | None = None
) -> None:
    await check_rate(session, scope=SIGNUP_SCOPE, subject=client, limit=limit, now=now)


async def check_login_rate(
    session: AsyncSession,
    *,
    client: str,
    username: str,
    ip_limit: int,
    user_limit: int,
    now: dt.datetime | None = None,
) -> None:
    """Count a login attempt against the address and the username.

    Both counters are bumped before either limit is judged, so an attempt over
    one limit still counts toward the other. `username` is the raw lowercased
    input, valid or not, so the answer does not depend on whether it exists.
    """
    now = now or dt.datetime.now(dt.UTC)
    errors: list[RateLimitedError] = []
    for scope, subject, limit in (
        (LOGIN_IP_SCOPE, client, ip_limit),
        (LOGIN_USER_SCOPE, username, user_limit),
    ):
        try:
            await check_rate(session, scope=scope, subject=subject, limit=limit, now=now)
        except RateLimitedError as exc:
            errors.append(exc)
    if errors:
        raise max(errors, key=lambda e: e.retry_after)
