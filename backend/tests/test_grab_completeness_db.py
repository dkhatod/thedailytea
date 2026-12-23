"""A stub whose content is larger than the budget: everything arrives after the owed drain.

Two papers follow the same six-story feed. One runs with `FETCH_PER_RUN = 2` (the story
budget binds), the other with the default (it does not). The budgeted run stores every
excerpt at once and queues the rest (`pending` counts stated honestly), drains the queue over
later runs, and every stored version ends byte-identical to the unbudgeted run — same
content hashes, same edition items.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.fetch import build_client
from app.plugins import fullstory
from app.plugins.host import LoadedPlugin
from app.repositories.item_payload import payload_object
from app.services.completeness import probe_debt, probe_scorecard
from app.services.refresh import refresh_profile_sources
from app.worker import work_tick
from tests.feeds import PUBLIC, sign_up

pytestmark = [pytest.mark.slow, pytest.mark.usefixtures("pin_press_clock")]

STORIES = 6
AT = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.UTC)
WORDS = " ".join(f"word{n}" for n in range(220))


def stub_feed() -> bytes:
    items = "".join(
        f"<item><title>Story {n}</title>"
        f"<link>https://stub.test/story/{n}</link>"
        f"<guid isPermaLink='false'>s{n}</guid>"
        "<pubDate>"
        + f"{(AT - dt.timedelta(hours=n + 1)).strftime('%a, %d %b %Y %H:%M:%S GMT')}"
        + "</pubDate>"
        "<description>A teaser paragraph with enough words to keep it as an excerpt.</description>"
        "</item>"
        for n in range(STORIES)
    )
    return (
        "<rss version='2.0' xmlns:content='http://purl.org/rss/1.0/modules/content/'>"
        f"<channel><title>Stub</title>{items}</channel></rss>"
    ).encode()


def story_page() -> bytes:
    return f"<html><body><article><p>{WORDS}</p></article></body></html>".encode()


class StubWeb:
    def __init__(self, *, delay_s: float = 0.0) -> None:
        self.requests: list[str] = []
        self.delay_s = delay_s

    async def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(str(request.url))
        if self.delay_s:
            await asyncio.sleep(self.delay_s)
        path = request.url.path
        if path == "/feed":
            return httpx.Response(200, content=stub_feed())
        if path == "/robots.txt":
            return httpx.Response(200, content=b"User-agent: *\n")
        if path.startswith("/story/"):
            return httpx.Response(200, content=story_page(), headers={"content-type": "text/html"})
        return httpx.Response(404)

    async def resolve(self, host: str, port: int) -> list[str]:
        return [PUBLIC]

    def client(self) -> httpx.AsyncClient:
        return build_client(inner=httpx.MockTransport(self.handler), resolver=self.resolve)


async def _paper(api: httpx.AsyncClient, users: list[str]) -> tuple[uuid.UUID, str]:
    user_id = await sign_up(api, users)
    r = await api.post("/v1/sources/feed", json={"url": "https://stub.test/feed", "verify": False})
    assert r.status_code == 201, r.text
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    return user_id, paper


async def _latest_hashes(session: AsyncSession, user_id: uuid.UUID) -> dict[str, str]:
    rows = await session.execute(
        text(
            "SELECT DISTINCT ON (i.id) i.external_id, encode(v.content_hash, 'hex')"
            " FROM items i JOIN item_versions v ON v.item_id = i.id"
            " WHERE i.user_id = :u ORDER BY i.id, v.revision DESC"
        ),
        {"u": user_id},
    )
    return dict(rows.all())


async def _latest_body(session: AsyncSession, user_id: uuid.UUID, external_id: str) -> str:
    row = await session.execute(
        text(
            "SELECT v.payload, v.payload_brotli FROM items i JOIN item_versions v"
            " ON v.item_id = i.id"
            " WHERE i.user_id = :u AND i.external_id = :e"
            " ORDER BY v.revision DESC LIMIT 1"
        ),
        {"u": user_id, "e": external_id},
    )
    found = row.one_or_none()
    if found is None:
        return ""
    return json.dumps(payload_object(found[0], found[1]))


async def _compose(
    api: httpx.AsyncClient,
    database: Database,
    stub: StubWeb,
    paper: str,
    plugins: dict[str, LoadedPlugin],
) -> list[str]:
    r = await api.post(f"/v1/profiles/{paper}/editions")
    assert r.status_code == 202, r.text
    job_id = r.json()["job_id"]
    async with stub.client() as http:
        await work_tick(database.session_factory, "test-worker", plugins=plugins, http=http)
    job = (await api.get(f"/v1/jobs/{job_id}")).json()
    assert job["status"] == "succeeded", job
    summary = (await api.get(f"/v1/profiles/{paper}/editions")).json()["items"][0]
    edition = (await api.get(f"/v1/editions/{summary['id']}")).json()
    return [item["title"] for item in edition["items"]]


async def test_budgeted_drain_arrives_byte_identical_to_the_unbudgeted_run(
    api: httpx.AsyncClient,
    database: Database,
    session: AsyncSession,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stub = StubWeb()

    # --- Budgeted paper: cap 2 stories per run, drain until the owed queue is empty.
    budgeted_user, budgeted_paper = await _paper(api, users)
    monkeypatch.setattr(fullstory, "FETCH_PER_RUN", 2)
    pendings: list[int] = []
    states: list[str] = []
    async with stub.client() as http:
        for _ in range(8):
            (result,) = await refresh_profile_sources(
                database.session_factory,
                user_id=budgeted_user,
                profile_id=uuid.UUID(budgeted_paper),
                plugins=plugins,
                http=http,
                now=lambda: AT,
            )
            pendings.append(result.items_pending)
            states.append(result.state)
            assert result.items_seen == STORIES
            if result.items_pending == 0:
                break
    assert pendings == [4, 2, 0], pendings
    assert states == ["pending", "pending", "ok"], states
    budgeted_hashes = await _latest_hashes(session, budgeted_user)
    assert len(budgeted_hashes) == STORIES
    fetched = 0
    for eid in budgeted_hashes:
        if "word219" in await _latest_body(session, budgeted_user, eid):
            fetched += 1
    assert fetched == STORIES, "every story body was fetched after the drain, not just its excerpt"
    budgeted_titles = await _compose(api, database, stub, budgeted_paper, plugins)

    # --- Control paper: the default budget covers the whole feed in one run.
    control_user, control_paper = await _paper(api, users)
    monkeypatch.setattr(fullstory, "FETCH_PER_RUN", 10)
    async with stub.client() as http:
        (control,) = await refresh_profile_sources(
            database.session_factory,
            user_id=control_user,
            profile_id=uuid.UUID(control_paper),
            plugins=plugins,
            http=http,
            now=lambda: AT,
        )
    assert control.items_pending == 0
    assert control.state == "ok"
    control_hashes = await _latest_hashes(session, control_user)
    assert budgeted_hashes == control_hashes, (
        "after the owed drain every stored version is sha-equal to the unbudgeted run"
    )

    # Edition identity: the drained pool prints the same stories as the unbudgeted paper
    # (placement order ties on random item ids, so the identity is the same multiset).
    control_titles = await _compose(api, database, stub, control_paper, plugins)
    assert sorted(budgeted_titles) == sorted(control_titles)
    assert sorted(budgeted_titles) == [f"Story {n}" for n in range(STORIES)]


async def test_probe_names_a_cut_source_deferred_from_source_state(
    api: httpx.AsyncClient,
    database: Database,
    session: AsyncSession,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """A source cut at the deadline has no IngestResult: probe_debt reads source_state."""
    user_id, paper = await _paper(api, users)
    stub = StubWeb()
    async with stub.client() as http:
        (first,) = await refresh_profile_sources(
            database.session_factory,
            user_id=user_id,
            profile_id=uuid.UUID(paper),
            plugins=plugins,
            http=http,
            now=lambda: AT,
        )
    assert first.status == "ok"

    cut_at = AT + dt.timedelta(minutes=1)
    slow = StubWeb(delay_s=0.5)
    async with slow.client() as http:
        results = await refresh_profile_sources(
            database.session_factory,
            user_id=user_id,
            profile_id=uuid.UUID(paper),
            plugins=plugins,
            http=http,
            deadline_s=0.05,
            now=lambda: cut_at,
        )
    assert results == [], results
    source_id = (
        await session.execute(text("SELECT id FROM sources WHERE user_id = :u"), {"u": user_id})
    ).scalar_one()
    when = (
        await session.execute(
            text("SELECT next_fetch_at FROM source_state WHERE source_id = :s"),
            {"s": source_id},
        )
    ).scalar_one()
    assert when is not None and when > cut_at, when

    now = cut_at + dt.timedelta(seconds=1)
    debt = await probe_debt(
        session,
        user_id=user_id,
        profile_id=uuid.UUID(paper),
        source_ids=[source_id],
        now=now,
    )
    assert debt["next_fetch_of"] == {str(source_id): when}
    per_source: dict[str, dict[str, Any]] = {
        str(source_id): {
            "label": "rss:Stub",
            "status": "ok",
            "error_code": None,
            "ingest_result": {},
        }
    }
    probe_scorecard(per_source, debt=debt, cancelled_sources=1, now=now)
    row = per_source[str(source_id)]
    assert row["state"] == "deferred", row
    assert row["completeness"]["next_check_at"] == when.isoformat()
    assert row["completeness"]["deferred_s"] == round((when - now).total_seconds())
