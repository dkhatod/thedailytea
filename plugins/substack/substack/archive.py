"""The publication's profile and archive: which feed a handle writes, what a post costs.

Split out of the `substack` plugin module when its feed parse moved off the event loop (a busy
publication's feed is 0.3-1.3 MB and cost 50-290 ms of the worker's one loop): the profile and
archive endpoints and their parsers are a whole responsibility of their own, and the plugin
module imports them. Nothing here needs the feed parser or the paywall rules.
"""

from __future__ import annotations

import json
import re
from urllib.parse import quote, urlsplit

from thedailytea_sdk.feedparse import http_failure
from thedailytea_sdk.sdk import Item, TypedFailure

# A feed lists about 20 posts; the archive's newest 50 always covers them.
# The host accepts at most 25 and refuses an `offset` at all (checked
# 2026-11-07); a cursor the response itself offers is the only way past the
# newest page, so the plugin follows one when it is stated.
ARCHIVE_LIMIT = 25

#: Most archive pages one fetch reads while the feed lists a post the archive has not named.
ARCHIVE_MAX_PAGES = 4

_GENERATOR = re.compile(rb"<generator>\s*Substack\s*</generator>")

PROFILE_PREFIX = "https://substack.com/@"
_PROFILE_HANDLE = re.compile(r"^[a-z0-9_][a-z0-9_-]{0,62}$")
_PUBLICATION_HOST = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
_SUBDOMAIN = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")


async def profile_feed(ctx, handle: str) -> str | TypedFailure:
    """The feed of the publication a `substack.com/@<handle>` profile writes.

    `primaryPublication` is the profile's own answer to "which newsletter is
    yours": its custom domain when it has one, else `<subdomain>.substack.com`.
    """
    if not _PROFILE_HANDLE.match(handle):
        return TypedFailure("schema_violation", "config.url is not a Substack profile")
    response = await ctx.http.get(
        f"https://substack.com/api/v1/user/{quote(handle, safe='')}/public_profile",
        headers={"Accept": "application/json"},
    )
    if response.status_code == 404:
        return TypedFailure("not_found", "substack profile not found")
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    try:
        profile = json.loads(response.content)
    except ValueError:
        return TypedFailure("parse_error", "substack profile is not JSON")
    publication = profile.get("primaryPublication") if isinstance(profile, dict) else None
    if not isinstance(publication, dict):
        return TypedFailure("not_found", "substack profile has no publication")
    domain = publication.get("custom_domain")
    if isinstance(domain, str) and _PUBLICATION_HOST.match(domain.lower()):
        return f"https://{domain.lower()}/feed"
    subdomain = publication.get("subdomain")
    if isinstance(subdomain, str) and _SUBDOMAIN.match(subdomain.lower()):
        return f"https://{subdomain.lower()}.substack.com/feed"
    return TypedFailure("not_found", "substack profile has no publication")


def is_substack_feed(document: bytes) -> bool:
    """Whether Substack generated this feed (its channel says `<generator>Substack`)."""
    return _GENERATOR.search(document) is not None


def parse_archive(document: bytes) -> dict[str, str] | TypedFailure:
    """`slug -> audience` from an archive response, or a `parse_error`."""
    page = parse_archive_page(document)
    if isinstance(page, TypedFailure):
        return page
    return page[0]


def parse_archive_page(document: bytes) -> tuple[dict[str, str], str | None] | TypedFailure:
    """`(slug -> audience, next query suffix)` from one archive page.

    The endpoint answered a bare list until 2026-11-07 and answers `{"posts": [...]}` now;
    a paged envelope may also state a cursor (`next_cursor`, `cursor`, `next`) or an integer
    `next_offset`, which becomes the next page's query suffix. Without one, the caller stops
    and the posts it could not name stay `unverified` (stated, never dropped).
    """
    try:
        payload = json.loads(document)
    except ValueError:
        return TypedFailure("parse_error", "archive is not JSON")
    posts = payload.get("posts") if isinstance(payload, dict) else payload
    if not isinstance(posts, list):
        return TypedFailure("parse_error", "archive is not a list")
    audiences = {
        post["slug"]: post["audience"]
        for post in posts
        if isinstance(post, dict)
        and isinstance(post.get("slug"), str)
        and isinstance(post.get("audience"), str)
    }
    return audiences, _next_suffix(payload)


def _next_suffix(payload: object) -> str | None:
    """The next-page query suffix the archive envelope itself states, or `None`."""
    if not isinstance(payload, dict):
        return None
    for key in ("next_cursor", "cursor"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return f"&cursor={quote(value.strip(), safe='')}"
    next_value = payload.get("next")
    if isinstance(next_value, str) and next_value.strip():
        return f"&cursor={quote(next_value.strip(), safe='')}"
    offset = payload.get("next_offset")
    if isinstance(offset, int) and not isinstance(offset, bool) and offset >= 0:
        return f"&offset={offset}"
    return None


def post_slug(item: Item) -> str | None:
    """The `<slug>` of a `https://<host>/p/<slug>` post link, else `None`."""
    parts = urlsplit(item.get("url", "")).path.strip("/").split("/")
    if len(parts) == 2 and parts[0] == "p" and parts[1]:
        return parts[1]
    return None
