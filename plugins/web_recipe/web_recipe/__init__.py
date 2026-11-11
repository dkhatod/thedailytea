"""Declarative web adapter — first-party, operator-trusted (ADR-0069).

The source config is a recipe: a page URL, an item selector and selectors for
the fields. The host resolves them through `ctx.scrape`; this module maps the
resulting fields to `article@1` items and converts a body with the SDK's plain
block converter. It has no network policy of its own and imports only the SDK.
"""
from __future__ import annotations

from datetime import datetime
from urllib.parse import urljoin

from app.plugins.feedparse import html_to_blocks
from app.plugins.recipe import field_value, recipe_from_config
from app.plugins.sdk import FetchResult, Item, TypedFailure


def _published(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def _summary(body: list[dict[str, object]]) -> str | None:
    for block in body:
        text = block.get("text")
        if block.get("kind") in ("heading", "paragraph", "quote") and isinstance(text, str):
            stripped = " ".join(text.split())
            if stripped:
                return stripped[:500]
    return None


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    recipe = recipe_from_config(config)
    if isinstance(recipe, TypedFailure):
        return recipe
    page = await ctx.scrape(recipe)
    items: list[Item] = []
    for entry in page.items:
        fields = dict(entry.fields)
        title = field_value(fields, "title")
        url = field_value(fields, "url")
        if title is None or url is None:
            continue
        body_html = fields.get("body") or ""
        body = html_to_blocks(body_html) if body_html else []
        summary = field_value(fields, "summary") or _summary(body)
        resolved_url = urljoin(page.url, url)
        payload: dict[str, object] = {"body": body}
        if summary:
            payload["summary"] = summary
        author = field_value(fields, "author")
        if author:
            payload["author"] = author
        image = field_value(fields, "image")
        if image:
            payload["image"] = {"url": urljoin(page.url, image)}
        items.append(
            Item(
                type="article",
                schema_version=1,
                external_id=field_value(fields, "external_id") or resolved_url,
                title=title,
                url=resolved_url,
                published_at=_published(field_value(fields, "published_at")),
                payload=payload,
            )
        )
    return items
