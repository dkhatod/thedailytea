"""Authenticated account weather preference endpoints."""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth.service import AuthenticatedUser
from app.schemas.weather_prefs import WeatherPrefsPayload, WeatherPrefsResponse
from app.services import weather_prefs as service

router = APIRouter(prefix="/v1/me", tags=["account"], dependencies=[Depends(require_same_origin)])


@router.get("/weather", response_model=WeatherPrefsResponse)
async def read_prefs(
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> WeatherPrefsResponse:
    request.state.audit_user = str(user.id)
    saved, prefs = await service.read_prefs(session, user_id=user.id)
    response.headers["Cache-Control"] = "private, no-store"
    return WeatherPrefsResponse(saved=saved, preferences=WeatherPrefsPayload.from_prefs(prefs))


@router.put("/weather", response_model=WeatherPrefsResponse)
async def save_prefs(
    payload: WeatherPrefsPayload,
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> WeatherPrefsResponse:
    request.state.audit_user = str(user.id)
    prefs = await service.save_prefs(session, user_id=user.id, prefs=payload.to_prefs())
    await session.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return WeatherPrefsResponse(saved=True, preferences=WeatherPrefsPayload.from_prefs(prefs))
