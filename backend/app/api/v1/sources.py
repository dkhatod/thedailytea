"""Source and paper routes (docs/auth-and-api.md §4).

- `POST /v1/sources/substack` — follow a Substack in a paper.
- `GET /v1/sources/{id}/settings` — a source's config, its plugin's config
  schema, and which secrets are stored (never their values; docs/adr/0014).
- `PUT /v1/sources/{id}/settings` — replace the config; set, keep or clear
  secrets.
- `GET /v1/profiles/default` — STAND-IN for onboarding: the user's paper,
  created on first call.
- `GET /v1/profiles/{id}/sources` — the paper's sources with fetch health.

Edition and job routes belong to TASK-DK0003.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, get_settings, require_same_origin
from app.config import Settings
from app.core.auth.service import AuthenticatedUser
from app.services.papers import get_or_create_default, list_paper_sources
from app.services.sources import (
    SourceSettings,
    add_substack,
    get_source_settings,
    update_source_settings,
)

router = APIRouter(prefix="/v1", tags=["sources"], dependencies=[Depends(require_same_origin)])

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
    feed_url: str | None
    # unknown | ok | degraded | failed (docs/plugins.md §6)
    health: str
    last_run_status: str | None
    last_run_error: str | None
    last_run_at: dt.datetime | None


class AddSubstackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    handle_or_url: str = Field(min_length=1, max_length=512)
    # Omitted: the user's default paper (created if they have none).
    profile_id: uuid.UUID | None = None


class AddSubstackResponse(BaseModel):
    source_id: uuid.UUID
    profile_id: uuid.UUID
    alias: str
    name: str
    feed_url: str
    # False when the user already followed this publication (it is reused).
    created: bool


class SecretStatus(BaseModel):
    # Whether a value is stored. The value itself is never returned.
    set: bool


class SourceSettingsOut(BaseModel):
    id: uuid.UUID
    name: str
    plugin_id: str
    # About the source, shown read-only beside its settings.
    tags: list[str]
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


def _settings_out(settings: SourceSettings) -> SourceSettingsOut:
    source = settings.source
    return SourceSettingsOut(
        id=source.id,
        name=source.name,
        plugin_id=source.plugin_id,
        tags=source.tags,
        health=source.health,
        config_schema=settings.schema,
        config=source.config,
        secrets={name: SecretStatus(set=is_set) for name, is_set in settings.secrets_set.items()},
    )


@router.post("/sources/substack", status_code=201, response_model=AddSubstackResponse)
async def post_substack(
    body: AddSubstackRequest,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> AddSubstackResponse:
    result = await add_substack(
        session, user_id=user.id, handle_or_url=body.handle_or_url, profile_id=body.profile_id
    )
    await session.commit()
    return AddSubstackResponse(
        source_id=result.source_id,
        profile_id=result.profile_id,
        alias=result.alias,
        name=result.name,
        feed_url=result.feed_url,
        created=result.created,
    )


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


@router.get("/profiles/default", response_model=PaperOut)
async def get_default_paper(
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> PaperOut:
    profile = await get_or_create_default(session, user_id=user.id)
    await session.commit()
    return PaperOut(id=profile.id, name=profile.name)


@router.get("/profiles/{profile_id}/sources", response_model=list[SourceOut])
async def get_paper_sources(
    profile_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[SourceOut]:
    linked = await list_paper_sources(session, user_id=user.id, profile_id=profile_id)
    return [
        SourceOut(
            id=ls.source.id,
            alias=ls.alias,
            name=ls.source.name,
            plugin_id=ls.source.plugin_id,
            feed_url=url if isinstance(url := ls.source.config.get("url"), str) else None,
            health=ls.source.health,
            last_run_status=ls.last_run_status,
            last_run_error=ls.last_run_error,
            last_run_at=ls.last_run_at,
        )
        for ls in linked
    ]
