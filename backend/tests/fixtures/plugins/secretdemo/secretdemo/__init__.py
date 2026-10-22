"""Test-only plugin: records the config it was handed, returns no items."""

from __future__ import annotations

seen: list[dict[str, object]] = []


async def fetch(ctx, config: dict[str, object]) -> list[object]:
    seen.append(dict(config))
    return []
