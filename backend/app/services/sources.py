"""Following sources. Substack creators are `substack` plugin sources (docs/plugins.md)."""

from __future__ import annotations

import asyncio
import datetime as dt
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.sources import InvalidSourceError, config_hash, identity_config
from app.core.sources.feed import normalize_feed
from app.core.sources.settings import validate_create
from app.core.sources.substack import normalize_substack
from app.repositories.profiles import ProfileRepository
from app.repositories.sources import ALIAS_MAX, SourceRepository
from app.repositories.sources import LinkedSource as LinkedSource
from app.services.connections import require_own_connection
from app.services.jobs import INGEST, enqueue, job_state
from app.services.papers import get_or_create_default
from app.services.plugin_schema import require_plugin_config_schema
from app.services.plugins import (
    SettingsUnavailableError,
    catalog_entry,
    plugin_timeout_s,
)
from app.services.source_channels import (
    SUBSTACK_TAG,
    normalize_channels,
)
from app.services.source_follow import FollowResult as FollowResult
from app.services.source_sections import default_section
from app.services.worker_health import worker_is_alive

RSS_PLUGIN = "rss"
SUBSTACK_PLUGIN = "substack"
# A source starts with tags that say where it came from and what it carries, so a
# section can route to it before the reader has named a channel. Substack keeps
# its own word; any other feed is a `feed`; a configured plugin is tagged with its
# id. The reader can rename or drop any of them on the source, so none of these is
# reserved.
FEED_TAG = "feed"


def kind_tags(produces: Sequence[str] | None) -> list[str]:
    """The item kinds a plugin emits, as tags a section can route by.

    A manifest declares `produces = ["article@1"]`; the part before the `@` is the
    item kind, which is also the word the settings surface offers. ADR-0046
    dropped the kind *filter* and kept the kinds as a vocabulary, so a source's
    kind is a tag like any other and the composer needs no special case.
    """
    kinds: list[str] = []
    for entry in produces or ():
        kind = entry.split("@", 1)[0].strip()
        if kind and kind not in kinds:
            kinds.append(kind)
    return kinds


#: What an RSS or Atom feed carries. The plugin's own `produces` says the same;
#: it is written here because following a feed never loads the manifest.
RSS_KINDS = ["article"]


async def add_substack(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    now: dt.datetime,
    handle_or_url: str,
    profile_id: uuid.UUID | None = None,
    alias: str | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
    genre: str | None = None,
) -> FollowResult:
    """Follow a Substack in a paper (the default paper when none is given).

    `tags` are the reader's channels, given while adding. They are kept beside
    the paper's own `substack` marker, never instead of it.

    Following the same publication twice reuses the source row (total unique
    index on config hash). Nothing is fetched here — the API never fetches;
    posts arrive when the paper is next generated (`app.services.refresh`).
    The caller commits.
    """
    substack = normalize_substack(handle_or_url)
    schema = await require_plugin_config_schema(session, SUBSTACK_PLUGIN)
    return await _follow(
        session,
        user_id=user_id,
        now=now,
        profile_id=profile_id,
        plugin_id=SUBSTACK_PLUGIN,
        schema=schema,
        config={"url": substack.feed_url},
        name=name or substack.name,
        alias=alias or substack.alias,
        tags=[SUBSTACK_TAG, *RSS_KINDS, *(normalize_channels(tags) if tags else [])],
        feed_url=substack.feed_url,
        genre=genre,
    )


async def add_feed(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    now: dt.datetime,
    url: str,
    profile_id: uuid.UUID | None = None,
    tags: list[str] | None = None,
) -> FollowResult:
    """Follow any RSS or Atom feed by its link, the same way as `add_substack`.

    Without `tags` the source starts as `feed`, so a section can route to it
    before the reader names a channel.
    """
    feed = normalize_feed(url)
    schema = await require_plugin_config_schema(session, RSS_PLUGIN)
    return await _follow(
        session,
        user_id=user_id,
        now=now,
        profile_id=profile_id,
        plugin_id=RSS_PLUGIN,
        schema=schema,
        config={"url": feed.feed_url},
        name=feed.name,
        alias=feed.alias,
        tags=[*(normalize_channels(tags) if tags else [FEED_TAG]), *RSS_KINDS],
        feed_url=feed.feed_url,
    )


async def add_configured(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    now: dt.datetime,
    plugin_id: str,
    config: dict[str, Any],
    name: str,
    profile_id: uuid.UUID | None = None,
    alias: str | None = None,
    tags: list[str] | None = None,
) -> FollowResult:
    """Follow a plugin source whose identity lives in its config document.

    Without `tags` the source starts under the plugin's own id.

    `all_events` is the first: the config is `{"city": "blacksburg"}` and the
    city is read-only afterwards (a different city is a different source), so
    creation is the only place it can be set. `validate_create` applies the
    same guards as an edit — no secret in the plain config column, schema
    defaults filled in, the document validated against the plugin's
    `config.schema.json` — so a malformed one is refused before anything is
    written. Nothing is fetched here: the API never fetches (ADR-0009). The
    caller commits.
    """
    manifest = await catalog_entry(session, plugin_id)  # 404 for an unknown plugin
    schema = manifest.get("config_schema")
    if not isinstance(schema, dict):
        # Loaded, but not configurable: the settings contract cannot exist.
        raise SettingsUnavailableError()
    stored = validate_create(schema, config)
    provider = manifest.get("auth_provider")
    if isinstance(provider, str):
        await require_own_connection(session, user_id=user_id, provider=provider, config=stored)
    if alias is None:
        alias = (
            "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-")[:ALIAS_MAX]
            or "source"
        )
    return await _follow(
        session,
        user_id=user_id,
        now=now,
        profile_id=profile_id,
        plugin_id=plugin_id,
        schema=schema,
        config=stored,
        name=name,
        alias=alias,
        tags=[
            *(normalize_channels(tags) if tags else [plugin_id]),
            *kind_tags(manifest.get("produces")),
        ],
        feed_url=None,
    )


async def _follow(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    now: dt.datetime,
    profile_id: uuid.UUID | None,
    plugin_id: str,
    schema: dict[str, Any],
    config: dict[str, Any],
    name: str,
    alias: str,
    tags: list[str],
    feed_url: str | None,
    genre: str | None = None,
) -> FollowResult:
    # `name` and `alias` land in Postgres text columns, which cannot hold a
    # NUL byte; a caller-supplied one (a Substack follow's name, a plugin
    # source's name or alias) is refused here — the one door every follow
    # passes through — instead of reaching the insert as a 500. Feed and
    # Substack-derived names and aliases are built from regex-checked hosts
    # and cannot carry one. The value is never echoed.
    if "\x00" in name:
        raise InvalidSourceError("a source name cannot contain a NUL byte")
    if "\x00" in alias:
        raise InvalidSourceError("a source alias cannot contain a NUL byte")
    if profile_id is None:
        profile_id = (await get_or_create_default(session, user_id=user_id, now=now)).id
    else:
        await ProfileRepository(session, user_id=user_id).get(profile_id)  # 404 if not theirs

    config = dict(config)
    sources = SourceRepository(session, user_id=user_id)
    digest = config_hash(identity_config(plugin_id, schema, config))
    # Following a source the user removed earlier reuses its row (`created` is
    # False) but is a fresh follow, not "already following". `restored` comes
    # from the winning write itself (repository locks the row), never a
    # preflight read here.
    source_id, created, restored, source_updated_at = await sources.create_or_unarchive(
        plugin_id=plugin_id,
        name=name,
        config=config,
        config_hash=digest,
        tags=tags,
    )
    linked_alias, link_added = await sources.link(
        profile_id=profile_id, source_id=source_id, alias=alias
    )
    if link_added:
        choice = default_section(plugin_id=plugin_id, tags=tags, genre=genre, config=config)
        await sources.set_initial_home(
            profile_id=profile_id, source_id=source_id, section=choice.section
        )
    return FollowResult(
        source_id=source_id,
        paper_id=profile_id,
        alias=linked_alias,
        name=name,
        feed_url=feed_url,
        created=created,
        already_following=not link_added and not restored,
        needs_first_fetch=created or restored,
        source_updated_at=source_updated_at,
    )


FETCH_WAIT_S = 30.0
_POLL_S = 0.1


@dataclass(frozen=True)
class FetchNowResult:
    # False: the worker had not finished in time; the fetch carries on.
    finished: bool
    source: LinkedSource


async def fetch_source_now(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    now: dt.datetime,
    wait_s: float = FETCH_WAIT_S,
) -> FetchNowResult:
    """Queue a fetch of one source for the worker and wait for it.

    The API never fetches (docs/user-flows.md): the worker does, and this request
    only waits for the job to finish. `finished` is False when the worker has
    not finished within `wait_s`; the fetch still completes in the background.
    The result carries the source as it now stands. No edition is made. A
    second click while one is running reuses that job.
    """
    sources = SourceRepository(session, user_id=user_id)
    profile_id = await sources.paper_of(source_id)
    job_id = await enqueue(
        session,
        kind=INGEST,
        user_id=user_id,
        profile_id=profile_id,
        slot=f"source-{source_id}",
        run_at=now,
        payload={"source_id": str(source_id)},
    )
    await session.commit()
    loop = asyncio.get_running_loop()
    deadline = loop.time() + wait_s
    while True:
        state = await job_state(session, job_id, user_id=user_id)
        await session.commit()  # end the read so the next poll sees new rows
        finished = state not in ("pending", "running")
        if finished or loop.time() >= deadline:
            linked = await sources.list_for_profile(profile_id)
            return FetchNowResult(finished, next(ls for ls in linked if ls.source.id == source_id))
        await asyncio.sleep(_POLL_S)


VERIFY_WAIT_S = 25.0
# A plugin's own budget is the honest upper bound on its first fetch (a stealth
# render is ~20s cold), so the wait is the larger of the two, plus margin.
VERIFY_MARGIN_S = 10.0
VERIFY_WAIT_MAX_S = 240.0

# What a failed first fetch means for the person who just pasted the link.
_CHECK_CODES = {
    "parse_error": "unsupported_source",
    "schema_violation": "unsupported_source",
    "auth_required": "unsupported_source",
    "plugin_crash": "unsupported_source",
    "refused": "unsupported_source",
    "not_found": "source_not_found",
    "unreachable": "source_unreachable",
    "timeout": "source_unreachable",
    "rate_limited": "source_unreachable",
}


# Failures that say the site did not answer this time, not that the link is
# wrong. A configured plugin source that meets one on its first fetch is kept,
# marked failing, and tried again; the reader can finish setting it up (e.g. add
# a YouTube API key) instead of being locked out while a site is down.
TRANSIENT_FAILURES = frozenset({"unreachable", "timeout", "rate_limited"})


class SourceCheckError(AppError):
    """The first fetch of a new source failed, so it was not kept.

    The `code` says why, in the user's terms: the link is not something a plugin
    can read (`unsupported_source`), the address does not exist
    (`source_not_found`), or it could not be reached (`source_unreachable`).
    A refusal is `unsupported_source`, not `source_unreachable`: the host
    answered, so the address is right and the link is what cannot be read
    (docs/plugins.md).
    """

    http_status = 422

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def check_failure(run_error: str | None) -> SourceCheckError:
    """The error for a first fetch that failed with this typed run error."""
    code = _CHECK_CODES.get(run_error or "", "unsupported_source")
    return SourceCheckError(code, "the first fetch failed")


async def verify_new_source(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    now: dt.datetime,
    wait_s: float | None = None,
    allow_empty: bool = False,
    keep_when_down: bool = False,
    expected_updated_at: dt.datetime | None = None,
) -> bool:
    """Check a just-added source by fetching it once, through the worker.

    The API never fetches (docs/user-flows.md), so this queues the same one-source
    job as "Fetch now" and waits for it. Returns True when the source read
    fine, and False when the worker had not finished in time: the source is
    kept, unchecked, and its status will say how the fetch went. When the fetch
    failed, the source is removed and `SourceCheckError` says why, so a link
    that cannot be supported is never accepted. The caller commits.

    `allow_empty` keeps a source whose first fetch legitimately held nothing
    (a configured plugin source with a window, on a quiet day); for a feed an
    empty first fetch still means "nothing this paper can print".

    `keep_when_down` keeps a source whose first fetch failed only because the
    site did not answer (`TRANSIENT_FAILURES`): it stays, unchecked (False),
    and its status says it is retrying. A wrong link or a refused login is
    still removed and refused. Feeds and Substacks do not pass it: there an
    unreachable host is most often a mistyped one (ADR-0046).
    """
    if not await worker_is_alive(session, now=now):
        return False  # nothing would fetch it: keep it unchecked rather than wait
    if wait_s is None:
        wait_s = await verify_wait_s(session, user_id=user_id, source_id=source_id)
    result = await fetch_source_now(
        session,
        user_id=user_id,
        source_id=source_id,
        now=now,
        wait_s=wait_s,
    )
    if not result.finished:
        return False
    if result.source.last_run_status == "failed":
        if keep_when_down and result.source.last_run_error in TRANSIENT_FAILURES:
            return False
        if not await _fail_check(
            session, user_id=user_id, source_id=source_id, expected_updated_at=expected_updated_at
        ):
            return False  # superseded by a later follow: never archive it
        raise check_failure(result.source.last_run_error)
    if result.source.last_run_items == 0 and not allow_empty:
        # It reads fine but holds nothing the paper can print: the plugin keeps
        # only entries with full article text (ADR-0010), so a feed of headlines
        # and links would be followed forever and add nothing.
        if not await _fail_check(
            session, user_id=user_id, source_id=source_id, expected_updated_at=expected_updated_at
        ):
            return False  # superseded by a later follow: never archive it
        raise SourceCheckError("source_empty", "the feed has no full articles")
    return True


async def _fail_check(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    expected_updated_at: dt.datetime | None,
) -> bool:
    """Archive a source whose first fetch failed — unless it changed since.

    With a token (the API follow path), the archive is a CAS on
    `sources.updated_at`: if the reader removed and re-followed the source
    while this check ran, the stale failure archives nothing and the check
    answers False (kept, unchecked) instead of refusing the new follow.
    Without one (direct callers), the check archives as it always did.
    Commits either way, like the refusal it stands in for.
    """
    repo = SourceRepository(session, user_id=user_id)
    if expected_updated_at is None:
        await repo.archive(source_id)
    elif not await repo.archive_if_unchanged(source_id, expected_updated_at=expected_updated_at):
        await session.commit()
        return False
    await session.commit()
    return True


async def verify_wait_s(
    session: AsyncSession, *, user_id: uuid.UUID, source_id: uuid.UUID
) -> float:
    """How long to wait for the first fetch: the plugin's own budget, capped.

    A walled render costs ~20s before the job claim and the poll are counted, so
    a fixed 25s left the AllEvents add silently "unchecked" on a cold worker.
    The manifest states the real bound; use it.
    """
    source = await SourceRepository(session, user_id=user_id).get(source_id)
    timeout = await plugin_timeout_s(session, source.plugin_id)
    if timeout is None:
        return VERIFY_WAIT_S
    return min(max(VERIFY_WAIT_S, timeout + VERIFY_MARGIN_S), VERIFY_WAIT_MAX_S)
