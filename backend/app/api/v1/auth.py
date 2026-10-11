"""Account routes (docs/auth-and-api.md §4): signup, login and logout."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Cookie, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import client_address, get_session, get_settings, require_same_origin
from app.config import Settings
from app.core.auth.sessions import ABSOLUTE_TTL
from app.services.login import count_login_attempt, login, logout
from app.services.signup import signup
from app.services.throttle import check_signup_rate

router = APIRouter(prefix="/v1", tags=["auth"], dependencies=[Depends(require_same_origin)])

SESSION_COOKIE = "tdt_session"


def set_session_cookie(response: Response, settings: Settings, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(ABSOLUTE_TTL.total_seconds()),
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    # Same attributes as `set_session_cookie`, or the browser keeps the cookie.
    response.delete_cookie(
        SESSION_COOKIE,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


class SignupRequest(BaseModel):
    # `forbid`: a client that sends `role` (or anything else unknown) gets 422.
    model_config = ConfigDict(extra="forbid")

    username: str = Field(max_length=64)
    password: SecretStr
    email: str | None = Field(default=None, max_length=320)
    timezone: str | None = Field(default=None, max_length=64)


class SignupResponse(BaseModel):
    # No `email`: a duplicate email is dropped silently, and echoing the stored
    # value would reveal it. The address is editable later through `PATCH /me`.
    id: uuid.UUID
    username: str
    timezone: str
    role: str
    # A new account has not finished onboarding (US-5). The web app sends the
    # user to /onboarding while this is false.
    onboarded: bool


@router.post("/signup", status_code=201, response_model=SignupResponse)
async def post_signup(
    request: Request,
    body: SignupRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> SignupResponse:
    # Count the attempt first and commit it, so a failed signup still counts.
    await check_signup_rate(
        session, client=client_address(request), limit=settings.signup_attempts_per_hour
    )
    await session.commit()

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
    set_session_cookie(response, settings, result.raw_token)
    user = result.user
    return SignupResponse(
        id=user.id,
        username=user.username,
        timezone=user.timezone,
        role=user.role,
        onboarded=False,
    )


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Not length-checked beyond a cap: a bad value is a 401, like a wrong one.
    username: str = Field(max_length=64)
    password: SecretStr = Field(max_length=1024)


class LoginResponse(BaseModel):
    id: uuid.UUID
    username: str
    timezone: str
    role: str
    # False sends the user to /onboarding (US-5), also on a later login.
    onboarded: bool


@router.post("/login", response_model=LoginResponse)
async def post_login(
    request: Request,
    body: LoginRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    previous: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> LoginResponse:
    # Count the attempt first and commit it, so a failed login still counts.
    await count_login_attempt(
        session, settings, client=client_address(request), username=body.username
    )
    await session.commit()

    result = await login(
        session,
        username=body.username,
        password=body.password.get_secret_value(),
        previous_token=previous,
    )
    await session.commit()

    set_session_cookie(response, settings, result.raw_token)
    account = result.account
    return LoginResponse(
        id=account.id,
        username=account.username,
        timezone=account.timezone,
        role=account.role,
        onboarded=account.onboarded,
    )


@router.post("/logout", status_code=204)
async def post_logout(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    token: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> Response:
    # Idempotent: no cookie, an unknown token or an expired one all give 204.
    # No `verify_session`, so an expired session can still be revoked and
    # logout never slides the expiry.
    await logout(session, token=token)
    await session.commit()
    response = Response(status_code=204)
    clear_session_cookie(response, settings)
    return response
