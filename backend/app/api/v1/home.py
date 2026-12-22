"""The one server Home observation route: latest, counts and status at one instant."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.clock import NowDep
from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.schemas.home import HomeObservationResponse
from app.services.home_observation import home_observation

router = APIRouter(dependencies=[Depends(require_same_origin)])


@router.get("/profiles/{profile_id}/home", response_model=HomeObservationResponse)
async def get_home(
    profile_id: uuid.UUID,
    response: Response,
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> HomeObservationResponse:
    observation = await home_observation(session, user_id=user.id, profile_id=profile_id, now=now)
    response.headers["Cache-Control"] = "private, no-store"
    return observation
