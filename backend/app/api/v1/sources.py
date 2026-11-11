"""Source and paper routes (docs/auth-and-api.md §4).

- `POST /v1/sources/substack` — follow a Substack in a paper.
- `POST /v1/sources/feed` — follow any RSS or Atom feed by its link.
- `GET /v1/sources/{id}/settings` — a source's config, its plugin's config
  schema, and which secrets are stored (never their values; docs/adr/0014).
- `PUT /v1/sources/{id}/settings` — replace the config; set, keep or clear
  secrets.
- `PUT /v1/sources/{id}/tags` — replace one source's channels.
- `PUT /v1/sources/tags` — add or remove one channel across many sources.
- `DELETE /v1/sources/{id}` — remove a source; editions already made are kept.
- `POST /v1/sources/{id}/fetch` — fetch one source now (no edition); waits for
  the worker and answers with the source's new status.
- `GET /v1/profiles/default` — STAND-IN for onboarding: the user's paper,
  created on first call.
- `GET /v1/profiles/{id}/sources` — the paper's sources with fetch health.

Edition and job routes belong to TASK-DK0003.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, get_settings, require_same_origin
from app.config import Settings
from app.core.auth.service import AuthenticatedUser
from app.services.paper_settings_search import (
    DraftSection,
    draft_coverage,
    lookup_sources,
    search_sources,
    search_tags,
)
from app.services.papers import get_or_create_default, list_paper_sources
from app.services.recipes import install_recipe
from app.services.source_tag_report import tag_dry_run
from app.services.sources import (
    CHANNELS_MAX,
    RESERVED_TAGS,
    FollowResult,
    LinkedSource,
    SourceSettings,
    add_configured,
    add_feed,
    add_substack,
    assign_channels,
    fetch_source_now,
    get_source_settings,
    remove_source,
    set_source_channels,
    update_source_settings,
    verify_new_source,
)

router = APIRouter(prefix="/v1", tags=["sources"], dependencies=[Depends(require_same_origin)])


class SettingsSourceChoice(BaseModel):
    id: uuid.UUID
    alias: str
    name: str
    tags: list[str]
    channels: list[str]


class SettingsSourcePage(BaseModel):
    items: list[SettingsSourceChoice]
    next_cursor: str | None


class SettingsTagPage(BaseModel):
    items: list[str]
    next_cursor: str | None


class SettingsLookupIn(BaseModel):
    aliases: list[Annotated[str, Field(max_length=256)]] = Field(max_length=100)


class SettingsLookupOut(BaseModel):
    items: list[SettingsSourceChoice]


class DraftSectionIn(BaseModel):
    key: str = Field(max_length=128)
    aliases: list[Annotated[str, Field(max_length=256)]] = Field(max_length=1000)
    tags: list[Annotated[str, Field(max_length=256)]] = Field(max_length=1000)


class DraftCoverageIn(BaseModel):
    sections: list[DraftSectionIn] = Field(max_length=24)


class SectionCoverageOut(BaseModel):
    key: str
    sources: int


class DraftCoverageOut(BaseModel):
    total: int
    routed: int
    silent: int
    sections: list[SectionCoverageOut]


# A secret is a token or password, not a document.
SECRET_MAX = 4096


class PaperOut(BaseModel):
    id: uuid.UUID
    name: str


class SourceOut(BaseModel):
    id: uuid.UUID
    alias: str
    name: str
    plugin_id: str
    # Every tag on the source, including the paper's own markers (`substack`).
    tags: list[str]
    # The channels the reader set. A section routes by these; markers are not here.
    channels: list[str]
    feed_url: str | None
    # unknown | ok | degraded | failed (docs/plugins.md §6)
    health: str
    last_run_status: str | None
    last_run_error: str | None
    # The run's own short note about the error (e.g. "http 400"). Never content
    # (docs/plugins.md §13); it is what lets the card name the evidence.
    last_run_error_detail: str | None
    last_run_at: dt.datetime | None
    # The last run that worked (ok or partial), whatever the latest run was.
    last_success_at: dt.datetime | None
    # Entries the latest run produced. 0 with a health of ok means the source read
    # fine and had nothing to give this time: a feed with no full articles, or a
    # configured plugin source on a quiet day (which the add keeps, `allow_empty`).
    # The browser words that per source; the backend states only the count.
    last_run_items: int | None


class FetchNowResponse(BaseModel):
    # False: the worker has not finished yet; the fetch carries on in the background.
    finished: bool
    source: SourceOut


class AddSubstackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    handle_or_url: str = Field(min_length=1, max_length=512)
    # Omitted: the user's default paper (created if they have none).
    profile_id: uuid.UUID | None = None
    # Omitted: the name is taken from the address. A catalog entry sends its own.
    name: str | None = Field(default=None, min_length=1, max_length=100)
    # Fetch it once before keeping it, so a link nothing can read is refused. A
    # catalog entry is known to work and skips the wait.
    verify: bool = True
    # Omitted or empty: the source starts as `substack`. Given: the reader's
    # own channels, kept beside the paper's `substack` marker.
    tags: list[str] | None = Field(default=None, max_length=CHANNELS_MAX)


class AddFeedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=1, max_length=2048)
    profile_id: uuid.UUID | None = None
    # Fetch it once before keeping it, so a link nothing can read is refused.
    verify: bool = True
    # Omitted or empty: the source starts as `feed`. Given: the reader's own
    # channels replace that default.
    tags: list[str] | None = Field(default=None, max_length=CHANNELS_MAX)


class AddPluginRequest(BaseModel):
    """A plugin source whose identity is a config document (all_events: its city)."""

    model_config = ConfigDict(extra="forbid")

    plugin_id: str = Field(min_length=1, max_length=100)
    config: dict[str, Any]
    profile_id: uuid.UUID | None = None
    # Omitted: the alias is derived from the name.
    alias: str | None = Field(default=None, min_length=1, max_length=32)
    # There is no address to take it from, so the caller names the source.
    name: str = Field(min_length=1, max_length=100)
    # Fetch it once before keeping it, so a city nothing can read is refused.
    verify: bool = True
    # Omitted or empty: the source starts under the plugin's id. Given: the
    # reader's own channels replace that default.
    tags: list[str] | None = Field(default=None, max_length=CHANNELS_MAX)


class AddRecipeRequest(BaseModel):
    """Install a saved recipe as a normal `web_recipe` source."""

    model_config = ConfigDict(extra="forbid")

    recipe_id: uuid.UUID
    profile_id: uuid.UUID | None = None
    # Omitted: the source takes the recipe's name.
    name: str | None = Field(default=None, min_length=1, max_length=100)
    verify: bool = True
    tags: list[str] | None = Field(default=None, max_length=CHANNELS_MAX)


class AddSourceResponse(BaseModel):
    """A source that was just followed, by any of the three add routes.

    One response shape for a feed, a Substack and a configured plugin source:
    they differ in what they need (`feed_url` is None for a plugin source) and
    in how they are checked, not in what the caller gets back.
    """

    source_id: uuid.UUID
    profile_id: uuid.UUID
    alias: str
    name: str
    # None for a configured plugin source: its address is not a feed.
    feed_url: str | None
    # False when the user already followed this publication (it is reused).
    created: bool
    # True when the paper already followed it and nothing changed. A removed source
    # that is followed again reuses its row (`created` is False) but is not this.
    already_following: bool
    # True when a first fetch read it fine. False when it was not checked (a catalog
    # entry, an unchanged follow) or the worker had not finished in time.
    checked: bool = False


class SecretStatus(BaseModel):
    # Whether a value is stored. The value itself is never returned.
    set: bool


class SourceSettingsOut(BaseModel):
    id: uuid.UUID
    name: str
    plugin_id: str
    # Every tag, and the reader's channels among them.
    tags: list[str]
    channels: list[str]
    # unknown | ok | degraded | failed (docs/plugins.md §6)
    health: str
    # The plugin's config.schema.json: drives the form and the JSON editor.
    config_schema: dict[str, Any]
    # The non-secret config.
    config: dict[str, Any]
    secrets: dict[str, SecretStatus]


class UpdateSettingsRequest(BaseModel):
    """`config` replaces the whole non-secret config. In `secrets`, a string
    sets a value, `null` clears it, and a name left out keeps what is stored."""

    model_config = ConfigDict(extra="forbid")

    config: dict[str, Any]
    secrets: dict[str, Annotated[str, StringConstraints(max_length=SECRET_MAX)] | None] = Field(
        default_factory=dict
    )


class SourceTagsOut(BaseModel):
    source_id: uuid.UUID
    # A channel is a tag on the source; a section routes by the same word.
    channels: list[str]


class SetTagsRequest(BaseModel):
    """A source's channels, as the reader names them. Replaces the whole list."""

    model_config = ConfigDict(extra="forbid")

    tags: list[Annotated[str, StringConstraints(max_length=200)]] = Field(default_factory=list)


class AssignTagsRequest(BaseModel):
    """One channel added and/or removed across many sources, in one request."""

    model_config = ConfigDict(extra="forbid")

    source_ids: list[uuid.UUID] = Field(min_length=1, max_length=1000)
    add: list[Annotated[str, StringConstraints(max_length=200)]] = Field(default_factory=list)
    remove: list[Annotated[str, StringConstraints(max_length=200)]] = Field(default_factory=list)


class AssignTagsResponse(BaseModel):
    # Sources whose channel list changed. A source that already had the channel
    # is unchanged and not counted.
    updated: int


def _channels(tags: list[str]) -> list[str]:
    """The reader's channels: every tag the paper did not set itself."""
    return [tag for tag in tags if tag.casefold() not in RESERVED_TAGS]


def _settings_out(settings: SourceSettings) -> SourceSettingsOut:
    source = settings.source
    return SourceSettingsOut(
        id=source.id,
        name=source.name,
        plugin_id=source.plugin_id,
        tags=source.tags,
        channels=_channels(source.tags),
        health=source.health,
        config_schema=settings.schema,
        config=source.config,
        secrets={name: SecretStatus(set=is_set) for name, is_set in settings.secrets_set.items()},
    )


def _source_out(ls: LinkedSource) -> SourceOut:
    return SourceOut(
        id=ls.source.id,
        alias=ls.alias,
        name=ls.source.name,
        plugin_id=ls.source.plugin_id,
        tags=ls.source.tags,
        channels=_channels(ls.source.tags),
        feed_url=url if isinstance(url := ls.source.config.get("url"), str) else None,
        health=ls.source.health,
        last_run_status=ls.last_run_status,
        last_run_error=ls.last_run_error,
        last_run_error_detail=ls.last_run_error_detail,
        last_run_at=ls.last_run_at,
        last_success_at=ls.last_success_at,
        last_run_items=ls.last_run_items,
    )


async def _followed(
    session: AsyncSession,
    user: AuthenticatedUser,
    result: FollowResult,
    *,
    verify: bool,
    allow_empty: bool = False,
    keep_when_down: bool = False,
) -> AddSourceResponse:
    """Commit a follow, check it with a first fetch when asked, and answer.

    A source that is already followed is left alone. One that was just added
    must read once: if the first fetch fails it is removed and the request is
    refused, so a link nothing can read is never kept (`verify_new_source`).

    `allow_empty` is for a configured plugin source: its first fetch may
    legitimately hold nothing (an events listing on a quiet day), so "no items"
    is not a refusal. A feed that holds no print-ready article still is.

    `keep_when_down` is for the same sources: a first fetch the site did not
    answer keeps the source, unchecked, to be tried again (ADR-0046).
    """
    await session.commit()
    checked = False
    if verify and not result.already_following:
        checked = await verify_new_source(
            session,
            user_id=user.id,
            source_id=result.source_id,
            allow_empty=allow_empty,
            keep_when_down=keep_when_down,
        )
    return AddSourceResponse(
        source_id=result.source_id,
        profile_id=result.profile_id,
        alias=result.alias,
        name=result.name,
        feed_url=result.feed_url,
        created=result.created,
        already_following=result.already_following,
        checked=checked,
    )


@router.post("/sources/substack", status_code=201, response_model=AddSourceResponse)
async def post_substack(
    body: AddSubstackRequest,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> AddSourceResponse:
    result = await add_substack(
        session,
        user_id=user.id,
        handle_or_url=body.handle_or_url,
        profile_id=body.profile_id,
        name=body.name,
        tags=body.tags,
    )
    return await _followed(session, user, result, verify=body.verify)


@router.post("/sources/feed", status_code=201, response_model=AddSourceResponse)
async def post_feed(
    body: AddFeedRequest,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> AddSourceResponse:
    result = await add_feed(
        session, user_id=user.id, url=body.url, profile_id=body.profile_id, tags=body.tags
    )
    return await _followed(session, user, result, verify=body.verify)


@router.post("/sources/plugin", status_code=201, response_model=AddSourceResponse)
async def post_plugin(
    body: AddPluginRequest,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> AddSourceResponse:
    """Follow a source whose identity is a config document (all_events: a city).

        The config is validated against the plugin's schema, with the same guards
        an edit has (`validate_create`): no secret in the plain config column, and
        schema defaults filled in. `verify` then checks it with one worker fetch;
        a configured plugin's first fetch may legitimately hold nothing (a quiet
    day in a city), so an empty result is not a refusal.
    """
    result = await add_configured(
        session,
        user_id=user.id,
        plugin_id=body.plugin_id,
        config=body.config,
        profile_id=body.profile_id,
        alias=body.alias,
        name=body.name,
        tags=body.tags,
    )
    return await _followed(
        session, user, result, verify=body.verify, allow_empty=True, keep_when_down=True
    )


@router.post("/sources/recipe", status_code=201, response_model=AddSourceResponse)
async def post_recipe_source(
    body: AddRecipeRequest,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> AddSourceResponse:
    """Follow a source from one of the reader's saved recipes.

    The recipe row is user-scoped: another user's recipe is a 404. The install
    goes through `add_configured`, so schema validation, tags and aliases are
    the same as any other configured plugin source.
    """
    result = await install_recipe(
        session,
        user_id=user.id,
        recipe_id=body.recipe_id,
        profile_id=body.profile_id,
        name=body.name,
        tags=body.tags,
    )
    return await _followed(session, user, result, verify=body.verify, allow_empty=True)


@router.put("/sources/{source_id}/tags", response_model=SourceTagsOut)
async def put_source_tags(
    source_id: uuid.UUID,
    body: SetTagsRequest,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> SourceTagsOut:
    """Replace one source's channels (`feed.tags` matches them).

    A channel is a reader-named tag: `Tech` and `tech` are one channel, and a
    section written either way routes to the source. Another user's source is
    404, never 403.
    """
    tags = await set_source_channels(session, user_id=user.id, source_id=source_id, tags=body.tags)
    await session.commit()
    return SourceTagsOut(source_id=source_id, channels=tags)


@router.put("/sources/tags", response_model=AssignTagsResponse)
async def put_tags_bulk(
    body: AssignTagsRequest,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> AssignTagsResponse:
    """Add or remove one channel across many sources, in one request.

    At 10,000 sources a per-source decision is unusable, so naming a channel
    once and assigning it in bulk is the scale path. All-or-nothing: one
    source the user cannot see makes the whole request 404.
    """
    updated = await assign_channels(
        session,
        user_id=user.id,
        source_ids=body.source_ids,
        add=body.add,
        remove=body.remove,
    )
    await session.commit()
    return AssignTagsResponse(updated=updated)


@router.get("/sources/{source_id}/settings", response_model=SourceSettingsOut)
async def get_settings_route(
    source_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> SourceSettingsOut:
    result = await get_source_settings(
        session,
        user_id=user.id,
        source_id=source_id,
        secrets_key=settings.secrets_key.get_secret_value(),
    )
    return _settings_out(result)


@router.put("/sources/{source_id}/settings", response_model=SourceSettingsOut)
async def put_settings_route(
    source_id: uuid.UUID,
    body: UpdateSettingsRequest,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> SourceSettingsOut:
    result = await update_source_settings(
        session,
        user_id=user.id,
        source_id=source_id,
        config=body.config,
        secrets=body.secrets,
        secrets_key=settings.secrets_key.get_secret_value(),
    )
    await session.commit()
    return _settings_out(result)


@router.delete("/sources/{source_id}", status_code=204)
async def delete_source_route(
    source_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    await remove_source(session, user_id=user.id, source_id=source_id)
    await session.commit()
    return Response(status_code=204)


@router.post("/sources/{source_id}/fetch", response_model=FetchNowResponse)
async def post_fetch_now(
    source_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> FetchNowResponse:
    result = await fetch_source_now(session, user_id=user.id, source_id=source_id)
    return FetchNowResponse(finished=result.finished, source=_source_out(result.source))


@router.get("/profiles/default", response_model=PaperOut)
async def get_default_paper(
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> PaperOut:
    profile = await get_or_create_default(session, user_id=user.id)
    await session.commit()
    return PaperOut(id=profile.id, name=profile.name)


@router.post("/profiles/{profile_id}/settings/sources/lookup", response_model=SettingsLookupOut)
async def lookup_settings_sources(
    profile_id: uuid.UUID,
    body: SettingsLookupIn,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> SettingsLookupOut:
    sources = await lookup_sources(
        session, user_id=user.id, profile_id=profile_id, aliases=body.aliases
    )
    return SettingsLookupOut(
        items=[
            SettingsSourceChoice(
                id=s.id, alias=s.alias, name=s.name, tags=s.tags, channels=_channels(s.tags)
            )
            for s in sources
        ]
    )


@router.post("/profiles/{profile_id}/settings/coverage", response_model=DraftCoverageOut)
async def get_settings_coverage(
    profile_id: uuid.UUID,
    body: DraftCoverageIn,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> DraftCoverageOut:
    coverage = await draft_coverage(
        session,
        user_id=user.id,
        profile_id=profile_id,
        sections=[DraftSection(key=s.key, aliases=s.aliases, tags=s.tags) for s in body.sections],
    )
    return DraftCoverageOut(
        total=coverage.total,
        routed=coverage.routed,
        silent=coverage.total - coverage.routed,
        sections=[
            SectionCoverageOut(key=s.key, sources=count)
            for s, count in zip(body.sections, coverage.sections, strict=True)
        ],
    )


@router.get("/profiles/{profile_id}/settings/sources", response_model=SettingsSourcePage)
async def get_settings_sources(
    profile_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    q: str = Query(default="", max_length=100),
    cursor: str | None = Query(default=None, max_length=2048),
    limit: int = Query(default=25, ge=1, le=100),
) -> SettingsSourcePage:
    try:
        page = await search_sources(
            session, user_id=user.id, profile_id=profile_id, query=q, cursor=cursor, limit=limit
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid cursor") from exc
    return SettingsSourcePage(
        items=[
            SettingsSourceChoice(
                id=s.id, alias=s.alias, name=s.name, tags=s.tags, channels=_channels(s.tags)
            )
            for s in page.items
        ],
        next_cursor=page.next_cursor,
    )


@router.get("/profiles/{profile_id}/settings/tags", response_model=SettingsTagPage)
async def get_settings_tags(
    profile_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    q: str = Query(default="", max_length=100),
    cursor: str | None = Query(default=None, max_length=2048),
    limit: int = Query(default=25, ge=1, le=100),
) -> SettingsTagPage:
    try:
        page = await search_tags(
            session, user_id=user.id, profile_id=profile_id, query=q, cursor=cursor, limit=limit
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid cursor") from exc
    return SettingsTagPage(items=page.items, next_cursor=page.next_cursor)


@router.get("/profiles/{profile_id}/sources", response_model=list[SourceOut])
async def get_paper_sources(
    profile_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[SourceOut]:
    linked = await list_paper_sources(session, user_id=user.id, profile_id=profile_id)
    return [_source_out(ls) for ls in linked]


class TagChangeOut(BaseModel):
    """One source's tags before and after a proposed default-tag change."""

    source_id: uuid.UUID
    alias: str
    before: list[str]
    after: list[str]
    converted: list[str]
    added: list[str]


class SelectionImpactOut(BaseModel):
    """One stored selector whose item set a tag change would alter."""

    section_key: str
    block_key: str | None
    gained: list[str]
    lost: list[str]
    items_before: int
    items_after: int


class ProfileTagReportOut(BaseModel):
    profile_id: uuid.UUID
    name: str
    impacts: list[SelectionImpactOut]


class TagDryRunOut(BaseModel):
    """What a default-tag change would do. Read-only: nothing is applied."""

    any_change: bool
    changes: list[TagChangeOut]
    profiles: list[ProfileTagReportOut]


@router.get("/sources/tag-dry-run", response_model=TagDryRunOut)
async def get_tag_dry_run(
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> TagDryRunOut:
    """Report the tag edits a default-tag change would make, per paper.

    ADR-0052: this runs before any backfill. It names each affected selector and
    counts the items it would take, using the composer's own matcher. It writes
    nothing, so a reader can look before anything changes.
    """
    report = await tag_dry_run(session, user_id=user.id)
    return TagDryRunOut(
        any_change=report.any_change,
        changes=[
            TagChangeOut(
                source_id=change.source_id,
                alias=change.alias,
                before=list(change.before),
                after=list(change.after),
                converted=list(change.converted),
                added=list(change.added),
            )
            for change in report.changes
        ],
        profiles=[
            ProfileTagReportOut(
                profile_id=profile.profile_id,
                name=profile.name,
                impacts=[
                    SelectionImpactOut(
                        section_key=impact.section_key,
                        block_key=impact.block_key,
                        gained=list(impact.gained),
                        lost=list(impact.lost),
                        items_before=impact.items_before,
                        items_after=impact.items_after,
                    )
                    for impact in profile.impacts
                ],
            )
            for profile in report.profiles
        ],
    )
