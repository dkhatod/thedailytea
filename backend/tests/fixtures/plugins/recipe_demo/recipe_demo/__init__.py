"""Recipe Demo: a source plugin scaffolded from scripts/ext_recipe/source."""

from __future__ import annotations

from thedailytea_sdk.feedparse import FEED_ACCEPT, http_failure, parse_feed
from thedailytea_sdk.sdk import FetchResult, TypedFailure


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    url = config.get("url")
    if not isinstance(url, str) or not url:
        return TypedFailure("schema_violation", "config.url is missing")
    response = await ctx.http.get(url, headers={"Accept": FEED_ACCEPT})
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    return parse_feed(response.content, include_images=bool(config.get("include_images", True)))
