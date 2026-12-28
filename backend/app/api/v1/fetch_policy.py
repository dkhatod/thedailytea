"""Per-account fetch policy routes (stealth default, explicit safe opt-out)."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.services.fetch_policy import (
    FetchPolicyState,
    get_fetch_policy,
    set_fetch_policy,
)

router = APIRouter(
    prefix="/v1/me", tags=["fetch-policy"], dependencies=[Depends(require_same_origin)]
)


class FetchPolicyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["safe", "stealth"]


class FetchPolicyOut(BaseModel):
    mode: Literal["safe", "stealth"]
    warning_version: str
    warning: str
    reason: dict[str, Any]
    stealth_available: bool
    stealth_engine: str | None


def _out(state: FetchPolicyState) -> FetchPolicyOut:
    return FetchPolicyOut(
        mode=state.mode,
        warning_version=state.warning_version,
        warning=state.warning_text,
        reason=state.reason,
        stealth_available=state.stealth_available,
        stealth_engine=state.stealth_engine,
    )


@router.get("/fetch-policy", response_model=FetchPolicyOut)
async def get_my_fetch_policy(
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> FetchPolicyOut:
    response.headers["Cache-Control"] = "private, no-store"
    state = await get_fetch_policy(session, user_id=user.id)
    return _out(state)


@router.put("/fetch-policy", response_model=FetchPolicyOut)
async def put_my_fetch_policy(
    body: FetchPolicyUpdate,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> FetchPolicyOut:
    state = await set_fetch_policy(session, user_id=user.id, mode=body.mode)
    await session.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return _out(state)
