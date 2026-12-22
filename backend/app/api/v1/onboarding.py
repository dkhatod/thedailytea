"""Guided onboarding routes: explicit paper ensure and first edition."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.clock import NowDep
from app.api.deps import current_user, get_session, require_same_origin
from app.api.v1.onboarding_shapes import (
    OnboardingPaperResponse,
    OnboardingRequest,
    OnboardingResponse,
)
from app.api.v1.source_catalog import router as source_catalog_router
from app.core.auth.service import AuthenticatedUser
from app.services.onboarding import create_first_paper
from app.services.onboarding_prepare import ensure_first_paper

router = APIRouter(prefix="/v1", tags=["onboarding"], dependencies=[Depends(require_same_origin)])
router.include_router(source_catalog_router)


@router.put("/onboarding/paper", response_model=OnboardingPaperResponse)
async def put_onboarding_paper(
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> OnboardingPaperResponse:
    """Explicit idempotent ensure of the first paper; never touches sources."""
    profile = await ensure_first_paper(session, user_id=user.id, now=now)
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
    """Build the first edition from the sources already linked to the paper."""
    _ = body
    result = await create_first_paper(session, user_id=user.id, now=now)
    await session.commit()
    if not result.created:
        response.status_code = 200
    return OnboardingResponse(profile_id=result.profile_id, job_id=result.job_id)
