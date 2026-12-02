"""Authenticated account weather preference endpoints."""

import hmac

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.api.errors import problem
from app.api.session_token import session_write_token
from app.core.auth.service import AuthenticatedUser
from app.schemas.weather_prefs import WeatherPrefsPayload, WeatherPrefsResponse
from app.services import weather_prefs as service

router = APIRouter(prefix="/v1/me", tags=["account"], dependencies=[Depends(require_same_origin)])


@router.get("/weather", response_model=WeatherPrefsResponse)
async def read_prefs(
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> WeatherPrefsResponse:
    request.state.audit_user = str(user.id)
    saved, prefs = await service.read_prefs(session, user_id=user.id)
    response.headers["Cache-Control"] = "private, no-store"
    return WeatherPrefsResponse(
        user_id=user.id,
        write_token=session_write_token(request, b"weather-write-v1"),
        saved=saved,
        preferences=WeatherPrefsPayload.from_prefs(prefs),
    )


@router.put(
    "/weather",
    response_model=WeatherPrefsResponse,
    responses={409: {"description": "Missing or invalid weather session token"}},
    openapi_extra={
        "parameters": [
            {
                "name": "X-Weather-Token",
                "in": "header",
                "required": True,
                "schema": {"type": "string"},
                "description": "Write token returned by a weather GET for this session.",
            }
        ]
    },
)
async def save_prefs(
    payload: WeatherPrefsPayload,
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> WeatherPrefsResponse | JSONResponse:
    request.state.audit_user = str(user.id)
    expected_token = session_write_token(request, b"weather-write-v1")
    supplied_token = request.headers.get("X-Weather-Token", "")
    if not supplied_token.isascii() or not hmac.compare_digest(supplied_token, expected_token):
        return problem(
            409,
            "weather_session_mismatch",
            "The weather write token is missing or invalid",
            headers={"Cache-Control": "private, no-store"},
        )
    prefs = await service.save_prefs(session, user_id=user.id, prefs=payload.to_prefs())
    await session.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return WeatherPrefsResponse(
        user_id=user.id,
        write_token=expected_token,
        saved=True,
        preferences=WeatherPrefsPayload.from_prefs(prefs),
    )
