"""Add a Substack, press "generate now", run the worker: the edition has the posts.

The whole user path for TASK-AS0001's two stories, end to end on a real
Postgres: the API (`POST /v1/sources/substack`, `POST .../editions`,
`GET /v1/jobs/{id}`, the edition reads), the job queue, the worker's
`work_tick` (claim → refresh sources → compose → finish), the real RSS plugin
and the fetch-layer guard. Only the network is faked (`FakeWeb`).

`work_tick` had no test before this file, which is how a `json.loads()` on the
already-decoded `jsonb` payload failed every job with `bad_payload`.

Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

import httpx
import pytest

from app.db import Database
from app.plugins.host import LoadedPlugin
from app.worker import work_tick
from tests.feeds import FakeWeb, feed, sign_up

pytestmark = pytest.mark.slow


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
    status = (await api.get(f"/v1/jobs/{job_id}")).json()
    return status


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
    # The item count is items, not placements: a teaser and the full story it
    # points at are one item printed twice.
    assert summary["item_count"] == 2
    assert sorted(set(titles)) == ["First post", "Second post"]

    # A front-page teaser names the page where its story prints in full
    # (docs/page-contract.md §3, ADR-0020).
    edition = (await api.get(f"/v1/editions/{summary['id']}")).json()
    first = [item for item in edition["items"] if item["title"] == "First post"]
    # The assertions below read the legacy composer's placement `display`:
    # `unit`, `page` and `continues_on_page` (docs/page-contract.md §3, ADR-0020).
    # A curated paper's rows carry no page and an empty display (ADR-0089 §5), so
    # name that cause here instead of failing in an empty `next()` or a key read.
    units = [(item.get("display") or {}).get("unit") for item in first]
    assert "story" in units and {"brief", "rail"} & set(units), (
        f"'First post' printed as {units}, with no front-page teaser: this test"
        f" reads the legacy composer's placements, and this edition's"
        f" composer_version is {edition.get('composer_version')!r}"
    )
    teaser = next(item for item in first if item["display"].get("unit") in ("brief", "rail"))
    story = next(item for item in first if item["display"].get("unit") == "story")
    assert story is not teaser
    if story["page"] != teaser["page"]:
        assert teaser["continues_on_page"] == story["page"]

    # The source is no longer "not fetched yet" on /home.
    sources = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert (sources[0]["health"], sources[0]["last_run_status"]) == ("ok", "ok")


async def test_a_second_generate_shows_only_new_posts(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper = await _setup(api, users)
    web.bodies["demo.substack.com"] = feed(("two", "Second post"), ("one", "First post"))
    await _generate(api, database, web, paper, plugins=plugins)

    web.bodies["demo.substack.com"] = feed(
        ("three", "Third post"), ("two", "Second post"), ("one", "First post")
    )
    status = await _generate(api, database, web, paper, plugins=plugins)
    assert status["status"] == "succeeded"

    summary, titles = await _latest(api, paper)
    assert summary["number"] == 2
    assert set(titles) == {"Third post"}
    assert summary["cut_seen_count"] == 2


async def test_a_failing_substack_still_yields_an_edition(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """Fail small: the fetch fails, the compose still runs and finishes."""
    paper = await _setup(api, users)
    web.bodies["demo.substack.com"] = None  # 500

    status = await _generate(api, database, web, paper, plugins=plugins)
    assert status == {"status": "succeeded", "error": None, "reason": None}

    summary, titles = await _latest(api, paper)
    assert summary["number"] == 1
    assert titles == []
    sources = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert (sources[0]["last_run_status"], sources[0]["last_run_error"]) == (
        "failed",
        "unreachable",
    )


async def test_without_plugins_the_worker_composes_from_the_pool(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    users: list[str],
) -> None:
    """`plugins=None` keeps the pre-refresh behaviour: compose only, no fetch.

    Also the regression test for the payload bug: the job must succeed, not
    fail `bad_payload`.
    """
    paper = await _setup(api, users)
    web.bodies["demo.substack.com"] = feed(("one", "First post"))

    status = await _generate(api, database, web, paper, plugins=None)
    assert status == {"status": "succeeded", "error": None, "reason": None}

    summary, _ = await _latest(api, paper)
    assert summary["item_count"] == 0  # nothing was fetched
    sources = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert sources[0]["last_run_status"] is None
