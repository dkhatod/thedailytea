"""Authenticated account appearance preference endpoints."""

import hashlib
import hmac
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import SESSION_COOKIE, get_session, require_same_origin, require_user
from app.api.errors import problem
from app.core.auth.service import AuthenticatedUser
from app.schemas.appearance_prefs import AppearancePrefsPayload, AppearancePrefsResponse
from app.services import appearance_prefs as service

router = APIRouter(prefix="/v1/me", tags=["account"], dependencies=[Depends(require_same_origin)])


def _write_token(request: Request) -> str:
    # require_user has already verified this same request cookie.
    cookie = request.cookies[SESSION_COOKIE]
    key = request.app.state.settings.secrets_key.get_secret_value().encode("utf-8")
    return hmac.new(
        key, b"appearance-write-v1\0" + cookie.encode("utf-8"), hashlib.sha256
    ).hexdigest()


@router.get("/appearance", response_model=AppearancePrefsResponse)
async def read_prefs(
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> AppearancePrefsResponse:
    request.state.audit_user = str(user.id)
    saved, prefs = await service.read_prefs(session, user_id=user.id)
    response.headers["Cache-Control"] = "private, no-store"
    return AppearancePrefsResponse(
        user_id=user.id,
        write_token=_write_token(request),
        saved=saved,
        preferences=AppearancePrefsPayload(time_preference=prefs.time_preference),
    )


@router.put(
    "/appearance",
    response_model=AppearancePrefsResponse,
    responses={
        409: {"description": "Missing or invalid appearance session token"},
        412: {"description": "An appearance preference already exists"},
    },
    openapi_extra={
        "parameters": [
            {
                "name": "X-Appearance-Token",
                "in": "header",
                "required": True,
                "schema": {"type": "string"},
                "description": "Write token returned by an appearance GET for this session.",
            }
        ]
    },
)
async def save_prefs(
    payload: AppearancePrefsPayload,
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
    if_none_match: Annotated[Literal["*"] | None, Header()] = None,
) -> AppearancePrefsResponse | JSONResponse:
    request.state.audit_user = str(user.id)
    expected_token = _write_token(request)
    supplied_token = request.headers.get("X-Appearance-Token", "")
    if not supplied_token.isascii() or not hmac.compare_digest(supplied_token, expected_token):
        return problem(
            409,
            "appearance_session_mismatch",
            "The appearance write token is missing or invalid",
            headers={"Cache-Control": "private, no-store"},
        )
    prefs = payload.to_prefs()
    if if_none_match == "*":
        created = await service.create_prefs_if_absent(session, user_id=user.id, prefs=prefs)
        if not created:
            return problem(
                412,
                "appearance_already_saved",
                "An appearance preference already exists",
                headers={"Cache-Control": "private, no-store"},
            )
    else:
        prefs = await service.save_prefs(session, user_id=user.id, prefs=prefs)
    await session.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return AppearancePrefsResponse(
        user_id=user.id,
        write_token=expected_token,
        saved=True,
        preferences=AppearancePrefsPayload(time_preference=prefs.time_preference),
    )
