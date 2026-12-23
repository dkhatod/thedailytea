"""POST one source through the discriminated add route in DB tests."""

from __future__ import annotations

import httpx


async def add_source(
    api: httpx.AsyncClient, kind: str, body: dict[str, object] | None = None, **fields: object
) -> httpx.Response:
    payload: dict[str, object] = {"type": kind}
    payload.update(body or {})
    payload.update(fields)
    return await api.post("/v1/sources", json=payload)
