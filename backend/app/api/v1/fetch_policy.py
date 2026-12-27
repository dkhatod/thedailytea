"""Per-account fetch policy routes (safe default, explicit stealth opt-out)."""

from __future__ import annotations

import datetime as dt
from typing import Any, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.clock import NowDep
from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.services.fetch_policy import (
    FetchPolicyAcknowledgementError,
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
    acknowledge_warning: bool = False
    warning_version: str | None = Field(default=None, max_length=64)


class FetchPolicyOut(BaseModel):
    mode: Literal["safe", "stealth"]
    warning_version: str
    warning: str
    acknowledged_at: dt.datetime | None
    reason: dict[str, Any]
    stealth_available: bool
    stealth_engine: str | None


def _out(state: FetchPolicyState) -> FetchPolicyOut:
    return FetchPolicyOut(
        mode=state.mode,
        warning_version=state.warning_version,
        warning=state.warning_text,
        acknowledged_at=state.acknowledged_at,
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
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> FetchPolicyOut:
    try:
        state = await set_fetch_policy(
            session,
            user_id=user.id,
            mode=body.mode,
            acknowledge_warning=body.acknowledge_warning,
            warning_version=body.warning_version,
            now=now,
        )
    except FetchPolicyAcknowledgementError:
        await session.rollback()
        raise
    await session.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return _out(state)
