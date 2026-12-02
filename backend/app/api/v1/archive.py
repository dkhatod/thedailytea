"""Account-wide archive discovery."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.schemas.archive import ArchiveEditions, ArchiveMonths, ArchivePapers
from app.services.archive_discovery import list_editions, list_months, list_papers

router = APIRouter(
    prefix="/v1/archive", tags=["archive"], dependencies=[Depends(require_same_origin)]
)


@router.get("/papers", response_model=ArchivePapers)
async def papers(
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> ArchivePapers:
    return ArchivePapers(items=await list_papers(session, user_id=user.id))


@router.get("/editions", response_model=ArchiveEditions)
async def editions(
    start: date | None = None,
    end: date | None = None,
    paper_id: uuid.UUID | None = None,
    q: str | None = None,
    cursor: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> ArchiveEditions:
    result = await list_editions(
        session,
        user_id=user.id,
        start=start,
        end=end,
        paper=paper_id,
        q=q,
        cursor=cursor,
        limit=limit,
    )
    return ArchiveEditions(**result)


@router.get("/months", response_model=ArchiveMonths)
async def months(
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> ArchiveMonths:
    return ArchiveMonths(**(await list_months(session, user_id=user.id)))
