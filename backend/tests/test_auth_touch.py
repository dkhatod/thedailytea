"""The background session touch (TASK-DK0064). Pure; no database.

The touch is the sliding-expiry `UPDATE sessions SET last_seen_at,
expires_at`. Two claims matter:

1. It must not sit in the request path — it runs on its own connection.
2. It must not write more than the idle window can feel — a per-session
   cooldown suppresses the chatty client, and failures are swallowed: the
   touch is maintenance, and it must never take a user's request down with
   it.
"""

from __future__ import annotations

import datetime as dt
import uuid

from app.core.auth.sessions import ABSOLUTE_TTL, IDLE_TTL
from app.core.auth.touch import SessionToucher


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FakeSession:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.executed: list[dict] = []
        self.committed = 0

    async def execute(self, stmt: object, params: dict) -> None:
        if self.fail:
            raise RuntimeError("database down")
        self.executed.append(dict(params))

    async def commit(self) -> None:
        self.committed += 1


class _Context:
    def __init__(self, session: FakeSession) -> None:
        self._session = session

    async def __aenter__(self) -> FakeSession:
        return self._session

    async def __aexit__(self, *exc: object) -> bool:
        return False


class FakeFactory:
    def __init__(self, session: FakeSession) -> None:
        self.session = session

    def __call__(self) -> _Context:
        return _Context(self.session)


async def test_touch_writes_the_slide_and_commits() -> None:
    clock = FakeClock()
    toucher = SessionToucher(clock=clock)
    session = FakeSession()
    sid = uuid.uuid4()
    created = dt.datetime.now(dt.UTC)

    assert await toucher.touch(FakeFactory(session), session_id=sid, created_at=created)

    assert len(session.executed) == 1
    params = session.executed[0]
    # The written timestamp is wall-clock; the fake clock governs only cooldown.
    assert abs(
        (params["last_seen_at"] - dt.datetime.now(dt.UTC)).total_seconds()
    ) < 5
    # A fresh session slides the full idle window forward.
    assert abs(
        (params["expires"] - params["last_seen_at"]).total_seconds()
        - IDLE_TTL.total_seconds()
    ) < 5
    assert session.committed == 1


async def test_touch_clamps_to_the_absolute_maximum() -> None:
    """An old session's stored expiry never moves past `created + ABSOLUTE_TTL`."""
    clock = FakeClock()
    toucher = SessionToucher(clock=clock)
    session = FakeSession()
    sid = uuid.uuid4()
    created = dt.datetime.fromtimestamp(clock.now, dt.UTC) - dt.timedelta(days=29)

    await toucher.touch(FakeFactory(session), session_id=sid, created_at=created)
    assert session.executed[0]["expires"] == created + ABSOLUTE_TTL


async def test_cooldown_suppresses_a_chatty_client() -> None:
    clock = FakeClock()
    interval = dt.timedelta(minutes=1)
    toucher = SessionToucher(min_interval=interval, clock=clock)
    session = FakeSession()
    sid = uuid.uuid4()
    created = dt.datetime.now(dt.UTC)

    await toucher.touch(FakeFactory(session), session_id=sid, created_at=created)
    clock.advance(interval.total_seconds() - 1)
    assert not await toucher.touch(FakeFactory(session), session_id=sid, created_at=created)
    clock.advance(1)
    assert await toucher.touch(FakeFactory(session), session_id=sid, created_at=created)
    assert len(session.executed) == 2


async def test_cooldown_is_per_session() -> None:
    clock = FakeClock()
    toucher = SessionToucher(clock=clock)
    session = FakeSession()
    created = dt.datetime.now(dt.UTC)
    a, b = uuid.uuid4(), uuid.uuid4()

    assert await toucher.touch(FakeFactory(session), session_id=a, created_at=created)
    assert await toucher.touch(FakeFactory(session), session_id=b, created_at=created)
    assert len(session.executed) == 2


async def test_a_database_failure_is_swallowed() -> None:
    clock = FakeClock()
    toucher = SessionToucher(clock=clock)
    session = FakeSession(fail=True)
    sid = uuid.uuid4()

    # Must not raise: the touch is fire-and-forget maintenance.
    await toucher.touch(FakeFactory(session), session_id=sid, created_at=dt.datetime.now(dt.UTC))
    assert session.committed == 0
