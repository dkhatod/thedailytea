"""The live recipe desk: read a page once, then answer it many times (ADR-0069).

A reader edits a selector far more often than a page changes, so fetching and
querying are separated here. `inspect_page` reads the page, keeps the fetched
document in a page tab, and answers with the blocks that repeat on it.
`probe_page` redeems that tab and resolves the recipe against the document the
worker already holds: no network, no browser, so the editor can answer while the
reader types.

Nothing here stores a recipe or a story. The tab is a bounded cache that belongs
to one reader, and losing it is normal: the caller re-reads.

The page address always comes from the tab, never from the probe request, so a
token can only ever be used to look at the page its reader asked for.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import time
import uuid
from typing import Any

from app.core.errors import AppError
from app.fetch.scrape import FetchedPage, ScrapeError, read_document, resolve_document
from app.services.recipe_outline import field_picks, item_candidates
from app.services.recipe_preview import (
    RecipePreviewError,
    checked_recipe,
    fetch_page,
    preview_items,
)
from app.services.recipe_tabs import TABS
from app.services.text import squeeze
from thedailytea_sdk.recipe import page_mode, page_url
from thedailytea_sdk.sdk import TypedFailure

# A probe resolves more than it shows: the per-field counts have to be true for
# the first page of stories, not only for the ones in the clipping strip.
PROBE_LIMIT = 24
CLIPPING_LIMIT = 6

# Reading needs a recipe; a read does not need fields. `ScrapeService.read` never
# looks at these, and no probe can reach them: the desk replaces them.
_READ_ONLY_FIELDS: dict[str, Any] = {
    "title": {"selector": "body"},
    "url": {"selector": "a", "attr": "href"},
}


class RecipePageGone(AppError):
    """The open page expired, belongs to someone else, or was swept."""

    code = "page_expired"
    http_status = 410

    def __init__(self) -> None:
        super().__init__("the open page is no longer held")


async def inspect_page(
    *, url: object, mode: object, user_id: uuid.UUID, allow_stealth_render: bool = False
) -> dict[str, Any]:
    """Read a page once, keep it open, and say what it offers."""
    target = page_url(url)
    if isinstance(target, TypedFailure):
        raise RecipePreviewError(target.detail)
    fetch_mode = page_mode(mode)
    if isinstance(fetch_mode, TypedFailure):
        raise RecipePreviewError(fetch_mode.detail)
    reader = checked_recipe(
        {"url": target, "mode": fetch_mode, "items": "body", "fields": _READ_ONLY_FIELDS}
    )
    started = time.monotonic()
    page = await fetch_page(reader, allow_stealth_render=allow_stealth_render)
    document = read_document(page.html, url=page.url)
    candidates = item_candidates(document)
    token = TABS.open(user_id=user_id, url=page.url, status=page.status, html=page.html)
    return {
        "token": token,
        "live": token is not None,
        "page_url": page.url,
        "status": page.status,
        "mode": reader.mode,
        "fetched_at": dt.datetime.now(dt.UTC).isoformat(),
        "elapsed_ms": int((time.monotonic() - started) * 1000),
        "bytes": len(page.html),
        "items": [dataclasses.asdict(candidate) for candidate in candidates],
    }


def probe_page(
    *,
    token: str,
    recipe: dict[str, Any],
    user_id: uuid.UUID,
    outline: bool = False,
) -> dict[str, Any]:
    """Answer a recipe against the page the reader already has open.

    Pure CPU: parsing the held document and resolving the selectors. The caller
    runs it off the event loop so a keystroke never waits behind it.
    """
    tab = TABS.read(user_id=user_id, token=token)
    if tab is None:
        raise RecipePageGone()
    checked = checked_recipe(recipe)
    if checked.url != tab.url:
        # The reader edited the address. The warm page is a different page now,
        # so saying what this recipe reads on it would describe something else.
        raise RecipePageGone()
    probe = dataclasses.replace(checked, url=tab.url, limit=min(checked.limit, PROBE_LIMIT))
    page = FetchedPage(html=tab.html, url=tab.url, status=tab.status)
    started = time.monotonic()
    document = read_document(page.html, url=page.url)
    try:
        resolved = resolve_document(document, url=page.url, status=page.status, recipe=probe)
    except ScrapeError as exc:
        raise RecipePreviewError(f"{exc.kind}: {exc.detail}") from exc
    found = [dict(item.fields) for item in resolved.items]
    suggestions = (
        {
            "items": [dataclasses.asdict(candidate) for candidate in item_candidates(document)],
            "fields": {
                key: [dataclasses.asdict(pick) for pick in picks]
                for key, picks in field_picks(document, probe.items).items()
            },
        }
        if outline
        else None
    )
    return {
        "token": token,
        "page_url": page.url,
        "status": page.status,
        "mode": probe.mode,
        "fetched_at": dt.datetime.now(dt.UTC).isoformat(),
        "elapsed_ms": int((time.monotonic() - started) * 1000),
        "item_count": min(len(found), CLIPPING_LIMIT),
        "page_item_count": len(found),
        "items": preview_items(resolved, page.url, limit=CLIPPING_LIMIT),
        "fields": list(found[0]) if found else [],
        "field_status": {
            name: {
                "matched": sum(1 for fields in found if squeeze(fields.get(name))),
                "total": len(found),
            }
            for name in probe.fields
        },
        "outline": suggestions,
    }
