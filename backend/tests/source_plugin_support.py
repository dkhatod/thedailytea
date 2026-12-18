"""The harness shared by the source-plugin add DB tests (fixtures, worker tick, composer pin).

Split from the two test modules so both keep one copy of the worker fixture and the add round
trip, and so the legacy-composer pin (migration 0042 made curated the default; its edition detail
deliberately carries no item text, ADR-0090/0089 §7) has one home.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from sqlalchemy import text

from app.db import Database
from app.plugins.host import LoadedPlugin
from app.worker import work_tick
from tests.feeds import FakeWeb


async def _post_with_worker(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    render: Any,
    body: dict,
) -> httpx.Response:
    """Send the add request and run the worker until it is answered."""
    request = asyncio.create_task(api.post("/v1/sources/plugin", json=body))
    async with web.client() as http:
        for _ in range(80):
            await work_tick(
                database.session_factory, "test-worker", plugins=plugins, http=http, render=render
            )
            if request.done():
                break
            await asyncio.sleep(0.1)
    return await asyncio.wait_for(request, timeout=10)


async def _listed(api: httpx.AsyncClient) -> list[dict]:
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    return (await api.get(f"/v1/profiles/{paper}/sources")).json()


async def pin_legacy_composer(database: Database, profile_id: str) -> None:
    """Pin one paper to the legacy composer for the cases that assert its printed output."""
    async with database.session_factory() as session:
        await session.execute(
            text("UPDATE profiles SET composer = 'legacy' WHERE id = :p"), {"p": profile_id}
        )
        await session.commit()
