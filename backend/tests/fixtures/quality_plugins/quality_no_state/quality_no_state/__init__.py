"""Test-only stateless plugin: ignores ctx.state."""

from __future__ import annotations

from thedailytea_sdk.feedparse import http_failure
from thedailytea_sdk.sdk import FetchResult, Item


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    url = str(config["url"])
    response = await ctx.http.get(url)
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    return [
        Item(
            type="article",
            schema_version=1,
            external_id="first",
            title="Item first",
            url=url,
            published_at=None,
            payload={"body": [{"kind": "paragraph", "text": "A fixture body."}]},
        )
    ]
