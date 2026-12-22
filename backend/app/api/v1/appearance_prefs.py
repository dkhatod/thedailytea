"""Authenticated account appearance preference endpoints."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import pref_conditions as pc
from app.api.deps import current_user, get_session, get_settings, require_same_origin
from app.config import Settings
from app.core.auth.service import AuthenticatedUser
from app.core.pref_errors import PreconditionFailedError
from app.schemas.appearance_prefs import AppearancePrefsPayload, AppearancePrefsResponse
from app.services import appearance_prefs as service

router = APIRouter(
    prefix="/v1/account", tags=["account"], dependencies=[Depends(require_same_origin)]
)
DOMAIN = "appearance-write-v1"
Payload = AppearancePrefsPayload


def _payload(prefs) -> Payload:
    return Payload(time_preference=prefs.time_preference)


@router.get("/appearance", response_model=AppearancePrefsResponse)
async def read_prefs(
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> AppearancePrefsResponse:
    saved, prefs = await service.read_prefs(session, user_id=user.id)
    payload = _payload(prefs)
    pc.write_headers(response, request, settings, DOMAIN, user.id, saved, payload)
    return AppearancePrefsResponse(user_id=user.id, saved=saved, preferences=payload)


@router.put("/appearance", response_model=AppearancePrefsResponse, responses=pc.PREF_ERRORS)
async def save_prefs(
    payload: AppearancePrefsPayload,
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    if_match: Annotated[str | None, Header()] = None,
    if_none_match: Annotated[Literal["*"] | None, Header()] = None,
) -> AppearancePrefsResponse:
    mode = pc.write_mode(if_match, if_none_match)
    saved, current = await service.read_prefs(session, user_id=user.id, lock=True)
    current_etag = pc.existing_etag(request, settings, DOMAIN, user.id, saved, current, _payload)
    prefs = payload.to_prefs()
    if mode == "create":
        if saved or not await service.create_prefs_if_absent(session, user_id=user.id, prefs=prefs):
            raise PreconditionFailedError()
    else:
        pc.require_if_match(if_match, current_etag)
        prefs = await service.save_prefs(session, user_id=user.id, prefs=prefs)
    await session.commit()
    result = _payload(prefs)
    pc.write_headers(response, request, settings, DOMAIN, user.id, True, result)
    return AppearancePrefsResponse(user_id=user.id, saved=True, preferences=result)
