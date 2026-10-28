"""Authenticated account notebook appearance endpoints (ADR-0026)."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth.service import AuthenticatedUser
from app.schemas.notebook_prefs import NotebookPrefsPayload, NotebookPrefsResponse
from app.services import notebook_prefs as service

router = APIRouter(
    prefix="/v1/notebook", tags=["notebook"], dependencies=[Depends(require_same_origin)]
)


@router.get("/prefs", response_model=NotebookPrefsResponse)
async def read_prefs(
    request: Request,
    user: AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> NotebookPrefsResponse:
    request.state.audit_user = str(user.id)
    saved, prefs = await service.read_prefs(session, user_id=user.id)
    return NotebookPrefsResponse(
        user_id=user.id, saved=saved, preferences=NotebookPrefsPayload.from_prefs(prefs)
    )


@router.put("/prefs", response_model=NotebookPrefsResponse)
async def save_prefs(
    payload: NotebookPrefsPayload,
    request: Request,
    only_if_unset: bool = False,
    user: AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> NotebookPrefsResponse:
    request.state.audit_user = str(user.id)
    prefs = await service.save_prefs(
        session, user_id=user.id, prefs=payload.to_prefs(), only_if_unset=only_if_unset
    )
    await session.commit()
    return NotebookPrefsResponse(
        user_id=user.id, saved=True, preferences=NotebookPrefsPayload.from_prefs(prefs)
    )
