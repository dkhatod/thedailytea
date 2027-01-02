"""Synthetic plugin proving dynamic preview/search capability dispatch."""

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
    if not raw.startswith("demo:"):
        return None
    slug = raw.split(":", 1)[1]
    if not _SLUG.match(slug):
        return None
    return UrlMatch(
        config={"slug": slug},
        source_name=f"Demo {slug}",
        canonical_url=f"https://search.example/demo/{slug}",
    )


async def search(ctx, query: SearchQuery) -> list[SearchCandidate] | TypedFailure:
    slug = "-".join(query.text.lower().split())
    if not _SLUG.match(slug):
        return []
    found: list[SearchCandidate] = []
    for name in [slug, f"{slug}-alt"][: query.limit]:
        found.append(
            {
                "id": name,
                "display_name": name.title(),
                "source_name": f"Demo {name}",
                "config": {"slug": name},
                "avatar_url": None,
                "url": f"https://search.example/demo/{name}",
            }
        )
    return found


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    slug = config.get("slug")
    if not isinstance(slug, str) or not _SLUG.match(slug):
        return TypedFailure("schema_violation", "config.slug is missing")
    response = await ctx.http.get(
        f"https://search.example/{slug}.xml", headers={"Accept": FEED_ACCEPT}
    )
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    return parse_feed(response.content, stories=True)
