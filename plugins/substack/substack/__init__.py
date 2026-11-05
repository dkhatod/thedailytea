"""Substack plugin — first-party, operator-trusted (docs/plugins.md, docs/adr/0043).

Reads one publication's RSS feed (`config["url"]`, `https://<host>/feed`)
through `ctx.http` and returns one `article@1` item per post, parsed by the
SDK's shared feed parser (`app.plugins.feedparse`).

**Paid posts.** A Substack feed lists paid-only posts as truncated previews,
with nothing in the feed that tells them apart. Substack's own archive
endpoint does: `GET https://<host>/api/v1/archive` returns each recent post's
`slug` and `audience`. Unless the source sets `include_paid`, a post is kept
only when the archive says it is free. A post the archive does not list is
dropped too (fail closed: the user asked for no premium posts), and an
archive that cannot be read fails the run instead of guessing. A feed that
Substack did not generate (no `<generator>Substack`) has no Substack paywall,
so it passes through unfiltered.

Settings: `include_paid` (default `false`), and `full_text` /
`include_images` as for RSS (docs/adr/0013).

This module may import `app.plugins.sdk*` and the standard library, nothing
else (AGENTS.md hard invariant: plugin boundary).
"""

from __future__ import annotations

import json
import re
from urllib.parse import urlsplit

from app.plugins.feedparse import FEED_ACCEPT, http_failure, parse_feed
from app.plugins.sdk import FetchResult, Item, TypedFailure

# Audiences whose posts are free to read in full. Anything else — `only_paid`,
# `founding`, or a value Substack adds later — is treated as paid.
FREE_AUDIENCES = frozenset({"everyone", "only_free"})

# A feed lists about 20 posts; the archive's newest 50 always covers them.
ARCHIVE_LIMIT = 50

_GENERATOR = re.compile(rb"<generator>\s*Substack\s*</generator>")


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    url = config.get("url")
    if not isinstance(url, str) or not url:
        return TypedFailure("schema_violation", "config.url is missing")

    response = await ctx.http.get(url, headers={"Accept": FEED_ACCEPT})
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    items = parse_feed(
        response.content,
        full_text=bool(config.get("full_text", True)),
        include_images=bool(config.get("include_images", True)),
    )
    if isinstance(items, TypedFailure) or config.get("include_paid", False):
        return items
    if not is_substack_feed(response.content):
        # Not served by Substack (e.g. a publication that moved to Ghost but
        # was followed as a Substack): there is no Substack paywall to read.
        return items

    # Ask the host the feed was finally served from: `*.substack.com` often
    # redirects to the publication's own domain.
    final = urlsplit(str(response.url))
    archive = await ctx.http.get(
        f"{final.scheme}://{final.netloc}/api/v1/archive?sort=new&offset=0&limit={ARCHIVE_LIMIT}",
        headers={"Accept": "application/json"},
    )
    failure = http_failure(archive.status_code)
    if failure is not None:
        return failure
    audiences = parse_archive(archive.content)
    if isinstance(audiences, TypedFailure):
        return audiences
    return [item for item in items if _is_free(item, audiences)]


def _is_free(item: Item, audiences: dict[str, str]) -> bool:
    slug = post_slug(item)
    return slug is not None and audiences.get(slug) in FREE_AUDIENCES


def is_substack_feed(document: bytes) -> bool:
    """Whether Substack generated this feed (its channel says `<generator>Substack`)."""
    return _GENERATOR.search(document) is not None


def parse_archive(document: bytes) -> dict[str, str] | TypedFailure:
    """`slug -> audience` from an archive response, or a `parse_error`."""
    try:
        posts = json.loads(document)
    except ValueError:
        return TypedFailure("parse_error", "archive is not JSON")
    if not isinstance(posts, list):
        return TypedFailure("parse_error", "archive is not a list")
    return {
        post["slug"]: post["audience"]
        for post in posts
        if isinstance(post, dict)
        and isinstance(post.get("slug"), str)
        and isinstance(post.get("audience"), str)
    }


def post_slug(item: Item) -> str | None:
    """The `<slug>` of a `https://<host>/p/<slug>` post link, else `None`."""
    parts = urlsplit(item.get("url", "")).path.strip("/").split("/")
    if len(parts) == 2 and parts[0] == "p" and parts[1]:
        return parts[1]
    return None
