"""Authenticated account settings; profiles remain newspapers."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Cookie, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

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
from app.services import account
from app.services.login import count_login_attempt

router = APIRouter(prefix="/v1/me", tags=["account"], dependencies=[Depends(require_same_origin)])


class AccountResponse(BaseModel):
    id: uuid.UUID
    username: str
    timezone: str
    role: str
    onboarded: bool
    avatar_url: str | None


class AccountUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str | None = Field(default=None, max_length=256)
    timezone: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def reject_null(self) -> AccountUpdate:
        if any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError("supplied fields must not be null")
        return self


async def account_view(session: AsyncSession, settings: Settings, user: AuthenticatedUser):
    values = await account.get_account(session, user_id=user.id)
    present = await run_in_threadpool(account.avatar_path(settings.avatars_dir, user.id).is_file)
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
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> AccountResponse:
    await account.update_account(
        session,
        user_id=user.id,
        values=body.model_dump(exclude_unset=True),
    )
    await session.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return await account_view(session, settings, user)


@router.get("/avatar", responses={200: {"content": {"image/png": {}}}}, response_class=Response)
async def get_avatar(
    user: AuthenticatedUser = Depends(current_user),
    settings: Settings = Depends(get_settings),
) -> Response:
    data = await run_in_threadpool(account.read_avatar, settings.avatars_dir, user.id)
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
        raise account.InvalidAvatarError("Content-Type must be image/png")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > settings.max_avatar_bytes:
            raise account.AvatarTooLargeError("avatar exceeds the upload limit")
        data.extend(chunk)
    await run_in_threadpool(account.store_avatar, settings.avatars_dir, user.id, bytes(data))
    return Response(status_code=204, headers={"Cache-Control": "private, no-store"})


@router.delete("/avatar", status_code=204)
async def delete_avatar(
    user: AuthenticatedUser = Depends(current_user),
    settings: Settings = Depends(get_settings),
) -> Response:
    await run_in_threadpool(account.remove_avatar, settings.avatars_dir, user.id)
    return Response(status_code=204, headers={"Cache-Control": "private, no-store"})


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: SecretStr = Field(max_length=1024)
    new_password: SecretStr = Field(max_length=1024)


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
