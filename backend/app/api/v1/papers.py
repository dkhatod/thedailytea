"""Paper routes: create, list, default and one owned paper (docs/auth-and-api.md)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.clock import NowDep
from app.api.deps import current_user, get_session, get_settings, require_same_origin
from app.config import Settings
from app.core.auth.service import AuthenticatedUser
from app.schemas.paper import PaperCreate, PaperOut
from app.services.paper_view import paper_out
from app.services.papers import (
    create_paper,
    get_or_create_default,
    get_paper,
    list_papers,
)

router = APIRouter(dependencies=[Depends(require_same_origin)])


@router.post("/profiles", response_model=PaperOut, status_code=201)
async def post_paper(
    body: PaperCreate,
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> PaperOut:
    """Create another paper for this reader (slice D3; frontend wiring later)."""
    profile = await create_paper(
        session,
        user_id=user.id,
        name=body.name,
        max_papers=settings.max_profiles_per_user,
        now=now,
    )
    await session.commit()
    return paper_out(profile, now=now)


@router.get("/profiles", response_model=list[PaperOut])
async def list_user_papers(
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[PaperOut]:
    papers = await list_papers(session, user_id=user.id)
    return [paper_out(p, now=now) for p in papers]


@router.get("/profiles/default", response_model=PaperOut)
async def get_default_paper(
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> PaperOut:
    profile = await get_or_create_default(session, user_id=user.id, now=now)
    await session.commit()
    return paper_out(profile, now=now)


@router.get("/profiles/{profile_id}", response_model=PaperOut)
async def get_owned_paper(
    profile_id: uuid.UUID,
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> PaperOut:
    profile = await get_paper(session, user_id=user.id, profile_id=profile_id)
    return paper_out(profile, now=now)
