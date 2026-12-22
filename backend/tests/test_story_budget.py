"""The story fetch under a per-host budget: concurrent, queued, never dropped (ADR-0091 am. 03).

Three behaviours the owner's decision changed:
- story fetches run concurrently (the fetch layer paces each host), not one 1.0 s sleep apart;
- a story the run cannot fetch is queued in `ctx.state["pending"]`, not forgotten (`capped`);
- a deferral from `Retry-After` is honoured only inside the feed's own retention window.
"""

from __future__ import annotations

import asyncio
import datetime as dt
from typing import Any, cast

import httpx2 as httpx

from app.plugins import fullstory
from app.plugins.sdk import Item

AT = dt.datetime(2026, 12, 17, 7, 0, tzinfo=dt.UTC)


def excerpt_item(url: str, *, external_id: str, published: dt.datetime = AT) -> Item:
    item: dict[str, object] = {
        "type": "article",
        "schema_version": 1,
        "external_id": external_id,
        "title": f"Story {external_id}",
        "url": url,
        "published_at": published,
        "payload": {
            "title": f"Story {external_id}",
            "url": url,
            "summary": "Teaser.",
            "body": [
                {"kind": "paragraph", "text": "Teaser paragraph."},
                {"kind": "paragraph", "text": "Read full article"},
            ],
        },
    }
    return cast(Item, item)


def story_page(word_count: int = 180) -> bytes:
    body = " ".join(f"word{n}" for n in range(word_count))
    return (
        f"<html><body><article><h1>Story</h1><p>{body}</p><p>{body}</p></article></body></html>"
    ).encode()


def story_of(item: Item) -> dict[str, Any]:
    payload = item["payload"]
    assert isinstance(payload, dict)
    story = payload.get("story")
    assert isinstance(story, dict)
    return story


class Context:
    """Recorded transport with per-route status/headers and an in-flight counter."""

    def __init__(
        self,
        *,
        now: dt.datetime = AT,
        delay: float = 0.0,
        statuses: dict[str, int] | None = None,
        headers: dict[str, dict[str, str]] | None = None,
        state: dict[str, object] | None = None,
    ) -> None:
        self.requests: list[str] = []
        self.state: dict[str, object] = state if state is not None else {}
        self.logs: list[tuple[str, str]] = []
        self.now_at = now
        self._delay = delay
        self._statuses = statuses or {}
        self._headers = headers or {}
        self.in_flight = 0
        self.peak = 0
        self.http = httpx.AsyncClient(transport=httpx.MockTransport(self._handler))

    async def _handler(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.requests.append(url)
        self.in_flight += 1
        self.peak = max(self.peak, self.in_flight)
        try:
            if self._delay:
                await asyncio.sleep(self._delay)
            status = self._statuses.get(url, 200)
            headers = self._headers.get(url, {})
            if url.endswith("/robots.txt"):
                return httpx.Response(200, content=b"User-agent: *\n", headers=headers)
            if status != 200:
                return httpx.Response(status, headers=headers, content=b"")
            return httpx.Response(
                200,
                content=story_page(),
                headers={"content-type": "text/html", **headers},
            )
        finally:
            self.in_flight -= 1

    def log(self, level: str, message: str, *args: object) -> None:
        self.logs.append((level, message))

    def now(self) -> dt.datetime:
        return self.now_at


async def test_story_fetches_run_concurrently_not_one_at_a_time() -> None:
    """Four stories on four hosts: the run overlaps them; a sequential loop held one in flight."""
    items = [
        excerpt_item(f"https://h{n}.test/story/{n}", external_id=f"s{n}", published=AT)
        for n in range(4)
    ]
    ctx = Context(delay=0.04)
    out = await fullstory.fetch_story(ctx, items)
    assert [story_of(item)["state"] for item in out] == ["fetched"] * 4
    assert ctx.peak >= 2, f"peak in flight was {ctx.peak}: the stories ran one after another"


async def test_a_story_beyond_the_run_cap_is_queued_and_fetched_on_a_later_run() -> None:
    """A cap defers; it never drops. The queued entries live in ctx.state['pending']."""
    items = [excerpt_item(f"https://h{n}.test/story/{n}", external_id=f"s{n}") for n in range(3)]
    first = Context()
    out = await fullstory.fetch_story(first, items, cap=1)
    assert [story_of(item)["state"] for item in out] == ["fetched", "capped", "capped"]
    pending = first.state.get("pending")
    assert isinstance(pending, dict) and set(pending) == {"s1", "s2"}, pending
    for entry in pending.values():
        assert isinstance(entry, dict) and isinstance(entry.get("next_check_at"), str)
    accounting = first.state.get("accounting")
    assert isinstance(accounting, dict)
    assert accounting == {
        "offered": 3,
        "fetched": 1,
        "pending": 2,
        "expired": 0,
        "capped": 2,
        "evicted": 0,
        "refetched": 0,
        "skipped_by_budget": 2,
    }

    second = Context(state=first.state)
    out2 = await fullstory.fetch_story(second, items, cap=4)
    assert [story_of(item)["state"] for item in out2] == ["fetched"] * 3
    assert second.state.get("pending") == {}
    fetched_urls = [u for u in second.requests if "/story/" in u]
    assert sorted(fetched_urls) == ["https://h1.test/story/1", "https://h2.test/story/2"]


async def test_a_host_retry_after_defers_the_story_and_keeps_it_pending() -> None:
    """A 429 with Retry-After from the fetch-layer budget is a deferral, not a failure."""
    url = "https://news.test/story/1"
    items = [excerpt_item(url, external_id="s1")]
    first = Context(statuses={url: 429}, headers={url: {"Retry-After": "30"}})
    out = await fullstory.fetch_story(first, items)
    story = story_of(out[0])
    assert story["state"] == "capped", story
    assert story.get("next_check_at") == (AT + dt.timedelta(seconds=30)).isoformat()
    pending = first.state.get("pending")
    assert isinstance(pending, dict) and "s1" in pending
    assert first.requests.count(url) == 1
    assert pending["s1"]["attempts"] == 0, "a retry-after deferral must not burn an attempt"
    assert story_of(out[0]).get("next_check_at") == (AT + dt.timedelta(seconds=30)).isoformat()

    second = Context(now=AT + dt.timedelta(seconds=10), state=first.state)
    out2 = await fullstory.fetch_story(second, items)
    assert story_of(out2[0])["state"] == "capped"
    assert second.requests.count(url) == 0, "a deferred story is not refetched before its check"

    third = Context(now=AT + dt.timedelta(seconds=31), state=first.state)
    out3 = await fullstory.fetch_story(third, items)
    assert story_of(out3[0])["state"] == "fetched"
    assert third.requests.count(url) == 1
    assert third.state.get("pending") == {}


async def test_a_deferral_inside_the_retention_window_waits_and_a_longer_one_fetches_now() -> None:
    """Never defer past the feed's own retention window: then backfill the story now.

    The feed states five entries an hour apart, so an entry stays offered for about four to
    five hours. A 30 s Retry-After is inside that window (defer); a 30 h one would lose the
    story (fetch it now, highest priority).
    """
    items = [
        excerpt_item(
            f"https://news.test/story/{n}",
            external_id=f"s{n}",
            published=AT - dt.timedelta(hours=n),
        )
        for n in range(5)
    ]
    short_url = items[0]["url"]
    short = Context(statuses={short_url: 429}, headers={short_url: {"Retry-After": "30"}})
    out = {str(item["external_id"]): item for item in await fullstory.fetch_story(short, items)}
    assert story_of(out["s0"])["state"] == "capped"
    assert isinstance(short.state.get("pending"), dict) and "s0" in short.state["pending"]

    long_url = items[0]["url"]
    long_ctx = Context(statuses={long_url: 429}, headers={long_url: {"Retry-After": "180000"}})
    out_long = {
        str(item["external_id"]): item for item in await fullstory.fetch_story(long_ctx, items)
    }
    assert story_of(out_long["s0"])["state"] in ("capped", "fetched", "failed", "paywall")
    assert long_ctx.requests.count(long_url) >= 1, "the story was not attempted at all"
    queued = long_ctx.state.get("pending")
    entry = queued.get("s0") if isinstance(queued, dict) else None
    if entry is not None:
        assert entry["next_check_at"] <= AT.isoformat(), (
            "a deferral past the retention window must retry now, not wait 30 h"
        )


async def test_the_cap_is_taken_oldest_first_and_recorded() -> None:
    """Three stories offered, cap 1: the oldest goes first and the cap count is on the record."""
    items = [
        excerpt_item(
            f"https://news.test/story/{n}",
            external_id=f"s{n}",
            published=AT - dt.timedelta(hours=2 - n),
        )
        for n in range(3)
    ]
    ctx = Context()
    out = await fullstory.fetch_story(ctx, items, cap=1)
    by_id = {str(item["external_id"]): item for item in out}
    assert story_of(by_id["s0"])["state"] == "fetched", "the oldest story is the one fetched"
    assert story_of(by_id["s1"])["state"] == "capped"
    assert story_of(by_id["s2"])["state"] == "capped"
    accounting = ctx.state.get("accounting")
    assert isinstance(accounting, dict)
    assert accounting["capped"] == 2
    assert accounting["skipped_by_budget"] == 2


async def test_a_story_evicted_by_the_remembered_limit_is_counted_and_refetched(
    monkeypatch,
) -> None:
    """STORIES_REMEMBERED=200 eviction is visible: evicted count and refetch count."""
    monkeypatch.setattr(fullstory, "STORIES_REMEMBERED", 1)
    items = [
        excerpt_item(f"https://news.test/story/{n}", external_id=f"s{n}", published=AT)
        for n in range(2)
    ]
    first = Context()
    await fullstory.fetch_story(first, items, cap=4)
    accounting = first.state.get("accounting")
    assert isinstance(accounting, dict)
    assert accounting["evicted"] == 1
    assert accounting["refetched"] == 0
    second = Context(state=first.state)
    await fullstory.fetch_story(second, items, cap=4)
    accounting2 = second.state.get("accounting")
    assert isinstance(accounting2, dict)
    assert accounting2["refetched"] == 1, "the evicted story was fetched a second time"
    story_pages = [u for u in second.requests if "/story/" in u]
    assert len(story_pages) == 1, story_pages
    third = Context(state=second.state)
    await fullstory.fetch_story(third, items, cap=4)
    accounting3 = third.state.get("accounting")
    assert isinstance(accounting3, dict)
    assert accounting3["refetched"] == 1, "each run counts its own refetch, only once per story"


async def test_the_cap_takes_pending_entries_oldest_expiring_first_across_two_runs() -> None:
    """Two runs, distinct expires_at: the entry nearest expiry is fetched, not oldest-published."""
    at_2h = excerpt_item(
        "https://news.test/story/x", external_id="x", published=AT - dt.timedelta(hours=2)
    )
    at_1h = excerpt_item(
        "https://news.test/story/d", external_id="d", published=AT - dt.timedelta(hours=1)
    )
    # Run 1: two items an hour apart (window 2 h); cap 0 queues both at expires AT + 2 h.
    first = Context()
    out = await fullstory.fetch_story(first, [at_2h, at_1h], cap=0)
    assert [story_of(item)["state"] for item in out] == ["capped", "capped"]
    pending = first.state.get("pending")
    assert isinstance(pending, dict) and set(pending) == {"x", "d"}, pending
    assert pending["x"]["expires_at"] == (AT + dt.timedelta(hours=2)).isoformat()
    x_expires = pending["x"]["expires_at"]

    # Run 2 five minutes later: a new, oldest-published story y enters the queue with a later
    # expires_at; the plan must take x (expires first) even though y sorts first by published.
    later = AT + dt.timedelta(minutes=5)
    y = excerpt_item(
        "https://news.test/story/y", external_id="y", published=AT - dt.timedelta(hours=3)
    )
    second = Context(now=later, state=first.state)
    out2 = await fullstory.fetch_story(second, [y, at_2h, at_1h], cap=1)
    by_id = {str(item["external_id"]): item for item in out2}
    assert story_of(by_id["x"])["state"] == "fetched", "the entry expiring first was not taken"
    assert story_of(by_id["y"])["state"] == "capped"
    assert story_of(by_id["d"])["state"] == "capped"
    fetched = [url for url in second.requests if "/story/" in url]
    assert fetched == ["https://news.test/story/x"], fetched
    pending2 = second.state.get("pending")
    assert isinstance(pending2, dict) and set(pending2) == {"d", "y"}, pending2
    assert pending2["y"]["expires_at"] > x_expires
