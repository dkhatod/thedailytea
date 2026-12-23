"""Add a Substack, press "generate now", run the worker: the edition has the posts.

The whole user path for TASK-AS0001's two stories, end to end on a real
Postgres: the API (`POST /v1/sources/substack`, `POST .../editions`,
`GET /v1/jobs/{id}`, the edition reads), the job queue, the worker's
`work_tick` (claim → refresh sources → compose → finish), the real RSS plugin
and the fetch-layer guard. Only the network is faked (`FakeWeb`).

`work_tick` had no test before this file, which is how a `json.loads()` on the
already-decoded `jsonb` payload failed every job with `bad_payload`. A new paper
composes on the curated engine (docs/decisions.md "one engine"), so a press keeps
its promises: a refusal fails the job and writes no edition (ADR-0089 §2).
Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

import httpx
import pytest

from app.db import Database
from app.plugins.host import LoadedPlugin
from app.worker import work_tick
from tests.feeds import FakeWeb, feed, sign_up

pytestmark = [pytest.mark.slow, pytest.mark.usefixtures("pin_press_clock")]


async def _setup(api: httpx.AsyncClient, users: list[str]) -> str:
    """A signed-in user who follows `demo`; returns their paper id."""
    await sign_up(api, users)
    r = await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})
    assert r.status_code == 201, r.text
    return (await api.get("/v1/profiles/default")).json()["id"]


async def _generate(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    paper: str,
    *,
    plugins: dict[str, LoadedPlugin] | None,
) -> dict:
    """Press "generate now", run one worker tick, return the job status."""
    r = await api.post(f"/v1/profiles/{paper}/editions")
    assert r.status_code == 202, r.text
    job_id = r.json()["job_id"]
    async with web.client() as http:
        await work_tick(database.session_factory, "test-worker", plugins=plugins, http=http)
    return (await api.get(f"/v1/jobs/{job_id}")).json()


async def _latest(api: httpx.AsyncClient, paper: str) -> tuple[dict, list[str]]:
    """The newest edition's summary row and its item titles."""
    summary = (await api.get(f"/v1/profiles/{paper}/editions")).json()["items"][0]
    edition = (await api.get(f"/v1/editions/{summary['id']}")).json()
    return summary, [item["title"] for item in edition["items"]]


async def test_generate_now_fetches_the_substack_and_shows_its_posts(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper = await _setup(api, users)
    web.bodies["demo.substack.com"] = feed(("two", "Second post"), ("one", "First post"))

    status = await _generate(api, database, web, paper, plugins=plugins)
    assert status == {"status": "succeeded", "error": None, "reason": None}

    summary, titles = await _latest(api, paper)
    assert summary["number"] == 1
    assert summary["item_count"] == 2
    assert sorted(set(titles)) == ["First post", "Second post"]

    # The press printed on the curated engine and the edition says which drew it
    # (`composer_version`, ADR-0089 §4). Where a post stands is the page plan's now,
    # covered by `test_curated_compose_db.py` and `test_curated_open_from_the_page.py`.
    edition = (await api.get(f"/v1/editions/{summary['id']}")).json()
    assert edition["composer_version"].startswith("curated/"), edition["composer_version"]

    # The source is no longer "not fetched yet" on /home.
    sources = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert (sources[0]["health"], sources[0]["last_run_status"]) == ("ok", "ok")


async def test_a_second_generate_composes_the_pool_and_the_background_ingest_adds_the_post(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """ADR-0009 am. 01: a press on a non-empty pool prints it as it stands; the queued ingest
    job finishes the refresh, and the next press prints the new post."""
    paper = await _setup(api, users)
    web.bodies["demo.substack.com"] = feed(("two", "Second post"), ("one", "First post"))
    await _generate(api, database, web, paper, plugins=plugins)

    web.bodies["demo.substack.com"] = feed(
        ("three", "Third post"), ("two", "Second post"), ("one", "First post")
    )
    status = await _generate(api, database, web, paper, plugins=plugins)
    assert status["status"] == "succeeded"
    summary, titles = await _latest(api, paper)
    assert summary["number"] == 2 and sorted(titles) == ["First post", "Second post"]

    async with web.client() as http:
        await work_tick(database.session_factory, "test-worker", plugins=plugins, http=http)
    status = await _generate(api, database, web, paper, plugins=plugins)
    assert status["status"] == "succeeded"
    summary, titles = await _latest(api, paper)
    assert summary["number"] == 3 and "Third post" in titles, titles


async def test_a_failing_substack_fails_the_job_and_writes_no_edition(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """Fail small: the fetch fails, the source states it, and the job says why.

    The legacy engine printed an empty edition; a curated paper that cannot print
    fails the job and writes nothing (ADR-0089 §2). The exact stage is the engine's
    to say: `test_curated_compose_db.py` (test_an_empty_pool_fails...) pins it.
    """
    paper = await _setup(api, users)
    web.bodies["demo.substack.com"] = None  # 500

    status = await _generate(api, database, web, paper, plugins=plugins)
    assert status["status"] == "failed"
    assert status["error"]["code"] == "curated-failed"
    assert status["error"]["category"] == "validation"
    assert status["error"]["retryable"] is False
    reason = status["error"]["reason"]
    assert (reason["kind"], reason["code"]) == ("composer", "curated-failed"), reason
    assert set(reason["params"]) == {"stage", "error"}, "a reason is structured, never prose"

    # The refusal is atomic: the paper is unchanged, not half printed.
    assert (await api.get(f"/v1/profiles/{paper}/editions")).json()["items"] == []
    # The failure that started it is stated on the source, not lost with the job.
    sources = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert (sources[0]["last_run_status"], sources[0]["last_run_error"]) == (
        "failed",
        "unreachable",
    )


async def test_without_plugins_the_worker_composes_from_the_pool(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """`plugins=None` composes only, no fetch (the pre-refresh behaviour); also the
    payload-bug regression (the job must succeed, not fail `bad_payload`)."""
    paper = await _setup(api, users)
    web.bodies["demo.substack.com"] = feed(("one", "First post"))
    assert (await _generate(api, database, web, paper, plugins=plugins))["status"] == "succeeded"

    # Only a fetch could put this post in the pool: the next press must not run one.
    web.bodies["demo.substack.com"] = feed(("two", "Second post"), ("one", "First post"))
    status = await _generate(api, database, web, paper, plugins=None)
    assert status == {"status": "succeeded", "error": None, "reason": None}

    summary, titles = await _latest(api, paper)
    assert summary["number"] == 2
    assert titles == ["First post"], titles
