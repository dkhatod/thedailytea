"""Host-owned selector scraping for declarative recipes (ADR-0069).

Only this module imports Scrapling's parser. Recipes and plugins pass selectors
through `ctx.scrape`; the host decides how the page is fetched and how the
selectors are resolved. Network access still goes through the guarded HTTP
client or the existing render capability, so SSRF, body-size and browser cost
rules stay in one place.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

import httpx2 as httpx

from app.plugins.feedparse import http_failure
from app.plugins.sdk import FailureKind, RenderedPage, ScrapedItem, ScrapedPage, ScrapeRecipe

if TYPE_CHECKING:  # the parser stays a lazy import; only a real read pays for it
    from scrapling import Selector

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


@dataclass(frozen=True, slots=True)
class FetchedPage:
    """One page as the host read it: the raw document and where it came from.

    The live recipe desk keeps this warm so a selector edit is resolved without
    a second outbound read (ADR-0069).
    """

    html: str
    url: str
    status: int


def read_document(html: str, *, url: str) -> Selector:
    """Parse a page once. Callers that resolve many recipes share the result."""
    from scrapling import Selector  # lazy: the API pays only on an explicit read

    try:
        return Selector(html, url=url)
    except Exception as exc:  # malformed markup is a recipe error, not a crash
        raise ScrapeError("parse_error", f"unreadable document: {type(exc).__name__}") from exc


def resolve_document(
    document: Selector,
    *,
    url: str,
    status: int,
    recipe: ScrapeRecipe,
) -> ScrapedPage:
    """Resolve one recipe against a document the host already holds.

    This is the only place a selector meets a page, so a preview, an ingest run
    and the live desk cannot disagree about what a recipe reads.
    """
    try:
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
    return ScrapedPage(url=url, status=status, items=tuple(items))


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
        page = await self.read(recipe)
        return resolve_document(
            read_document(page.html, url=page.url),
            url=page.url,
            status=page.status,
            recipe=recipe,
        )

    async def read(self, recipe: ScrapeRecipe) -> FetchedPage:
        """Fetch the page and stop. Resolving selectors is a separate cost."""
        if recipe.mode == "render":
            if self._render is None:
                raise ScrapeError("unreachable", "render capability unavailable")
            page = await self._render(recipe.url)
            return FetchedPage(html=page.html, url=page.final_url, status=page.status)
        if recipe.mode != "http":
            raise ScrapeError("schema_violation", f"unknown fetch mode: {recipe.mode!r}")
        response = await self._http.get(recipe.url)
        failure = http_failure(response.status_code)
        if failure is not None:
            raise ScrapeError(failure.kind, failure.detail)
        return FetchedPage(html=response.text, url=str(response.url), status=response.status_code)
