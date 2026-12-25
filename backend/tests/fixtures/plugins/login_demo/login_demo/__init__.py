"""Synthetic plugin with only an account-login auth requirement."""

from __future__ import annotations

from app.plugins.sdk import FetchResult


async def search(ctx, query) -> list[dict]:
    return []


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    return []
