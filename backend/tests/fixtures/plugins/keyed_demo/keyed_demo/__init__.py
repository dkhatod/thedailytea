"""Synthetic keyed plugin proving host-held consent and secret non-echo."""

from __future__ import annotations

import re

from thedailytea_sdk.feedparse import FEED_ACCEPT, http_failure, parse_feed
from thedailytea_sdk.sdk import (
    FetchResult,
    SearchCandidate,
    SearchQuery,
    TypedFailure,
    UrlMatch,
)

_SLUG = re.compile(r"^[a-z0-9-]{1,40}$")


def match_url(value: str) -> UrlMatch | None:
    raw = value.strip().lower()
    if not raw.startswith("keyed:"):
        return None
    slug = raw.split(":", 1)[1]
    if not _SLUG.match(slug):
        return None
    return UrlMatch(
        config={"slug": slug},
        source_name=f"Keyed {slug}",
        canonical_url=f"https://keyed.example/demo/{slug}",
    )


async def search(ctx, query: SearchQuery) -> list[SearchCandidate] | TypedFailure:
    key = query.credentials.get("api_key")
    if not key:
        return TypedFailure("auth_required", "keyed api key required")
    response = await ctx.http.get(
        "https://keyed.example/search?q=" + query.text.strip().lower().replace(" ", "-"),
        headers={"Accept": "application/json", "X-Demo-Key": key},
    )
    if response.status_code != 200:
        return TypedFailure("refused", f"http {response.status_code}")
    slug = query.text.strip().lower().replace(" ", "-")
    if not _SLUG.match(slug):
        return []
    return [
        {
            "id": slug,
            "display_name": f"Keyed {slug}",
            "source_name": f"Keyed {slug}",
            "config": {"slug": slug},
            "avatar_url": None,
            "url": f"https://keyed.example/demo/{slug}",
        }
    ]


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    slug = config.get("slug")
    if not isinstance(slug, str) or not _SLUG.match(slug):
        return TypedFailure("schema_violation", "config.slug is missing")
    response = await ctx.http.get(
        f"https://keyed.example/{slug}.xml", headers={"Accept": FEED_ACCEPT}
    )
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    return parse_feed(response.content, stories=True)
