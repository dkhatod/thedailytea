"""`GET`/`PUT /v1/profiles/{id}/layout` are gone (ADR-0088 amendment 09; S2).

The per-source look editor was the only caller. The routes, their schemas and the
layout store/resolution services were deleted; the stored column stays inert until
migration 0043 drops it (S3). Authentication and ownership still cannot revive it.
"""

from __future__ import annotations

import httpx2 as httpx
import pytest

from tests.feeds import sign_up

pytestmark = pytest.mark.slow


async def _paper(api: httpx.AsyncClient, users: list[str]) -> str:
    await sign_up(api, users)
    return (await api.get("/v1/profiles/default")).json()["id"]


async def test_the_layout_route_is_gone(api: httpx.AsyncClient, users: list[str]) -> None:
    paper = await _paper(api, users)
    got = await api.get(f"/v1/profiles/{paper}/layout")
    put = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": {}})
    assert got.status_code == 404, got.text
    assert put.status_code == 404, put.text
