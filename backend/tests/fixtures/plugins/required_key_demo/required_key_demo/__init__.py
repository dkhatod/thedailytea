"""Synthetic plugin whose schema requires a write-only key."""

from __future__ import annotations

from thedailytea_sdk.sdk import FetchResult, SearchQuery, TypedFailure


async def search(ctx, query: SearchQuery) -> list[dict]:
    return []


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    return TypedFailure("schema_violation", "not fetchable")
