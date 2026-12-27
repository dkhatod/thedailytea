"""Malformed discovery URLs are typed 422 errors, never unhandled parse failures."""

from __future__ import annotations

import httpx
import pytest

from app.services.feed_discovery import InvalidDiscoveryUrlError, discover_feeds


@pytest.mark.parametrize("url", ["https://[::1", "https://site.test:bad/"])
async def test_discovery_rejects_malformed_urls(url: str) -> None:
    async with httpx.AsyncClient() as http:
        with pytest.raises(InvalidDiscoveryUrlError):
            await discover_feeds(http, url=url, mode="safe")
