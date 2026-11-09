"""One dry run of a recipe, for the recipe editor (ADR-0069).
The preview uses the same host-owned fetch and scrape path as a real source.
It stores nothing and returns a small first page of items: what the selectors
found, not what the paper would print.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import html
import re
import time
from typing import Any
from urllib.parse import urljoin

import httpx

from app.core.errors import AppError
from app.fetch import build_client
from app.fetch.scrape import ScrapeError, ScrapeService
from app.plugins.recipe import recipe_from_config
from app.plugins.sdk import TypedFailure

PREVIEW_LIMIT = 3
PREVIEW_TIMEOUT_S = 20.0
RENDER_TIMEOUT_MS = 30_000
BODY_PREVIEW_CHARS = 900
SUMMARY_PREVIEW_CHARS = 320


class RecipePreviewError(AppError):
    code = "preview_failed"
    http_status = 422

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


def _text(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def _body_text(value: str | None) -> str:
    """The body is HTML; a preview shows readable text, never markup."""
    if not value:
        return ""
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", value)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = re.sub(r"\s+([.,;:!?])", r"\1", text)
    return _text(html.unescape(text))[:BODY_PREVIEW_CHARS]


def _preview_item(fields: dict[str, str], page_url: str) -> dict[str, Any]:
    def absolute(name: str) -> str:
        value = _text(fields.get(name))
        return urljoin(page_url, value) if value else ""

    found = {name: bool(_text(value)) for name, value in fields.items()}
    return {
        "title": _text(fields.get("title")),
        "url": absolute("url"),
        "body_text": _body_text(fields.get("body")),
        "summary": _text(fields.get("summary"))[:SUMMARY_PREVIEW_CHARS],
        "author": _text(fields.get("author")),
        "published_at": _text(fields.get("published_at")),
        "image": absolute("image"),
        "found": found,
    }


async def preview_recipe(recipe: dict[str, Any]) -> dict[str, Any]:
    """Fetch a recipe once and return its first items, or raise PreviewError."""
    checked = recipe_from_config(recipe)
    if isinstance(checked, TypedFailure):
        raise RecipePreviewError(checked.detail)
    # A preview is an inspection, not a full ingest. Three items are enough to
    # show whether the item selector and the title/link fields work.
    preview = dataclasses.replace(checked, limit=min(checked.limit, PREVIEW_LIMIT))
    render = None
    if preview.mode == "render":
        # A render is a browser launch, so this import stays lazy. The normal
        # API boot never pays for Scrapling; only an explicit render preview does.
        from app.fetch.render import RenderService

        render = RenderService(timeout_ms=RENDER_TIMEOUT_MS)
    started = time.monotonic()
    try:
        async with build_client(timeout_s=PREVIEW_TIMEOUT_S) as http:
            page = await ScrapeService(
                http=http,
                render=render.render if render is not None else None,
            ).scrape(preview)
    except ScrapeError as exc:
        raise RecipePreviewError(f"{exc.kind}: {exc.detail}") from exc
    except httpx.HTTPError as exc:
        raise RecipePreviewError(f"fetch failed: {type(exc).__name__}") from exc
    except TimeoutError as exc:
        raise RecipePreviewError("the page took too long to answer") from exc
    except Exception as exc:
        # A render can fail below RenderError (a missing browser, an import
        # problem). The reader still needs a recipe-shaped answer, not a 500.
        if preview.mode == "render":
            raise RecipePreviewError(f"render failed: {type(exc).__name__}: {exc}") from exc
        raise
    elapsed_ms = int((time.monotonic() - started) * 1000)
    items = [_preview_item(dict(item.fields), page.url) for item in page.items]
    return {
        "page_url": page.url,
        "status": page.status,
        "mode": preview.mode,
        "fetched_at": dt.datetime.now(dt.UTC).isoformat(),
        "elapsed_ms": elapsed_ms,
        "item_count": len(items),
        "items": items,
        "fields": list(items[0]["found"]) if items else [],
    }
