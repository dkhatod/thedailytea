"""Following sources. Substack creators are `substack` plugin sources (docs/adr/0043)."""

from __future__ import annotations

import asyncio
import datetime as dt
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.source_secrets import decrypt_secrets, encrypt_secrets
from app.core.sources import InvalidSourceError, config_hash, identity_config
from app.core.sources.feed import normalize_feed
from app.core.sources.settings import (
    apply_update,
    secret_status,
    validate_create,
)
from app.core.sources.substack import normalize_substack
from app.repositories.errors import NotFoundError
from app.repositories.profiles import ProfileRepository
from app.repositories.sources import ALIAS_MAX, Source, SourceRepository
from app.repositories.sources import LinkedSource as LinkedSource
from app.services.connections import require_own_connection
from app.services.jobs import INGEST, enqueue, job_state, worker_is_alive
from app.services.papers import get_or_create_default
from app.services.plugins import (
    SettingsUnavailableError,
    catalog_entry,
    plugin_timeout_s,
)

RSS_PLUGIN = "rss"
SUBSTACK_PLUGIN = "substack"
SUBSTACK_TAG = "substack"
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

# A channel is a reader-named word, not a taxonomy path. These bounds keep the
# list readable in the editor and refuse a paste that is really a document.
CHANNEL_MAX = 40
CHANNELS_MAX = 12

# Tags the paper writes itself (the source manager groups a Substack by
# `substack`). A reader never sees or edits them, so the channel API keeps them
# and refuses the name.
RESERVED_TAGS = frozenset({SUBSTACK_TAG})


class ChannelError(AppError):
    """A channel name the paper refuses, in the reader's terms.

    `code` is `invalid_channel` (blank or too long) or `too_many_channels`
    (more than `CHANNELS_MAX` on one source). The value is never echoed.
    """

    http_status = 422

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def normalize_channels(names: list[str]) -> list[str]:
    """Trim each name, drop blanks, and drop a repeat that differs in case.

    The first spelling wins, so the reader keeps what they typed: `Tech` and
    `tech` are one channel, shown as the first. Routing compares case-folded
    names (`services.compose`), so a section written `tech` still matches.
    """
    out: list[str] = []
    seen: set[str] = set()
    for name in names:
        clean = " ".join(name.split())
        if not clean:
            continue
        # Postgres text cannot contain NUL; it survives the squeeze above
        # (a NUL is not whitespace), so it must be refused here, at the one
        # door every channel write passes through, never echoed.
        if "\x00" in clean:
            raise ChannelError("invalid_channel", "a channel name cannot contain a NUL byte")
        if len(clean) > CHANNEL_MAX:
            raise ChannelError("invalid_channel", f"a channel name is at most {CHANNEL_MAX}")
        key = clean.casefold()
        if key in RESERVED_TAGS:
            raise ChannelError("reserved_channel", f"`{clean}` is set by the paper")
        if key in seen:
            continue
        seen.add(key)
        out.append(clean)
    if len(out) > CHANNELS_MAX:
        raise ChannelError("too_many_channels", f"a source has at most {CHANNELS_MAX} channels")
    return out


async def set_source_channels(
    session: AsyncSession, *, user_id: uuid.UUID, source_id: uuid.UUID, tags: list[str]
) -> list[str]:
    """Replace one source's channels, keeping the paper's own tags. The caller commits."""
    repo = SourceRepository(session, user_id=user_id)
    channels = normalize_channels(tags)
    current = await repo.tags_of([source_id])
    kept = [tag for tag in current.get(source_id, []) if tag.casefold() in RESERVED_TAGS]
    await repo.set_tags(source_id, [*kept, *channels])
    return channels


async def assign_channels(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    source_ids: list[uuid.UUID],
    add: list[str],
    remove: list[str],
) -> int:
    """Add and remove channels on many sources; returns sources changed.

    One missing, archived or foreign source refuses the whole request with
    `NotFoundError`, so a bulk write is all-or-nothing. The caller commits.
    """
    repo = SourceRepository(session, user_id=user_id)
    wanted = list(dict.fromkeys(source_ids))
    current = await repo.tags_of(wanted)
    if len(current) != len(wanted):
        raise NotFoundError("source")
    adding = normalize_channels(add)
    dropping = {name.casefold() for name in normalize_channels(remove)}
    updates: dict[uuid.UUID, list[str]] = {}
    for source_id in wanted:
        reserved = [tag for tag in current[source_id] if tag.casefold() in RESERVED_TAGS]
        channels = [tag for tag in current[source_id] if tag.casefold() not in RESERVED_TAGS]
        kept = [tag for tag in channels if tag.casefold() not in dropping]
        merged = [*reserved, *normalize_channels([*kept, *adding])]
        if merged != current[source_id]:
            updates[source_id] = merged
    await repo.set_tags_many(updates)
    return len(updates)


@dataclass(frozen=True)
class FollowResult:
    source_id: uuid.UUID
    profile_id: uuid.UUID
    alias: str
    name: str
    # None for a configured plugin source: its address is not a feed.
    feed_url: str | None
    created: bool
    already_following: bool
    needs_first_fetch: bool
    # The source's `updated_at` at follow time: the token a first-fetch
    # check must still match before it may archive this source (brief A).
    source_updated_at: dt.datetime


async def add_substack(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    handle_or_url: str,
    profile_id: uuid.UUID | None = None,
    alias: str | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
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
    return await _follow(
        session,
        user_id=user_id,
        profile_id=profile_id,
        plugin_id=SUBSTACK_PLUGIN,
        config={"url": substack.feed_url},
        name=name or substack.name,
        alias=alias or substack.alias,
        tags=[SUBSTACK_TAG, *RSS_KINDS, *(normalize_channels(tags) if tags else [])],
        feed_url=substack.feed_url,
    )


async def add_feed(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    url: str,
    profile_id: uuid.UUID | None = None,
    tags: list[str] | None = None,
) -> FollowResult:
    """Follow any RSS or Atom feed by its link, the same way as `add_substack`.

    Without `tags` the source starts as `feed`, so a section can route to it
    before the reader names a channel.
    """
    feed = normalize_feed(url)
    return await _follow(
        session,
        user_id=user_id,
        profile_id=profile_id,
        plugin_id=RSS_PLUGIN,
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
        profile_id=profile_id,
        plugin_id=plugin_id,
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
    profile_id: uuid.UUID | None,
    plugin_id: str,
    config: dict[str, Any],
    name: str,
    alias: str,
    tags: list[str],
    feed_url: str | None,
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
        profile_id = (await get_or_create_default(session, user_id=user_id)).id
    else:
        await ProfileRepository(session, user_id=user_id).get(profile_id)  # 404 if not theirs

    config = dict(config)
    sources = SourceRepository(session, user_id=user_id)
    digest = config_hash(identity_config(plugin_id, config))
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
    return FollowResult(
        source_id=source_id,
        profile_id=profile_id,
        alias=linked_alias,
        name=name,
        feed_url=feed_url,
        created=created,
        already_following=not link_added and not restored,
        needs_first_fetch=created or restored,
        source_updated_at=source_updated_at,
    )


@dataclass(frozen=True)
class SourceSettings:
    """A source's settings as the API shows them. Secrets appear only as
    "stored or not", never as values (docs/adr/0014)."""

    source: Source
    schema: dict[str, Any]
    secrets_set: dict[str, bool]


async def get_source_settings(
    session: AsyncSession, *, user_id: uuid.UUID, source_id: uuid.UUID, secrets_key: str
) -> SourceSettings:
    """The source, its plugin's config schema, and which secrets are stored.

    One round-trip: the row, its health, its encrypted secrets and the
    plugin's schema come back joined (TASK-DK0064), because the cloud
    round-trip — not the SQL — is the cost of opening the card.
    """
    bundle = await SourceRepository(session, user_id=user_id).get_settings_bundle(source_id)
    if bundle.config_schema is None:
        raise SettingsUnavailableError()
    stored = decrypt_secrets(bundle.secrets_encrypted, key=secrets_key)
    status = secret_status(bundle.config_schema, stored)
    return SourceSettings(bundle.source, bundle.config_schema, status)


async def update_source_settings(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    config: dict[str, Any],
    secrets: dict[str, str | None],
    secrets_key: str,
) -> SourceSettings:
    """Validate and save a settings edit. Takes effect on the next fetch.

    Nothing already fetched is rewritten, and `config_hash` is never part of
    the write, so the source stays the same row (docs/adr/0013, 0014). The
    caller commits.
    """
    sources = SourceRepository(session, user_id=user_id)
    bundle = await sources.get_settings_bundle(source_id)  # 404 before anything else
    if bundle.config_schema is None:
        raise SettingsUnavailableError()
    stored = decrypt_secrets(bundle.secrets_encrypted, key=secrets_key)
    new_config, new_secrets = apply_update(
        bundle.config_schema,
        stored_config=bundle.source.config,
        stored_secrets=stored,
        config=config,
        secrets=secrets,
    )
    updated = await sources.update_settings(
        source_id,
        config=new_config,
        secrets_encrypted=encrypt_secrets(new_secrets, key=secrets_key),
    )
    status = secret_status(bundle.config_schema, new_secrets)
    return SourceSettings(updated, bundle.config_schema, status)


async def remove_source(session: AsyncSession, *, user_id: uuid.UUID, source_id: uuid.UUID) -> None:
    """Remove a source from the user's papers. Past editions are not changed.

    A soft delete: the next edition skips it, editions already made keep their
    items. The caller commits.
    """
    await SourceRepository(session, user_id=user_id).archive(source_id)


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
    wait_s: float = FETCH_WAIT_S,
) -> FetchNowResult:
    """Queue a fetch of one source for the worker and wait for it.

    The API never fetches (docs/adr/0009): the worker does, and this request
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
        run_at=dt.datetime.now(dt.UTC),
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
    (docs/adr/0061).
    """

    http_status = 422

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def check_failure(run_error: str | None) -> SourceCheckError:
    """The error for a first fetch that failed with this typed run error."""
    code = _CHECK_CODES.get(run_error or "", "unsupported_source")
    return SourceCheckError(code, f"the first fetch failed: {run_error or 'unknown'}")


async def verify_new_source(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    wait_s: float | None = None,
    allow_empty: bool = False,
    keep_when_down: bool = False,
    expected_updated_at: dt.datetime | None = None,
) -> bool:
    """Check a just-added source by fetching it once, through the worker.

    The API never fetches (docs/adr/0009), so this queues the same one-source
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
    if not await worker_is_alive(session):
        return False  # nothing would fetch it: keep it unchecked rather than wait
    if wait_s is None:
        wait_s = await verify_wait_s(session, user_id=user_id, source_id=source_id)
    result = await fetch_source_now(
        session,
        user_id=user_id,
        source_id=source_id,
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
