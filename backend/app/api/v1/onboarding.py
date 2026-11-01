"""Guided onboarding's default-paper creation endpoint."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.services.onboarding import create_first_paper, prepare_first_paper, starter_catalog

router = APIRouter(prefix="/v1", tags=["onboarding"], dependencies=[Depends(require_same_origin)])


class OnboardingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skip_setup: Literal[True]


class OnboardingResponse(BaseModel):
    profile_id: uuid.UUID
    job_id: int


class StarterSourceResponse(BaseModel):
    alias: str
    name: str
    genre: str
    description: str
    feed_url: str


class PluginResponse(BaseModel):
    """A plugin from the catalog: the add flow opens its setup card on one."""

    id: str
    name: str
    version: str
    config_schema: dict


@router.get("/onboarding/catalog", response_model=list[StarterSourceResponse])
async def get_onboarding_catalog(
    user: AuthenticatedUser = Depends(current_user),
) -> list[StarterSourceResponse]:
    return [
        StarterSourceResponse(
            alias=source.alias,
            name=source.name,
            genre=source.genre,
            description=source.description,
            feed_url=source.feed_url,
        )
        for source in starter_catalog()
    ]

@router.get("/onboarding/plugins", response_model=list[PluginResponse])
async def get_onboarding_plugins(
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[PluginResponse]:
    from app.services.plugins import loaded_plugins

    # The catalog the worker writes is the only plugin list; an empty catalog
    # is a startup state, not an error.
    return [
        PluginResponse(
            id=plugin["id"],
            name=plugin["name"],
            version=plugin["version"],
            config_schema=plugin["config_schema"],
        )
        for plugin in await loaded_plugins(session)
    ]


class OnboardingPaperResponse(BaseModel):
    profile_id: uuid.UUID
    name: str


@router.get("/onboarding/paper", response_model=OnboardingPaperResponse)
async def get_onboarding_paper(
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> OnboardingPaperResponse:
    """The paper setup works on, with the starter sources already followed.

    Idempotent: the first call creates it, later calls return the same paper
    and never re-add a source the user removed. It builds no edition; that is
    `POST /v1/onboarding`. (A GET that writes, like `GET /v1/profiles/default`.)
    """
    profile = await prepare_first_paper(session, user_id=user.id)
    await session.commit()
    return OnboardingPaperResponse(profile_id=profile.id, name=profile.name)


@router.post(
    "/onboarding",
    response_model=OnboardingResponse,
    status_code=202,
    responses={200: {"model": OnboardingResponse}},
)
async def post_onboarding(
    body: OnboardingRequest,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> OnboardingResponse:
    result = await create_first_paper(session, user_id=user.id)
    await session.commit()
    if not result.created:
        response.status_code = 200
    return OnboardingResponse(profile_id=result.profile_id, job_id=result.job_id)
