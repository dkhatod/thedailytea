"""One dry run of a recipe, for the recipe editor (ADR-0069).

The preview uses the same host-owned fetch and scrape path as a real source. It
stores nothing and returns a small first page of items: what the selectors found,
not what the paper would print.

This module owns the *one-off* read, and the pieces every other recipe surface
shares: checking a config into a typed recipe, reading the page, resolving it, and
shaping one item for display. The live desk in `recipe_desk.py` reuses them.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import html
import re
import time
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import urljoin

import httpx

from app.core.errors import AppError
from app.fetch import build_client
from app.fetch.policy import SAFE, STEALTH
from app.fetch.scrape import (
    FetchedPage,
    ScrapeError,
    ScrapeService,
    read_document,
    resolve_document,
)
from app.services.text import squeeze
from thedailytea_sdk.recipe import recipe_from_config
from thedailytea_sdk.sdk import RenderedPage, ScrapedPage, ScrapeRecipe, TypedFailure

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


def checked_recipe(config: dict[str, Any]) -> ScrapeRecipe:
    """The typed recipe in `config`, or the reader-facing reason it is not one."""
    checked = recipe_from_config(config)
    if isinstance(checked, TypedFailure):
        raise RecipePreviewError(checked.detail)
    return checked


def _markup_text(value: str) -> str:
    """Readable text from an HTML fragment: no tags, no script, no style."""
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", value)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return re.sub(r"\s+([.,;:!?])", r"\1", text)


def _body_text(value: str | None) -> str:
    """The body is HTML; a preview shows readable text, never markup."""
    if not value:
        return ""
    return squeeze(html.unescape(_markup_text(value)))[:BODY_PREVIEW_CHARS]


def preview_item(fields: dict[str, str], page_url: str) -> dict[str, Any]:
    """One resolved item, in the shape a surface can draw."""

    def absolute(name: str) -> str:
        value = squeeze(fields.get(name))
        return urljoin(page_url, value) if value else ""

    return {
        "title": squeeze(fields.get("title")),
        "url": absolute("url"),
        "body_text": _body_text(fields.get("body")),
        "summary": squeeze(fields.get("summary"))[:SUMMARY_PREVIEW_CHARS],
        "author": squeeze(fields.get("author")),
        "published_at": squeeze(fields.get("published_at")),
        "image": absolute("image"),
        "found": {name: bool(squeeze(value)) for name, value in fields.items()},
    }


def preview_items(resolved: ScrapedPage, page_url: str, *, limit: int) -> list[dict[str, Any]]:
    return [preview_item(dict(item.fields), page_url) for item in resolved.items[:limit]]


def _renderer(
    recipe: ScrapeRecipe, *, allow_stealth_render: bool
) -> Callable[[str], Awaitable[RenderedPage]] | None:
    if recipe.mode != "render" or not allow_stealth_render:
        return None
    # A render is a browser launch, so this import stays lazy. The normal API
    # boot never pays for Scrapling; only an explicit render does.
    from app.fetch.render import RenderService

    service = RenderService(timeout_ms=RENDER_TIMEOUT_MS)

    async def render(url: str) -> RenderedPage:
        return await service.render(url, solve_cloudflare=True)

    return render


async def fetch_page(recipe: ScrapeRecipe, *, allow_stealth_render: bool = False) -> FetchedPage:
    """Read the page once, through the host's guarded client. No selectors yet."""
    try:
        mode = STEALTH if allow_stealth_render else SAFE
        async with build_client(timeout_s=PREVIEW_TIMEOUT_S, mode=mode) as http:
            renderer = _renderer(recipe, allow_stealth_render=allow_stealth_render)
            return await ScrapeService(http=http, render=renderer).read(recipe)
    except ScrapeError as exc:
        raise RecipePreviewError(f"{exc.kind}: {exc.detail}") from exc
    except httpx.HTTPError as exc:
        raise RecipePreviewError(f"fetch failed: {type(exc).__name__}") from exc
    except TimeoutError as exc:
        raise RecipePreviewError("the page took too long to answer") from exc
    except Exception as exc:
        # A render can fail below RenderError (a missing browser, an import
        # problem). The reader still needs a recipe-shaped answer, not a 500.
        if recipe.mode == "render":
            raise RecipePreviewError(f"render failed: {type(exc).__name__}: {exc}") from exc
        raise


def resolve_page(page: FetchedPage, recipe: ScrapeRecipe) -> ScrapedPage:
    """Resolve the recipe against a page the host already read."""
    document = read_document(page.html, url=page.url)
    try:
        return resolve_document(document, url=page.url, status=page.status, recipe=recipe)
    except ScrapeError as exc:
        raise RecipePreviewError(f"{exc.kind}: {exc.detail}") from exc


async def preview_recipe(
    recipe: dict[str, Any], *, allow_stealth_render: bool = False
) -> dict[str, Any]:
    """Fetch a recipe once and return its first items, or raise PreviewError."""
    checked = checked_recipe(recipe)
    # A preview is an inspection, not a full ingest. Three items are enough to
    # show whether the item selector and the title/link fields work.
    preview = dataclasses.replace(checked, limit=min(checked.limit, PREVIEW_LIMIT))
    started = time.monotonic()
    page = await fetch_page(preview, allow_stealth_render=allow_stealth_render)
    items = preview_items(resolve_page(page, preview), page.url, limit=PREVIEW_LIMIT)
    return {
        "page_url": page.url,
        "status": page.status,
        "mode": preview.mode,
        "fetched_at": dt.datetime.now(dt.UTC).isoformat(),
        "elapsed_ms": int((time.monotonic() - started) * 1000),
        "item_count": len(items),
        "items": items,
        "fields": list(items[0]["found"]) if items else [],
    }
