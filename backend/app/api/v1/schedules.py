"""Paper schedule and status routes (TASK-U0003; docs/composition-engine.md).

- `GET /v1/profiles/{id}/schedule` — days, local time, timezone and the next
  compose time.
- `PUT /v1/profiles/{id}/schedule` — set days and local time. The timezone is
  the account's; a body that names one is rejected.
- `GET /v1/profiles/{id}/status` — why the paper is late or missing: at most
  one status reason plus notes on the latest edition, under the captured as_of.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.clock import NowDep
from app.api.deps import current_user, get_session, require_same_origin
from app.api.v1.home import router as home_router
from app.core.auth.service import AuthenticatedUser
from app.schemas.paper_status import PaperStatusOut
from app.schemas.schedule import ScheduleIn, ScheduleOut
from app.services.paper_schedule import PaperSchedule
from app.services.paper_status import get_paper_status, paper_status_out
from app.services.schedules import get_schedule, set_schedule

router = APIRouter(prefix="/v1", tags=["papers"], dependencies=[Depends(require_same_origin)])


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
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> ScheduleOut:
    schedule = await set_schedule(
        session, user_id=user.id, profile_id=profile_id, days=body.days, time=body.time, now=now
    )
    await session.commit()
    return _out(schedule)


@router.get("/profiles/{profile_id}/status", response_model=PaperStatusOut)
async def get_paper_status_route(
    profile_id: uuid.UUID,
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> PaperStatusOut:
    result = await get_paper_status(session, user_id=user.id, profile_id=profile_id, now=now)
    return paper_status_out(result)


router.include_router(home_router)
