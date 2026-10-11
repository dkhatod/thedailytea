"""Account routes (docs/auth-and-api.md §4). Signup only for now."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, get_settings
from app.config import Settings
from app.core.auth.sessions import ABSOLUTE_TTL
from app.services.signup import signup

router = APIRouter(prefix="/v1", tags=["auth"])

SESSION_COOKIE = "tdt_session"


class SignupRequest(BaseModel):
    # `forbid`: a client that sends `role` (or anything else unknown) gets 422.
    model_config = ConfigDict(extra="forbid")

    username: str = Field(max_length=64)
    password: SecretStr
    email: str | None = Field(default=None, max_length=320)
    timezone: str | None = Field(default=None, max_length=64)


class SignupResponse(BaseModel):
    id: uuid.UUID
    username: str
    email: str | None
    timezone: str
    role: str


@router.post("/signup", status_code=201, response_model=SignupResponse)
async def post_signup(
    body: SignupRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> SignupResponse:
    result = await signup(
        session,
        settings,
        username=body.username,
        password=body.password.get_secret_value(),
        email=body.email,
        timezone=body.timezone,
    )
    await session.commit()

    # The raw token goes only in the cookie, never in the body. It is an opaque
    # key; the server keeps just its digest (§1).
    response.set_cookie(
        SESSION_COOKIE,
        result.raw_token,
        max_age=int(ABSOLUTE_TTL.total_seconds()),
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    user = result.user
    return SignupResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        timezone=user.timezone,
        role=user.role,
    )
