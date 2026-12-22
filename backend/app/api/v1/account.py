"""Authenticated account settings; profiles remain newspapers."""

from __future__ import annotations

from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.clock import NowDep
from app.api.deps import (
    SESSION_COOKIE,
    client_address,
    current_user,
    get_session,
    get_settings,
    require_same_origin,
)
from app.config import Settings
from app.core.auth.service import AuthenticatedUser
from app.schemas.account import AccountResponse, AccountUpdate, PasswordChange
from app.services import account, avatars
from app.services.login import count_login_attempt

router = APIRouter(prefix="/v1/me", tags=["account"], dependencies=[Depends(require_same_origin)])


async def account_view(session: AsyncSession, settings: Settings, user: AuthenticatedUser):
    values = await account.get_account(session, user_id=user.id)
    present = await run_in_threadpool(avatars.avatar_path(settings.avatars_dir, user.id).is_file)
    return AccountResponse(**values, avatar_url="/v1/me/avatar" if present else None)


@router.get("", response_model=AccountResponse)
async def get_me(
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> AccountResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return await account_view(session, settings, user)


@router.patch("", response_model=AccountResponse)
async def patch_me(
    body: AccountUpdate,
    response: Response,
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> AccountResponse:
    await account.update_account(
        session,
        user_id=user.id,
        values=body.model_dump(exclude_unset=True),
        now=now,
    )
    await session.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return await account_view(session, settings, user)


@router.get("/avatar", responses={200: {"content": {"image/png": {}}}}, response_class=Response)
async def get_avatar(
    user: AuthenticatedUser = Depends(current_user),
    settings: Settings = Depends(get_settings),
) -> Response:
    data = await run_in_threadpool(avatars.read_avatar, settings.avatars_dir, user.id)
    return Response(
        data,
        media_type="image/png",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )


@router.put(
    "/avatar",
    status_code=204,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "image/png": {
                    "schema": {"type": "string", "format": "binary"},
                }
            },
        },
    },
)
async def put_avatar(
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
    settings: Settings = Depends(get_settings),
) -> Response:
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "image/png":
        raise avatars.InvalidAvatarError("Content-Type must be image/png")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > settings.max_avatar_bytes:
            raise avatars.AvatarTooLargeError("avatar exceeds the upload limit")
        data.extend(chunk)
    await run_in_threadpool(avatars.store_avatar, settings.avatars_dir, user.id, bytes(data))
    return Response(status_code=204, headers={"Cache-Control": "private, no-store"})


@router.delete("/avatar", status_code=204)
async def delete_avatar(
    user: AuthenticatedUser = Depends(current_user),
    settings: Settings = Depends(get_settings),
) -> Response:
    await run_in_threadpool(avatars.remove_avatar, settings.avatars_dir, user.id)
    return Response(status_code=204, headers={"Cache-Control": "private, no-store"})


@router.post("/password", status_code=204)
async def post_password(
    body: PasswordChange,
    request: Request,
    settings: Settings = Depends(get_settings),
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    token: str = Cookie(alias=SESSION_COOKIE),
) -> Response:
    # Failed current-password guesses count even when the mutation rolls back.
    await count_login_attempt(
        session,
        settings,
        client=client_address(request),
        username=user.username,
    )
    await session.commit()
    await account.change_account_password(
        session,
        user_id=user.id,
        current_password=body.current_password.get_secret_value(),
        new_password=body.new_password.get_secret_value(),
        keep_token=token,
    )
    await session.commit()
    return Response(status_code=204, headers={"Cache-Control": "private, no-store"})
