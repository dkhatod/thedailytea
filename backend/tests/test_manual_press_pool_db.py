"""A manual press on a non-empty pool prints it as it stands; a background ingest refreshes.

End to end on Postgres: press two composes the pool it has and queues an `ingest` job; when
the worker claims that job the new post lands; press three prints it. A failing refresh after
a non-empty pool still prints the pool and the ingest job states the failure on the source.
An empty pool keeps the first-edition wait (test_generate_now_db owns that).
"""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text

from app.db import Database
from app.plugins.host import LoadedPlugin
from app.worker import work_tick
from tests.feeds import FakeWeb, feed, sign_up
from tests.source_add import add_source

pytestmark = [pytest.mark.slow, pytest.mark.usefixtures("pin_press_clock")]


async def _setup(api: httpx.AsyncClient, users: list[str]) -> str:
    await sign_up(api, users)
    r = await add_source(api, "substack", handle_or_url="demo")
    assert r.status_code == 201, r.text
    return (await api.get("/v1/profiles/default")).json()["id"]


async def _press(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    paper: str,
    *,
    plugins: dict[str, LoadedPlugin] | None,
) -> dict:
    r = await api.post(f"/v1/profiles/{paper}/editions")
    assert r.status_code == 202, r.text
    job_id = r.json()["job_id"]
    async with web.client() as http:
        await work_tick(database.session_factory, "test-worker", plugins=plugins, http=http)
    return (await api.get(f"/v1/jobs/{job_id}")).json()


async def _drain_ingest(
    database: Database, web: FakeWeb, plugins: dict[str, LoadedPlugin] | None
) -> None:
    """Run the worker until no pending job remains (the background ingest job)."""
    async with web.client() as http:
        for _ in range(3):
            async with database.session_factory() as session:
                pending = (
                    await session.execute(text("SELECT count(*) FROM jobs WHERE state = 'pending'"))
                ).scalar_one()
            if not pending:
                return
            await work_tick(database.session_factory, "test-worker", plugins=plugins, http=http)


async def _latest(api: httpx.AsyncClient, paper: str) -> tuple[dict, list[str]]:
    summary = (await api.get(f"/v1/profiles/{paper}/editions")).json()["items"][0]
    edition = (await api.get(f"/v1/editions/{summary['id']}")).json()
    return summary, [item["title"] for item in edition["items"]]


async def test_a_second_press_composes_the_pool_as_it_stands_and_a_background_ingest_refreshes(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper = await _setup(api, users)
    web.bodies["demo.substack.com"] = feed(("two", "Second post"), ("one", "First post"))
    assert (await _press(api, database, web, paper, plugins=plugins))["status"] == "succeeded"

    web.bodies["demo.substack.com"] = feed(
        ("three", "Third post"), ("two", "Second post"), ("one", "First post")
    )
    status = await _press(api, database, web, paper, plugins=plugins)
    assert status == {"status": "succeeded", "error": None, "reason": None}
    summary, titles = await _latest(api, paper)
    assert summary["number"] == 2
    assert sorted(titles) == ["First post", "Second post"], (
        "the press composes the pool as it stands: the new post arrives on the next edition"
    )

    # The press queued a background ingest job; when the worker claims it, the post lands.
    async with database.session_factory() as session:
        kinds = (
            await session.execute(
                text("SELECT kind, state FROM jobs WHERE kind = 'ingest' ORDER BY id")
            )
        ).all()
    assert ("ingest", "pending") in kinds, f"no background ingest job was queued: {kinds}"
    await _drain_ingest(database, web, plugins)

    status = await _press(api, database, web, paper, plugins=plugins)
    assert status["status"] == "succeeded"
    summary, titles = await _latest(api, paper)
    assert summary["number"] == 3
    assert "Third post" in titles, f"the background ingest fetched nothing new: {titles}"


async def test_a_failing_refresh_after_a_non_empty_pool_still_prints_rather_than_empty(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """The 2026-12-02 reason addressed: no empty edition, and the failure is stated."""
    paper = await _setup(api, users)
    web.bodies["demo.substack.com"] = feed(("one", "First post"))
    assert (await _press(api, database, web, paper, plugins=plugins))["status"] == "succeeded"

    web.bodies["demo.substack.com"] = None  # the source now answers 500
    status = await _press(api, database, web, paper, plugins=plugins)
    assert status["status"] == "succeeded", "the pool still has a post to print"
    summary, titles = await _latest(api, paper)
    assert summary["number"] == 2 and titles == ["First post"]

    await _drain_ingest(database, web, plugins)
    sources = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert sources[0]["last_run_status"] == "failed", "the background ingest states the failure"
