"""Authenticated account weather preference endpoints."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import pref_conditions as pc
from app.api.deps import current_user, get_session, get_settings, require_same_origin
from app.config import Settings
from app.core.auth.service import AuthenticatedUser
from app.core.pref_errors import PreconditionFailedError
from app.schemas.weather_prefs import WeatherPrefsPayload, WeatherPrefsResponse
from app.services import weather_prefs as service

router = APIRouter(
    prefix="/v1/account", tags=["account"], dependencies=[Depends(require_same_origin)]
)
DOMAIN = "weather-write-v1"


@router.get("/weather", response_model=WeatherPrefsResponse)
async def read_prefs(
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> WeatherPrefsResponse:
    saved, prefs = await service.read_prefs(session, user_id=user.id)
    payload = WeatherPrefsPayload.from_prefs(prefs)
    pc.write_headers(response, request, settings, DOMAIN, user.id, saved, payload)
    return WeatherPrefsResponse(user_id=user.id, saved=saved, preferences=payload)


@router.put("/weather", response_model=WeatherPrefsResponse, responses=pc.PREF_ERRORS)
async def save_prefs(
    payload: WeatherPrefsPayload,
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    if_match: Annotated[str | None, Header()] = None,
    if_none_match: Annotated[Literal["*"] | None, Header()] = None,
) -> WeatherPrefsResponse:
    mode = pc.write_mode(if_match, if_none_match)
    saved, current = await service.read_prefs(session, user_id=user.id, lock=True)
    current_etag = pc.existing_etag(
        request, settings, DOMAIN, user.id, saved, current, WeatherPrefsPayload.from_prefs
    )
    prefs = payload.to_prefs()
    if mode == "create":
        created = not saved and await service.create_prefs_if_absent(
            session, user_id=user.id, prefs=prefs
        )
        if not created:
            raise PreconditionFailedError()
    else:
        pc.require_if_match(if_match, current_etag)
        prefs = await service.save_prefs(session, user_id=user.id, prefs=prefs)
    await session.commit()
    result = WeatherPrefsPayload.from_prefs(prefs)
    pc.write_headers(response, request, settings, DOMAIN, user.id, True, result)
    return WeatherPrefsResponse(user_id=user.id, saved=True, preferences=result)
