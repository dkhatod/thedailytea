"""Account routes (docs/auth-and-api.md §1): signup, login and logout."""

from __future__ import annotations

from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    SESSION_COOKIE,
    client_address,
    get_session,
    get_settings,
    require_same_origin,
)
from app.config import Settings
from app.core.auth.sessions import ABSOLUTE_TTL
from app.schemas.auth import LoginRequest, LoginResponse, SignupRequest, SignupResponse
from app.services.login import login, logout
from app.services.login_throttle import count_login_attempt
from app.services.signup import signup
from app.services.throttle import check_signup_rate

router = APIRouter(prefix="/v1", tags=["auth"], dependencies=[Depends(require_same_origin)])
NO_STORE = {"Cache-Control": "private, no-store"}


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
    response.delete_cookie(
        SESSION_COOKIE,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post("/signup", status_code=201, response_model=SignupResponse)
async def post_signup(
    request: Request,
    body: SignupRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> SignupResponse:
    if settings.auth_throttles_on:
        await check_signup_rate(
            session, client=client_address(request), limit=settings.signup_attempts_per_hour
        )
        await session.commit()

    result = await signup(
        session,
        settings,
        username=body.username,
        password=body.password.get_secret_value(),
        timezone=body.timezone,
    )
    await session.commit()

    set_session_cookie(response, settings, result.raw_token)
    response.headers.update(NO_STORE)
    response.headers["Location"] = "/v1/account"
    user = result.user
    return SignupResponse(
        id=user.id,
        username=user.username,
        timezone=user.timezone,
        role=user.role,
        onboarded=False,
    )


@router.post("/login", response_model=LoginResponse)
async def post_login(
    request: Request,
    body: LoginRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    previous: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> LoginResponse:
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
    response.headers.update(NO_STORE)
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
    await logout(session, token=token)
    await session.commit()
    response = Response(status_code=204, headers=NO_STORE)
    clear_session_cookie(response, settings)
    return response
