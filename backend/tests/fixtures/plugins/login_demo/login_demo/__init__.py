"""Synthetic plugin with only an account-login auth requirement."""

from __future__ import annotations

from thedailytea_sdk.sdk import FetchResult, SearchQuery, TypedFailure


async def search(ctx, query: SearchQuery) -> list[dict] | TypedFailure:
    token = query.credentials.get("access_token")
    if not isinstance(token, str) or not token:
        return TypedFailure("auth_required", "account token required")
    return [
        {
            "id": "account",
            "display_name": "Login Demo account",
            "source_name": "Login Demo",
            "config": {"connection_id": "00000000-0000-0000-0000-000000000001"},
            "avatar_url": None,
            "url": None,
        }
    ]


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    return []
