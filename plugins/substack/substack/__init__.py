"""Substack plugin — first-party, operator-trusted (docs/plugins.md, docs/adr/0043).

Reads one publication's RSS feed (`config["url"]`, `https://<host>/feed`)
through `ctx.http` and returns one `article@1` item per post, parsed by the
SDK's shared feed parser (`app.plugins.feedparse`).

**Paid posts.** A Substack feed lists paid-only posts as truncated previews,
with nothing in the feed that tells them apart (a paid preview runs to several
thousand characters, so length does not say either, checked 2026-11-07).
Substack's own archive endpoint does: `GET https://<host>/api/v1/archive`
returns each recent post's `slug` and `audience`. The filter may remove a post
only when the archive proves it is paid: an audience the archive lists and we
do not know to be free. Silence proves nothing, so a post the archive does not
list is kept, and so is every post in a run whose archive could not be read —
the run prints what the publication published and says so in the log. A lookup
that fails is never a failed source (docs/adr/0061); an archive that answers a
status or a body we cannot read is a filter lost for one run. A feed that
Substack did not generate (no `<generator>Substack`) has no Substack paywall,
so it passes through unfiltered.

**Signed in (docs/adr/0044).** With `include_paid` on and the reader's own
`session_cookie` (their `substack.sid`, a write-only secret, ADR-0014), each
paid post is read again from `GET https://<host>/api/v1/posts/<slug>`, which
serves a subscriber the whole post, and the preview is replaced. The cookie
goes only to the host the feed was served from, in a header, never in a URL,
an item or a failure; `ctx.http` drops it on any redirect. The login is
checked first (`/api/v1/user/profile/self`), because a post read with a bad
login quietly answers with the preview: a login Substack refuses (401/403)
fails the run as `auth_required`, so the source shows it needs a new one.
Any other problem with one post keeps that post's preview.

Settings: `include_paid` (default `false`), `session_cookie` (optional,
secret), and `full_text` / `include_images` as for RSS (docs/adr/0013).

This module may import `app.plugins.sdk*` and the standard library, nothing
else (AGENTS.md hard invariant: plugin boundary).
"""

from __future__ import annotations

import asyncio
import json
import re
from urllib.parse import quote, urlsplit

from app.plugins.feedparse import FEED_ACCEPT, http_failure, parse_feed, with_body_html
from app.plugins.sdk import FetchResult, Item, TypedFailure

# Audiences whose posts are free to read in full. Anything else — `only_paid`,
# `founding`, or a value Substack adds later — is treated as paid.
FREE_AUDIENCES = frozenset({"everyone", "only_free"})

# A feed lists about 20 posts; the archive's newest 50 always covers them.
# The host accepts at most 25 and refuses any `offset` at all (checked
# 2026-11-07): the archive is one page now, so this is also the number of posts
# whose audience the plugin can learn.
ARCHIVE_LIMIT = 25

# Paid posts read at once when signed in: polite to one publication's host.
POST_CONCURRENCY = 4

SESSION_COOKIE = "substack.sid"

_GENERATOR = re.compile(rb"<generator>\s*Substack\s*</generator>")


class _LoginRefused(Exception):
    """Substack answered a signed-in request with 401/403."""


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    url = config.get("url")
    if not isinstance(url, str) or not url:
        return TypedFailure("schema_violation", "config.url is missing")
    full_text = bool(config.get("full_text", True))
    include_images = bool(config.get("include_images", True))
    include_paid = bool(config.get("include_paid", False))
    login = session_cookie(config.get("session_cookie"))

    response = await ctx.http.get(url, headers={"Accept": FEED_ACCEPT})
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    items = parse_feed(response.content, full_text=full_text, include_images=include_images)
    if isinstance(items, TypedFailure) or not is_substack_feed(response.content):
        # Not served by Substack (e.g. a publication that moved to Ghost but
        # was followed as a Substack): there is no Substack paywall to read.
        return items
    if include_paid and (login is None or not full_text):
        return items  # previews are what was asked for: nothing to look up

    # Ask the host the feed was finally served from: `*.substack.com` often
    # redirects to the publication's own domain.
    final = urlsplit(str(response.url))
    base = f"{final.scheme}://{final.netloc}"
    audiences = await _audiences(ctx, base, items)
    if not include_paid or login is None:
        return [item for item in items if not _is_paid(item, audiences)]
    try:
        await _check_login(ctx, base, login)
        return await _signed_in(ctx, base, items, audiences, login, include_images)
    except _LoginRefused:
        return TypedFailure("auth_required", "substack login rejected")


async def _audiences(ctx, base: str, items: list[Item]) -> dict[str, str] | None:
    """`slug -> audience` for the publication's recent posts, or `None`.

    One request, and only when the feed holds a post whose audience could be
    read: a feed with no post link, or with no posts at all, has nothing to ask
    about. The archive is a single page (no `offset`, `limit` at most 25,
    checked 2026-11-07), so this is also the most posts it can answer for.

    `None` means the lookup told us nothing — the request failed, or its body is
    not the list we expect. That is a filter lost, not a source failed
    (docs/adr/0061), so the caller keeps everything and the log carries the note.
    """
    if not any(post_slug(item) is not None for item in items):
        return None  # nothing the archive could classify
    # No `offset`: the host refuses it at any value ("Invalid value", checked
    # 2026-11-07) and answered 400 for every publication, which failed five
    # sources on a fresh account while their feeds fetched perfectly.
    response = await ctx.http.get(
        f"{base}/api/v1/archive?sort=new&limit={ARCHIVE_LIMIT}",
        headers={"Accept": "application/json"},
    )
    failure = http_failure(response.status_code)
    if failure is not None:
        ctx.log("warning", "archive answered %s; keeping the feed as it came", failure.detail)
        return None
    audiences = parse_archive(response.content)
    if isinstance(audiences, TypedFailure):
        ctx.log("warning", "archive skipped (%s); keeping the feed as it came", audiences.detail)
        return None
    return audiences


async def _check_login(ctx, base: str, login: str) -> None:
    """Raise `_LoginRefused` unless Substack accepts the login on this host.

    Needed because a post read with a wrong or expired login is not refused:
    Substack answers 200 with the anonymous preview (checked 2026-11-05), so
    the reader would never learn the login stopped working. The account
    endpoint does answer 401 "Please sign in". Only the status is read; the
    profile it returns is not parsed or kept. A server error here says
    nothing about the login, so the post reads go ahead.
    """
    response = await ctx.http.get(
        f"{base}/api/v1/user/profile/self",
        headers={"Accept": "application/json", "Cookie": f"{SESSION_COOKIE}={login}"},
    )
    if response.status_code in (401, 403):
        raise _LoginRefused()


async def _signed_in(
    ctx,
    base: str,
    items: list[Item],
    audiences: dict[str, str] | None,
    login: str,
    include_images: bool,
) -> list[Item]:
    """Every item, with each paid post replaced by the subscriber's full copy."""
    gate = asyncio.Semaphore(POST_CONCURRENCY)

    async def full(item: Item) -> Item:
        slug = post_slug(item)
        if slug is None or not _is_paid(item, audiences):
            return item  # free posts already carry their whole body
        async with gate:
            html = await _post_html(ctx, base, slug, login)
        return with_body_html(item, html, include_images=include_images) if html else item

    return list(await asyncio.gather(*(full(item) for item in items)))


async def _post_html(ctx, base: str, slug: str, login: str) -> str | None:
    """A post's `body_html` as the signed-in reader sees it; `None` to keep the preview."""
    try:
        response = await ctx.http.get(
            f"{base}/api/v1/posts/{quote(slug, safe='')}",
            headers={"Accept": "application/json", "Cookie": f"{SESSION_COOKIE}={login}"},
        )
    except Exception:  # fail small: one unreadable post keeps its preview
        return None
    if response.status_code in (401, 403):
        raise _LoginRefused()
    if response.status_code >= 400:
        return None
    try:
        post = json.loads(response.content)
    except ValueError:
        return None
    html = post.get("body_html") if isinstance(post, dict) else None
    return html if isinstance(html, str) and html.strip() else None


def session_cookie(raw: object) -> str | None:
    """The `substack.sid` value from what the reader pasted, or `None`.

    Accepts the bare value or `substack.sid=<value>` as a browser shows it.
    A value that could break the header (`;`, a line break) is not a cookie.
    """
    if not isinstance(raw, str):
        return None
    value = raw.strip()
    prefix = f"{SESSION_COOKIE}="
    if value.startswith(prefix):
        value = value[len(prefix) :].strip()
    if not value or any(c in value for c in ";\r\n"):
        return None
    return value


def _is_paid(item: Item, audiences: dict[str, str] | None) -> bool:
    """Whether the archive proves this post is paid (docs/adr/0061).

    Only a listed audience we do not know to be free is proof. No archive, no
    post slug, or no entry for that slug proves nothing, so the post is kept:
    the filter removes what it can prove and never what it cannot.
    """
    if not audiences:
        return False
    slug = post_slug(item)
    if slug is None:
        return False
    audience = audiences.get(slug)
    return audience is not None and audience not in FREE_AUDIENCES


def is_substack_feed(document: bytes) -> bool:
    """Whether Substack generated this feed (its channel says `<generator>Substack`)."""
    return _GENERATOR.search(document) is not None


def parse_archive(document: bytes) -> dict[str, str] | TypedFailure:
    """`slug -> audience` from an archive response, or a `parse_error`.

    The endpoint answered a bare list until 2026-11-07 and answers
    `{"posts": [...]}` now, so both envelopes are read: a body a host can change
    without notice should not decide whether a source works.
    """
    try:
        payload = json.loads(document)
    except ValueError:
        return TypedFailure("parse_error", "archive is not JSON")
    posts = payload.get("posts") if isinstance(payload, dict) else payload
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
