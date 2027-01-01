"""One Home observation for one paper at one captured instant."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.edition_list import EditionListReadRepo
from app.repositories.home import HomeReadRepo
from app.repositories.profiles import ProfileRepository
from app.schemas.edition_summary import EditionSummary
from app.schemas.home import HomeObservationResponse, TodayCounts
from app.services.edition_day import paper_local_date
from app.services.paper_status import get_paper_status, paper_status_out
from app.services.paper_view import paper_out


async def home_observation(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID, now: datetime
) -> HomeObservationResponse:
    """Latest, today counts and status derived together from one as_of."""
    profile = await ProfileRepository(session, user_id=user_id).get(profile_id)
    rows = await EditionListReadRepo(session).list_for_profile(
        profile_id=profile_id, user_id=user_id, limit=1, cursor=None
    )
    latest = EditionSummary.from_row(rows[0]) if rows else None
    today = paper_local_date(now, profile.schedule)
    counts = None
    if today is not None:
        fresh, quiet = await HomeReadRepo(session, user_id=user_id).today_counts(
            profile_id, day=today
        )
        counts = TodayCounts(fresh=fresh, quiet=quiet)
    status = await get_paper_status(session, user_id=user_id, profile_id=profile_id, now=now)
    return HomeObservationResponse(
        paper=paper_out(profile, now=now),
        latest=latest,
        counts=counts,
        status=paper_status_out(status),
    )
