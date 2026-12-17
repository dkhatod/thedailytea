"""Substack plugin — first-party, operator-trusted (docs/plugins.md, docs/adr/0043).

Reads one publication's RSS feed (`config["url"]`, `https://<host>/feed`)
through `ctx.http` and returns one `article@1` item per post, parsed by the
SDK's shared feed parser (`app.plugins.feedparse`).

**Paid posts.** A Substack feed lists paid-only posts as truncated previews,
with nothing in the feed that tells them apart (a paid preview runs to several
thousand characters, so length does not say either, checked 2026-11-07).
Substack's own archive endpoint does: `GET https://<host>/api/v1/archive`
returns each recent post's `slug` and `audience`.

The plugin does not decide what prints. It **classifies** every post it returns
and stores the classification on the item, under `payload.paywall`
(`app.composition.paywall`, docs/adr/0070): what the archive says the post costs
(`state`), whether the stored text is the whole post (`body`), and the archive's
own word as evidence (`audience`). The paper then prints only a body it can
prove is complete — so a preview, which is half a story, never reaches an
edition, and neither does a post whose proof was lost.

Silence proves nothing, so a post the archive does not list, and every post in a
run whose archive could not be read, is stored as `unverified` with an
`unknown` body. The run is `ok`: a lookup that fails is never a failed source
(docs/adr/0061). An archive that answers a status or a body we cannot read is a
proof lost for one run, and the edition's frozen source snapshot counts those
posts (`refused_unverified`). A feed that Substack did not generate (no
`<generator>Substack`) has no Substack paywall, and its items carry no
classification at all.

**Include paid posts** (default off) keeps proven paid posts in the store, which
the default drops. Their preview is still not printable; the setting is what
turns on the signed-in read below.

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

**A writer's profile (docs/adr/0077).** A source may follow
`https://substack.com/@<name>` instead of a feed. A profile handle is not
always the publication's address, and the API that stores the source never
fetches, so each fetch first asks Substack which publication the profile
writes (`GET https://substack.com/api/v1/user/<name>/public_profile`, its
`primaryPublication`), then reads that publication's feed as usual. An unknown
profile, or one with no publication, is `not_found`.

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

import httpx

from app.plugins.feedparse import FEED_ACCEPT, http_failure, parse_feed, with_body_html
from app.plugins.sdk import FetchResult, Item, TypedFailure

# Audiences whose posts are free to read in full. Anything else — `only_paid`,
# `founding`, or a value Substack adds later — is treated as paid.
FREE_AUDIENCES = frozenset({"everyone", "only_free"})

# The payload key this plugin classifies a post under, and the values a
# classification may hold (docs/plugins.md §3, app.composition.paywall).
PAYWALL_KEY = "paywall"
FREE_STATE = "free"
PAID_STATE = "paid"
UNVERIFIED_STATE = "unverified"
FULL_BODY = "full"
PREVIEW_BODY = "preview"
UNKNOWN_BODY = "unknown"

# A feed lists about 20 posts; the archive's newest 50 always covers them.
# The host accepts at most 25 and refuses any `offset` at all (checked
# 2026-11-07): the archive is one page now, so this is also the number of posts
# whose audience the plugin can learn.
ARCHIVE_LIMIT = 25

# Paid posts read at once when signed in: polite to one publication's host.
POST_CONCURRENCY = 4

SESSION_COOKIE = "substack.sid"

_GENERATOR = re.compile(rb"<generator>\s*Substack\s*</generator>")

PROFILE_PREFIX = "https://substack.com/@"
_PROFILE_HANDLE = re.compile(r"^[a-z0-9_][a-z0-9_-]{0,62}$")
_PUBLICATION_HOST = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
_SUBDOMAIN = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")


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

    if url.startswith(PROFILE_PREFIX):
        found = await profile_feed(ctx, url.removeprefix(PROFILE_PREFIX))
        if isinstance(found, TypedFailure):
            return found
        url = found

    response = await ctx.http.get(url, headers={"Accept": FEED_ACCEPT})
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    # The parse is CPU: off the loop so the run's other sources keep moving.
    items = await asyncio.to_thread(
        parse_feed, response.content, full_text=full_text, include_images=include_images
    )
    if isinstance(items, TypedFailure) or not is_substack_feed(response.content):
        # Not served by Substack (e.g. a publication that moved to Ghost but
        # was followed as a Substack): there is no Substack paywall to read.
        return items

    # Ask the host the feed was finally served from: `*.substack.com` often
    # redirects to the publication's own domain.
    final = urlsplit(str(response.url))
    base = f"{final.scheme}://{final.netloc}"
    # The archive is the proof of what a post costs, so it is asked even when
    # `include_paid` is on without a login: a free post must keep printing, and
    # that answer needs the archive as much as a paid one does.
    audiences = await _audiences(ctx, base, items)
    signed_in = include_paid and login is not None and full_text
    if not signed_in:
        # Off, the source keeps its promise not to store paid posts. On, they
        # are stored with their classification and the paper decides.
        kept = items if include_paid else [i for i in items if state_of(i, audiences) != PAID_STATE]
        return [_classified(item, audiences, full=False) for item in kept]
    try:
        await _check_login(ctx, base, login)
        items, read_in_full = await _signed_in(ctx, base, items, audiences, login, include_images)
    except _LoginRefused:
        return TypedFailure("auth_required", "substack login rejected")
    return [_classified(item, audiences, full=post_slug(item) in read_in_full) for item in items]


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


async def _audiences(ctx, base: str, items: list[Item]) -> dict[str, str] | None:
    """`slug -> audience` for the publication's recent posts, or `None`.

    One request, and only when the feed holds a post whose audience could be
    read: a feed with no post link, or with no posts at all, has nothing to ask
    about. The archive is a single page (no `offset`, `limit` at most 25,
    checked 2026-11-07), so this is also the most posts it can answer for.

    `None` means the lookup told us nothing — the request failed, or its body is
    not the list we expect. That is a proof lost, not a source failed
    (docs/adr/0061), so the caller keeps the feed and classifies every post in
    it `unverified`: the run succeeds, and the paper refuses the unproven posts.
    """
    if not any(post_slug(item) is not None for item in items):
        return None  # nothing the archive could classify
    # No `offset`: the host refuses it at any value ("Invalid value", checked
    # 2026-11-07) and answered 400 for every publication, which failed five
    # sources on a fresh account while their feeds fetched perfectly.
    try:
        response = await ctx.http.get(
            f"{base}/api/v1/archive?sort=new&limit={ARCHIVE_LIMIT}",
            headers={"Accept": "application/json"},
        )
    except httpx.HTTPError as exc:
        # A network failure is the same proof lost as an error status: the feed
        # is readable and the run must not become `unreachable` (docs/adr/0061).
        # `CancelledError` is a BaseException, so a cancelled fetch still stops.
        ctx.log(
            "warning",
            "archive unreachable (%s); keeping the feed as it came",
            type(exc).__name__,
        )
        return None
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
) -> tuple[list[Item], frozenset[str]]:
    """Every item, with each paid post replaced by the subscriber's full copy.

    Also returns the slugs whose body is now the whole post. A post counts only
    when the signed-in read returned **more of it than the feed did**: the
    endpoint serves one of two shapes, the anonymous preview or the whole post
    (docs/adr/0044), and a valid login that is not entitled to this publication
    is answered with the same preview the feed already carries. A response that
    repeats the feed, or is shorter, bought nothing, so the claim stays
    `preview` and the paper does not print it (docs/adr/0070).
    """
    gate = asyncio.Semaphore(POST_CONCURRENCY)

    async def full(item: Item) -> tuple[Item, str | None]:
        slug = post_slug(item)
        if slug is None or state_of(item, audiences) != PAID_STATE:
            return item, None  # free posts already carry their whole body
        async with gate:
            html = await _post_html(ctx, base, slug, login)
        if not html:
            return item, None  # the preview stays, and the claim says so
        unlocked = await asyncio.to_thread(
            with_body_html, item, html, include_images=include_images
        )
        if body_length(unlocked) <= body_length(item):
            return item, None  # the login did not unlock this post
        return unlocked, slug

    read = await asyncio.gather(*(full(item) for item in items))
    return [item for item, _ in read], frozenset(slug for _, slug in read if slug is not None)


def body_length(item: Item) -> int:
    """How much text the item's body carries, for the subscriber-read comparison.

    Only the comparison matters, and only the plugin can make it: the composer's
    own measure is not importable from here (plugin boundary), so this counts the
    text in the same block kinds it draws.
    """
    body = item["payload"].get("body")
    if not isinstance(body, list):
        return 0
    total = 0
    for block in body:
        if not isinstance(block, dict):
            continue
        text = block.get("text")
        entries = block.get("items")
        if isinstance(text, str):
            total += len(text)
        if isinstance(entries, list):
            total += sum(len(entry) for entry in entries if isinstance(entry, str))
    return total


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


def state_of(item: Item, audiences: dict[str, str] | None) -> str:
    """What the archive says this post costs: `free`, `paid`, or `unverified`.

    Only an audience the archive lists decides anything. No archive, no post
    slug, or no entry for that slug is `unverified`: the post is kept and
    classified, and the paper refuses it until something proves it readable
    (docs/adr/0070).
    """
    if not audiences:
        return UNVERIFIED_STATE
    slug = post_slug(item)
    audience = audiences.get(slug) if slug is not None else None
    if audience is None:
        return UNVERIFIED_STATE
    return FREE_STATE if audience in FREE_AUDIENCES else PAID_STATE


def audience_of(item: Item, audiences: dict[str, str] | None) -> str | None:
    """The archive's own word for this post, kept as evidence; never a rule."""
    slug = post_slug(item)
    return audiences.get(slug) if audiences and slug is not None else None


def _classified(item: Item, audiences: dict[str, str] | None, *, full: bool) -> Item:
    """The item with its paywall classification stored on the payload.

    `full` says whether this run holds the whole post: true for a free post
    (the feed serves it whole) and for a paid post Substack served to the
    reader's login. A paid post without that copy is a `preview`; a post with no
    proof is `unknown`, because nobody can say which shape it is.
    """
    state = state_of(item, audiences)
    body = (
        FULL_BODY
        if state == FREE_STATE or (state == PAID_STATE and full)
        else PREVIEW_BODY
        if state == PAID_STATE
        else UNKNOWN_BODY
    )
    return {
        **item,
        "payload": {
            **item["payload"],
            PAYWALL_KEY: {"state": state, "body": body, "audience": audience_of(item, audiences)},
        },
    }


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
