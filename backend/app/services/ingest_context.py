"""The host context a plugin sees (`FetchContext`) and its log adapter.

Split out of `ingest.py` to hold its size budget as the run gained completeness
accounting and the per-source next-attempt time.
"""

from __future__ import annotations

import datetime as dt
import logging
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

import httpx

from app.services.clock import utcnow
from thedailytea_sdk.sdk import FollowedArtist, RenderedPage, ScrapedPage, ScrapeRecipe

logger = logging.getLogger("app.ingest")

_LOG_LEVELS = {
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "warning": logging.WARNING,
    "error": logging.ERROR,
}


def _no_log(*_: object, **__: object) -> None:
    return None


def _plugin_log(source_id: uuid.UUID, plugin_id: str) -> Callable[..., None]:
    """`ctx.log`, bound to one source, so a plugin's own note reaches the log.

    The plugin chooses the words, so §13 (no item content, no secrets) is the
    plugin's rule; the host adds which source and plugin said it, and refuses a
    level it does not know rather than failing the fetch.
    """

    def log(level: str, message: str, *args: object) -> None:
        logger.log(
            _LOG_LEVELS.get(str(level).lower(), logging.INFO),
            "plugin=%s source=%s " + message,
            plugin_id,
            source_id,
            *args,
        )

    return log


@dataclass
class HostContext:
    """The `FetchContext` the host hands a plugin (thedailytea_sdk.sdk)."""

    http: httpx.AsyncClient
    render: Callable[[str], Awaitable[RenderedPage]] | None = None
    scrape: Callable[[ScrapeRecipe], Awaitable[ScrapedPage]] | None = None
    state: dict[str, object] = field(default_factory=dict)
    log: Callable[..., None] = _no_log
    now: Callable[[], dt.datetime] = utcnow
    follows: tuple[FollowedArtist, ...] = ()
