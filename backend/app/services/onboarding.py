"""Create a user's first paper and enqueue its initial edition."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.job_keys import dedupe_key
from app.services.clock import resolve_now
from app.services.job_lifecycle import JobState, active_states
from app.services.jobs import COMPOSE, enqueue_compose
from app.services.onboarding_prepare import ensure_first_paper as ensure_first_paper
from app.services.onboarding_result import OnboardingResult
from app.services.onboarding_setup import require_linked_source


async def create_first_paper(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    now: datetime | None = None,
) -> OnboardingResult:
    """Build the first edition of the onboarding paper from its linked sources.

    Ensures the paper, refuses before any state change when the paper follows
    no source, then queues or reuses the onboarding compose job and marks the
    account onboarded. The route owns the commit.
    """
    captured = resolve_now(now)
    profile = await ensure_first_paper(session, user_id=user_id, now=captured)
    await require_linked_source(session, user_id=user_id, profile_id=profile.id)
    job = await session.execute(
        text(
            "SELECT id, state FROM jobs WHERE user_id = :u AND dedupe_key = :key"
            " ORDER BY id DESC LIMIT 1"
        ),
        {"u": user_id, "key": dedupe_key(COMPOSE, user_id, profile.id, "onboarding")},
    )
    previous = job.mappings().first()
    if previous is not None and previous["state"] in active_states() | {JobState.SUCCEEDED}:
        job_id = int(previous["id"])
        created = False
    else:
        job_id = await enqueue_compose(
            session,
            user_id=user_id,
            profile_id=profile.id,
            slot="onboarding",
            now=captured,
        )
        created = True

    await session.execute(
        text("UPDATE users SET onboarded_at = COALESCE(onboarded_at, now()) WHERE id = :u"),
        {"u": user_id},
    )
    return OnboardingResult(profile_id=profile.id, job_id=job_id, created=created)
