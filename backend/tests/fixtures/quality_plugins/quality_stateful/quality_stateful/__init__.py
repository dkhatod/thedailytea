"""Test-only stateful plugin: keeps a cursor in ctx.state between runs."""

from __future__ import annotations

from thedailytea_sdk.feedparse import http_failure
from thedailytea_sdk.sdk import FetchResult, Item


def _item(external_id: str, url: str) -> Item:
    return Item(
        type="article",
        schema_version=1,
        external_id=external_id,
        title=f"Item {external_id}",
        url=url,
        published_at=None,
        payload={"body": [{"kind": "paragraph", "text": "A fixture body."}]},
    )


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    base = str(config["url"])
    cursor = ctx.state.get("cursor")
    url = cursor if isinstance(cursor, str) and cursor else base
    response = await ctx.http.get(url)
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    if url == base:
        ctx.state["cursor"] = f"{base}?after=token-2"
        external_id = "first"
    else:
        ctx.state["cursor"] = ""
        external_id = "second"
    return [_item(external_id, url)]
