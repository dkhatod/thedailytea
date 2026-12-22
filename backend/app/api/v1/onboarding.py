"""Guided onboarding routes: suggestions, paper prep and first edition."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.clock import NowDep
from app.api.deps import current_user, get_session, require_same_origin
from app.api.v1.onboarding_catalog import router as catalog_router
from app.api.v1.onboarding_shapes import (
    OnboardingPaperResponse,
    OnboardingRequest,
    OnboardingResponse,
)
from app.core.auth.service import AuthenticatedUser
from app.services.onboarding import create_first_paper, prepare_first_paper

router = APIRouter(prefix="/v1", tags=["onboarding"], dependencies=[Depends(require_same_origin)])
router.include_router(catalog_router)


@router.get("/onboarding/paper", response_model=OnboardingPaperResponse)
async def get_onboarding_paper(
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> OnboardingPaperResponse:
    """The paper setup works on, with the starter sources already followed.

    Idempotent: the first call creates it, later calls return the same paper
    and never re-add a source the user removed. It builds no edition; that is
    `POST /v1/onboarding`. (A GET that writes, like `GET /v1/profiles/default`.)
    """
    profile = await prepare_first_paper(session, user_id=user.id, now=now)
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
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> OnboardingResponse:
    selection = (
        (set(body.selection.shown), set(body.selection.selected)) if body.selection else None
    )
    result = await create_first_paper(session, user_id=user.id, selection=selection, now=now)
    await session.commit()
    if not result.created:
        response.status_code = 200
    return OnboardingResponse(profile_id=result.profile_id, job_id=result.job_id)
