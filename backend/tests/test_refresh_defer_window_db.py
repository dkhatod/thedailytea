"""A stub feed that forgets items after N: a bounded deferral keeps them (real Postgres).

Five items thirty seconds apart are a 150 s window. A source cut at the deadline would be
deferred 300 s by the plain rule — past the window — and the newest post offered when it was
cut would be gone by the next check. The bounded rule re-attempts inside the window, so the
post is stored, sha-equal to the run that was never cut.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.fetch import build_client
from app.plugins.host import LoadedPlugin
from app.services.refresh import refresh_profile_sources
from tests.feeds import PUBLIC, sign_up

pytestmark = pytest.mark.slow

T0 = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.UTC)
CADENCE = dt.timedelta(seconds=30)
DEPTH = 5
WORDS = " ".join(f"w{n}" for n in range(360))


def post_moment(k: int) -> dt.datetime:
    return T0 - CADENCE * (DEPTH - 1) + CADENCE * k


def feed_doc(now: dt.datetime) -> bytes:
    """The newest `DEPTH` posts published at or before `now` (older ones are forgotten)."""
    newest = max(k for k in range(40) if post_moment(k) <= now)
    posts = range(max(0, newest - DEPTH + 1), newest + 1)
    items = "".join(
        f"<item><title>Post {k}</title>"
        f"<link>https://demo.test/p/{k}</link>"
        f"<guid isPermaLink='false'>p{k}</guid>"
        f"<pubDate>{post_moment(k).strftime('%a, %d %b %Y %H:%M:%S GMT')}</pubDate>"
        f"<content:encoded><![CDATA[<p>{WORDS}</p>]]></content:encoded>"
        "</item>"
        for k in posts
    )
    return (
        "<rss version='2.0' xmlns:content='http://purl.org/rss/1.0/modules/content/'>"
        f"<channel><title>Stub</title>{items}</channel></rss>"
    ).encode()


class _Stub:
    """A feed whose answer depends on the clock; `slow` answers past any test deadline."""

    def __init__(self, now: dt.datetime, *, slow: bool = False) -> None:
        self.now = now
        self.slow = slow
        self.slow_entries: asyncio.Queue[None] = asyncio.Queue()

    async def handler(self, request: httpx.Request) -> httpx.Response:
        if self.slow:
            self.slow_entries.put_nowait(None)
            await asyncio.Event().wait()
        return httpx.Response(200, content=feed_doc(self.now))

    async def resolve(self, host: str, port: int) -> list[str]:
        return [PUBLIC]

    def client(self) -> httpx.AsyncClient:
        return build_client(inner=httpx.MockTransport(self.handler), resolver=self.resolve)


async def _paper_with_feed(api: httpx.AsyncClient, users: list[str]) -> tuple[uuid.UUID, uuid.UUID]:
    user_id = await sign_up(api, users)
    r = await api.post(
        "/v1/sources/feed",
        json={"url": "https://stub.test/feed", "verify": False},
    )
    assert r.status_code == 201, r.text
    paper = (await api.get("/v1/papers/default")).json()
    return user_id, uuid.UUID(paper["id"])


async def _stored(session: AsyncSession, user_id: uuid.UUID) -> dict[str, str]:
    rows = await session.execute(
        text(
            "SELECT iv.title, encode(iv.content_hash, 'hex') FROM item_versions iv"
            " WHERE iv.user_id = :u"
        ),
        {"u": user_id},
    )
    return dict(rows.all())


async def _next_fetch_at(session: AsyncSession, user_id: uuid.UUID) -> dt.datetime | None:
    row = await session.execute(
        text(
            "SELECT st.next_fetch_at FROM source_state st"
            " JOIN sources s ON s.id = st.source_id WHERE s.user_id = :u"
        ),
        {"u": user_id},
    )
    return row.scalar_one_or_none()


async def _wait_all(tasks, remaining_s):
    return await asyncio.wait(tasks, return_when=asyncio.ALL_COMPLETED)


async def _refresh(
    database: Database,
    *,
    user_id: uuid.UUID,
    paper: uuid.UUID,
    plugins: dict[str, LoadedPlugin],
    stub: _Stub,
    now: dt.datetime,
    deadline_s: float = 2.0,
    wait=None,
) -> list[tuple[str, int, int]]:
    async with stub.client() as http:
        results = await refresh_profile_sources(
            database.session_factory,
            user_id=user_id,
            profile_id=paper,
            plugins=plugins,
            http=http,
            deadline_s=deadline_s,
            now=lambda: now,
            wait=wait or _wait_all,
        )
    return [(r.status, r.items_new, r.items_seen) for r in results]


async def test_a_forgetting_feed_does_not_lose_the_post_offered_when_the_run_was_cut(
    api: httpx.AsyncClient,
    database: Database,
    session: AsyncSession,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    user_id, paper = await _paper_with_feed(api, users)
    # Run 1 (fast) stores the five posts that exist: the history states a 150 s window.
    first = await _refresh(
        database, user_id=user_id, paper=paper, plugins=plugins, stub=_Stub(T0), now=T0
    )
    assert first == [("ok", 5, 5)], first

    # Run 2 at T0+30 s: post 5 is offered and the source is cut at the deadline.
    cut_at = T0 + dt.timedelta(seconds=30)
    cut_stub = _Stub(cut_at, slow=True)
    cut_waits = 0

    async def cut_at_deadline(tasks, remaining_s):
        nonlocal cut_waits
        cut_waits += 1
        await cut_stub.slow_entries.get()
        return set(), set(tasks)

    await _refresh(
        database,
        user_id=user_id,
        paper=paper,
        plugins=plugins,
        stub=cut_stub,
        now=cut_at,
        deadline_s=0.05,
        wait=cut_at_deadline,
    )
    assert cut_waits == 2
    window_s = (DEPTH * CADENCE).total_seconds()
    when = await _next_fetch_at(session, user_id)
    assert when is not None
    assert when <= cut_at + dt.timedelta(seconds=window_s), (
        f"deferral {when.isoformat()} outlives the 150 s feed window"
    )
    assert when > cut_at, "a cut source still waits, just inside its own window"

    # Run 3 at the bounded check: post 5 is still offered and arrives.
    check_at = when + dt.timedelta(seconds=1)
    await _refresh(
        database,
        user_id=user_id,
        paper=paper,
        plugins=plugins,
        stub=_Stub(check_at),
        now=check_at,
    )
    stored = await _stored(session, user_id)
    assert "Post 5" in stored, sorted(stored)

    # The same feed fetched every run with no cut stores the same bytes for that post.
    control_user, control_paper = await _paper_with_feed(api, users)
    for moment in (T0, check_at):
        await _refresh(
            database,
            user_id=control_user,
            paper=control_paper,
            plugins=plugins,
            stub=_Stub(moment),
            now=moment,
        )
    control = await _stored(session, control_user)
    assert control["Post 5"] == stored["Post 5"], "the cut run stored different bytes for Post 5"
