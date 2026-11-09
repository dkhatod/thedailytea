"""Host-owned selector scraping for declarative recipes (ADR-0069).

Only this module imports Scrapling's parser. Recipes and plugins pass selectors
through `ctx.scrape`; the host decides how the page is fetched and how the
selectors are resolved. Network access still goes through the guarded HTTP
client or the existing render capability, so SSRF, body-size and browser cost
rules stay in one place.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable

import httpx

from app.plugins.feedparse import http_failure
from app.plugins.sdk import FailureKind, RenderedPage, ScrapedItem, ScrapedPage, ScrapeRecipe

DEFAULT_LIMIT = 50
MAX_LIMIT = 200


class ScrapeError(Exception):
    """A recipe that could not be fetched or resolved.

    `kind` is the same closed failure vocabulary ingest records for a plugin.
    """

    def __init__(self, kind: FailureKind, detail: str) -> None:
        super().__init__(detail)
        self.kind = kind
        self.detail = detail


class ScrapeService:
    """Resolve one recipe against one page, through the host's fetch layer."""

    def __init__(
        self,
        *,
        http: httpx.AsyncClient,
        render: Callable[[str], Awaitable[RenderedPage]] | None = None,
    ) -> None:
        self._http = http
        self._render = render

    async def scrape(self, recipe: ScrapeRecipe) -> ScrapedPage:
        html, final_url, status = await self._page(recipe)
        from scrapling import Selector  # lazy: the API pays only on an explicit preview

        try:
            document = Selector(html, url=final_url)
            nodes = document.css(recipe.items)
        except Exception as exc:  # a malformed selector is a recipe error, not a crash
            raise ScrapeError("parse_error", f"invalid selector: {type(exc).__name__}") from exc
        limit = (
            recipe.limit
            if isinstance(recipe.limit, int) and not isinstance(recipe.limit, bool)
            else DEFAULT_LIMIT
        )
        limit = max(1, min(limit, MAX_LIMIT))
        items: list[ScrapedItem] = []
        for node in nodes[:limit]:
            fields: dict[str, str] = {}
            for name, field in recipe.fields.items():
                try:
                    value = node.css(field.css()).get()
                except Exception as exc:
                    raise ScrapeError(
                        "parse_error", f"invalid field selector {name!r}: {type(exc).__name__}"
                    ) from exc
                text = value.strip() if isinstance(value, str) else ""
                if not text and field.required:
                    fields = {}
                    break
                fields[name] = text
            if fields:
                items.append(ScrapedItem(fields=fields))
        return ScrapedPage(url=final_url, status=status, items=tuple(items))

    async def _page(self, recipe: ScrapeRecipe) -> tuple[str, str, int]:
        if recipe.mode == "render":
            if self._render is None:
                raise ScrapeError("unreachable", "render capability unavailable")
            page = await self._render(recipe.url)
            return page.html, page.final_url, page.status
        if recipe.mode != "http":
            raise ScrapeError("schema_violation", f"unknown fetch mode: {recipe.mode!r}")
        response = await self._http.get(recipe.url)
        failure = http_failure(response.status_code)
        if failure is not None:
            raise ScrapeError(failure.kind, failure.detail)
        return response.text, str(response.url), response.status_code
