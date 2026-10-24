"""The session touch: the sliding-expiry update, off the request path.

`verify_session` no longer writes `last_seen_at`: every authenticated request
paying for that `UPDATE` + `commit` in the cloud round-trip budget made each
click measurably slower. Instead the API dependency schedules this fire-and-
forget task after the request is verified. It runs on its own connection from
the pool, so it never holds the request's session open.

A per-session cooldown suppresses the chatty client: each touch moves the
stored `expires_at` by at most `IDLE_TTL`, and the idle window is days, so
writes spaced a minute apart slide the expiry without feeling the gap.
Failures are swallowed — the touch is maintenance, and it must never take a
user's request down with it.
"""

from __future__ import annotations

import datetime as dt
import time
import uuid
from collections.abc import Callable

from sqlalchemy import text

from app.core.auth.sessions import next_expiry, now_utc

MIN_TOUCH_INTERVAL = dt.timedelta(minutes=1)

_UPDATE = text(
    "UPDATE sessions"
    " SET last_seen_at = :last_seen_at, expires_at = :expires"
    " WHERE id = :id"
)


class SessionToucher:
    """Decides when a session deserves a touch and performs it off-path."""

    def __init__(
        self,
        *,
        min_interval: dt.timedelta = MIN_TOUCH_INTERVAL,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._min_interval = min_interval
        self._clock = clock
        self._last: dict[uuid.UUID, float] = {}

    def due(self, session_id: uuid.UUID) -> bool:
        """True when the session is outside its cooldown window."""
        last = self._last.get(session_id)
        if last is None:
            return True
        return self._clock() - last >= self._min_interval.total_seconds()

    async def touch(
        self, session_factory: object, *, session_id: uuid.UUID, created_at: dt.datetime
    ) -> bool:
        """Slide the session's expiry once, on its own connection.

        Returns True when it wrote, False when the cooldown suppressed it or
        the write failed. Never raises.
        """
        now_mono = self._clock()
        if not self.due(session_id):
            return False

        now = now_utc()
        try:
            factory = session_factory  # async_sessionmaker(engine, ...)
            async with factory() as session:  # type: ignore[operator]
                await session.execute(
                    _UPDATE,
                    {
                        "last_seen_at": now,
                        "expires": next_expiry(created_at=created_at, now=now),
                        "id": session_id,
                    },
                )
                await session.commit()
        except Exception:
            # The request that scheduled this is long gone and there is no
            # one to tell. A lost touch only delays the expiry slide.
            self._last.pop(session_id, None)
            return False
        self._last[session_id] = now_mono
        if len(self._last) > 4096:  # bound: sessions expire, entries should too
            self._last.clear()
        return True
