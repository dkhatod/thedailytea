"""Authenticated account notebook appearance endpoints (ADR-0026)."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import pref_conditions as pc
from app.api.deps import get_session, get_settings, require_same_origin, require_user
from app.config import Settings
from app.core.auth.service import AuthenticatedUser
from app.core.pref_errors import PreconditionFailedError
from app.schemas.notebook_prefs import NotebookPrefsPayload, NotebookPrefsResponse
from app.services import notebook_prefs as service

router = APIRouter(
    prefix="/v1/notebook", tags=["notebook"], dependencies=[Depends(require_same_origin)]
)
DOMAIN = "notebook-write-v1"


@router.get("/prefs", response_model=NotebookPrefsResponse)
async def read_prefs(
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> NotebookPrefsResponse:
    saved, prefs = await service.read_prefs(session, user_id=user.id)
    payload = NotebookPrefsPayload.from_prefs(prefs)
    pc.write_headers(response, request, settings, DOMAIN, user.id, saved, payload)
    return NotebookPrefsResponse(user_id=user.id, saved=saved, preferences=payload)


@router.put("/prefs", response_model=NotebookPrefsResponse, responses=pc.PREF_ERRORS)
async def save_prefs(
    payload: NotebookPrefsPayload,
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    if_match: Annotated[str | None, Header()] = None,
    if_none_match: Annotated[Literal["*"] | None, Header()] = None,
) -> NotebookPrefsResponse:
    mode = pc.write_mode(if_match, if_none_match)
    saved, current = await service.read_prefs(session, user_id=user.id, lock=True)
    current_etag = pc.existing_etag(
        request, settings, DOMAIN, user.id, saved, current, NotebookPrefsPayload.from_prefs
    )
    prefs = payload.to_prefs()
    if mode == "create":
        if saved or not await service.create_prefs_if_absent(session, user_id=user.id, prefs=prefs):
            raise PreconditionFailedError()
    else:
        pc.require_if_match(if_match, current_etag)
        prefs = await service.save_prefs(session, user_id=user.id, prefs=prefs)
    await session.commit()
    result = NotebookPrefsPayload.from_prefs(prefs)
    pc.write_headers(response, request, settings, DOMAIN, user.id, True, result)
    return NotebookPrefsResponse(user_id=user.id, saved=True, preferences=result)
