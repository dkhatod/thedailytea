"""Account response shape including private avatar presence."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.config import Settings
from app.core.auth.service import AuthenticatedUser
from app.schemas.account import AccountResponse
from app.services import account, avatars


async def account_view(
    session: AsyncSession, settings: Settings, user: AuthenticatedUser
) -> AccountResponse:
    values = await account.get_account(session, user_id=user.id)
    present = await run_in_threadpool(avatars.avatar_path(settings.avatars_dir, user.id).is_file)
    return AccountResponse(**values, avatar_url="/v1/account/avatar" if present else None)
