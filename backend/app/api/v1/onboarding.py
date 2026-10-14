"""Guided onboarding's default-paper creation endpoint."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.services.onboarding import create_first_paper, starter_catalog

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
    feed_url: str


@router.get("/onboarding/catalog", response_model=list[StarterSourceResponse])
async def get_onboarding_catalog(
    user: AuthenticatedUser = Depends(current_user),
) -> list[StarterSourceResponse]:
    return [
        StarterSourceResponse(
            alias=source.alias,
            name=source.name,
            genre=source.genre,
            feed_url=source.feed_url,
        )
        for source in starter_catalog()
    ]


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
