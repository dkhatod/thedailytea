"""Fixed-window rate limit on signup attempts (docs/auth-and-api.md §1).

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


def _client_key(client: str) -> str:
    # Hashed so the table never holds a raw address.
    return hashlib.sha256(client.encode()).hexdigest()


async def check_signup_rate(
    session: AsyncSession, *, client: str, limit: int, now: dt.datetime | None = None
) -> None:
    now = now or dt.datetime.now(dt.UTC)
    start = now.replace(minute=0, second=0, microsecond=0)
    attempts = await record_attempt(
        session,
        scope=SIGNUP_SCOPE,
        key=_client_key(client),
        window_start=start,
        purge_before=start - WINDOW,
    )
    if attempts > limit:
        retry_after = max(1, int((start + WINDOW - now).total_seconds()))
        raise RateLimitedError("too many signup attempts", retry_after=retry_after)
