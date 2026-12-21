"""Paper schedule routes (TASK-U0003; docs/composition-engine.md).

- `GET /v1/profiles/{id}/schedule` — days, local time, timezone and the next
  compose time.
- `PUT /v1/profiles/{id}/schedule` — set days and local time. The timezone is
  the account's; a body that names one is rejected.
- `GET /v1/profiles/{id}/status` — why the paper is late or missing: at most
  one status reason plus notes on the latest edition (TASK-U0004).
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.services.paper_status import get_paper_status
from app.services.schedules import PaperSchedule, get_schedule, set_schedule

router = APIRouter(prefix="/v1", tags=["papers"], dependencies=[Depends(require_same_origin)])

IsoWeekday = Annotated[int, Field(ge=1, le=7)]


class ScheduleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # ISO weekdays, Monday=1. Duplicates are dropped.
    days: list[IsoWeekday] = Field(min_length=1, max_length=7)
    # Local time, 24-hour HH:MM.
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class ScheduleOut(BaseModel):
    days: list[int]
    time: str
    timezone: str
    # UTC. Null only for a stored schedule the worker cannot read.
    next_compose_at: dt.datetime | None


def _out(schedule: PaperSchedule) -> ScheduleOut:
    return ScheduleOut(
        days=schedule.days,
        time=schedule.time,
        timezone=schedule.timezone,
        next_compose_at=schedule.next_compose_at,
    )


@router.get("/profiles/{profile_id}/schedule", response_model=ScheduleOut)
async def get_paper_schedule(
    profile_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> ScheduleOut:
    return _out(await get_schedule(session, user_id=user.id, profile_id=profile_id))


@router.put("/profiles/{profile_id}/schedule", response_model=ScheduleOut)
async def put_paper_schedule(
    profile_id: uuid.UUID,
    body: ScheduleIn,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> ScheduleOut:
    schedule = await set_schedule(
        session, user_id=user.id, profile_id=profile_id, days=body.days, time=body.time
    )
    await session.commit()
    return _out(schedule)


class StatusReason(BaseModel):
    """A structured reason (docs/composition-engine.md); the UI owns the sentence."""

    kind: str
    code: str
    params: dict[str, object]


class PaperStatusOut(BaseModel):
    # At most one: press_stopped, unavailable, edition_failed or running_late.
    status: StatusReason | None
    # Notes on the latest edition, e.g. `catchup`.
    notes: list[StatusReason]


@router.get("/profiles/{profile_id}/status", response_model=PaperStatusOut)
async def get_paper_status_route(
    profile_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> PaperStatusOut:
    result = await get_paper_status(session, user_id=user.id, profile_id=profile_id)
    return PaperStatusOut(
        status=StatusReason(**result.status) if result.status is not None else None,
        notes=[StatusReason(**note) for note in result.notes],
    )
