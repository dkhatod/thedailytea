"""The harness shared by the source-plugin add DB tests (fixtures and the worker tick).

Split from the two test modules so both keep one copy of the worker fixture and the add round
trip; the paper is composed by the one curated engine (ADR-0088 am.38).
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

import httpx
from sqlalchemy import text

from app.db import Database
from app.plugins.host import LoadedPlugin
from app.worker import work_tick
from tests.feeds import FakeWeb


async def _quarantine_other_users(api: httpx.AsyncClient, database: Database) -> None:
    me = await api.get("/v1/me")
    if me.status_code != 200:
        return
    uid = uuid.UUID(me.json()["id"])
    async with database.session_factory() as session:
        await session.execute(
            text(
                "UPDATE papers SET archived_at = now() WHERE user_id <> :u AND archived_at IS NULL"
            ),
            {"u": uid},
        )
        await session.execute(
            text(
                "UPDATE jobs SET state = 'cancelled', locked_by = NULL, locked_at = NULL"
                " WHERE user_id <> :u AND state IN ('pending', 'running')"
            ),
            {"u": uid},
        )
        await session.commit()


async def _post_with_worker(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    render: Any,
    body: dict | None = None,
    *,
    route: str = "/v1/sources/plugin",
    secrets_key: str | None = None,
    stealth: bool | None = None,
) -> httpx.Response:
    """Send a request and run the worker until it is answered."""
    if stealth is None:
        plugin_id = body.get("plugin_id") if isinstance(body, dict) else None
        plugin = plugins.get(plugin_id) if isinstance(plugin_id, str) else None
        stealth = bool(plugin is not None and plugin.manifest.capabilities.render)
    if stealth:
        policy = await api.put(
            "/v1/me/fetch-policy",
            json={
                "mode": "stealth",
                "acknowledge_warning": True,
                "warning_version": "stealth-fetch-v1",
            },
        )
        assert policy.status_code == 200, policy.text
    await _quarantine_other_users(api, database)
    request = asyncio.create_task(
        api.post(route, json=body) if body is not None else api.post(route)
    )
    async with web.client() as http:
        for _ in range(80):
            await work_tick(
                database.session_factory,
                "test-worker",
                plugins=plugins,
                http=http,
                render=render,
                secrets_key=secrets_key,
            )
            if request.done():
                break
            await asyncio.sleep(0.1)
    return await asyncio.wait_for(request, timeout=10)


async def _listed(api: httpx.AsyncClient) -> list[dict]:
    paper = (await api.get("/v1/papers/default")).json()["id"]
    return (await api.get(f"/v1/papers/{paper}/sources")).json()


def _cover_png() -> bytes:
    """A textured cover the curated picture facts accept: a flat fill refuses as void."""
    import io

    from PIL import Image, ImageDraw

    image = Image.new("RGB", (1200, 800), (245, 245, 245))
    draw = ImageDraw.Draw(image)
    for x in range(0, 1200, 80):
        draw.rectangle([x, 0, x + 39, 800], fill=(20, 30, 40))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
