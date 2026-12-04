"""Guided onboarding's default-paper creation endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.api.v1.onboarding_shapes import (
    OnboardingPaperResponse,
    OnboardingRequest,
    OnboardingResponse,
    StarterSourceResponse,
)
from app.core.auth.service import AuthenticatedUser
from app.services.onboarding import create_first_paper, prepare_first_paper, starter_catalog

router = APIRouter(prefix="/v1", tags=["onboarding"], dependencies=[Depends(require_same_origin)])


@router.get("/onboarding/catalog", response_model=list[StarterSourceResponse])
async def get_onboarding_catalog(
    user: AuthenticatedUser = Depends(current_user),
) -> list[StarterSourceResponse]:
    """The starter catalog: suggestions for the add field, not a requirement.

    Static (a curated list, no database), so it answers even before the worker
    has written the plugin catalog. The loaded plugins are `GET /v1/plugins`.
    """
    return [
        StarterSourceResponse(
            alias=source.alias,
            name=source.name,
            genre=source.genre,
            description=source.description,
            feed_url=source.feed_url,
            plugin_id=source.plugin_id,
            config=source.config,
        )
        for source in starter_catalog()
    ]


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
    selection = (
        (set(body.selection.shown), set(body.selection.selected)) if body.selection else None
    )
    result = await create_first_paper(session, user_id=user.id, selection=selection)
    await session.commit()
    if not result.created:
        response.status_code = 200
    return OnboardingResponse(profile_id=result.profile_id, job_id=result.job_id)
