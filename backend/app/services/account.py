"""Account settings and password updates."""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.errors import InvalidCredentialsError
from app.core.auth.passwords import hash_password, validate_password, verify_password
from app.core.auth.signup_rules import normalize_username, resolve_timezone
from app.repositories.account import AccountRepository
from app.repositories.sessions import SessionRepository
from app.services.account_timezone import apply_account_timezone
from app.services.clock import resolve_now


async def get_account(session: AsyncSession, *, user_id: uuid.UUID) -> dict:
    row = await AccountRepository(session, user_id=user_id).get()
    return {
        "id": row["id"],
        "username": row["username"],
        "timezone": row["timezone"],
        "role": row["role"],
        "onboarded": row["onboarded_at"] is not None,
    }


async def update_account(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    values: dict[str, str],
    now: datetime | None = None,
) -> dict:
    normalized = {}
    if "username" in values:
        normalized["username"] = normalize_username(values["username"])
    if "timezone" in values:
        normalized["timezone"] = resolve_timezone(values["timezone"], default="UTC")
    repository = AccountRepository(session, user_id=user_id)
    previous = await repository.get(lock=True)
    if normalized:
        await repository.update(**normalized)
    if "timezone" in normalized and normalized["timezone"] != previous["timezone"]:
        await apply_account_timezone(
            session,
            user_id=user_id,
            timezone=normalized["timezone"],
            now=resolve_now(now),
        )
    return await get_account(session, user_id=user_id)


async def change_account_password(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    current_password: str,
    new_password: str,
    keep_token: str,
) -> None:
    validate_password(new_password)
    repository = AccountRepository(session, user_id=user_id)
    # Serialize password changes so two requests cannot both verify an old hash.
    row = await repository.get(lock=True)
    if not await asyncio.to_thread(verify_password, row["password_hash"], current_password):
        raise InvalidCredentialsError("current password is not correct")
    password_hash = await asyncio.to_thread(hash_password, new_password)
    await repository.update(password_hash=password_hash)
    await SessionRepository(session, user_id=user_id).revoke_others(keep_token=keep_token)
