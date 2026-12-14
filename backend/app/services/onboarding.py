"""Create a user's first paper and enqueue its initial edition."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.job_keys import dedupe_key
from app.services.job_lifecycle import JobState, active_states
from app.services.jobs import COMPOSE, enqueue_compose
from app.services.onboarding_prepare import prepare_first_paper as prepare_first_paper
from app.services.onboarding_setup import apply_initial_source_selection
from app.services.onboarding_setup import starter_catalog as starter_catalog


@dataclass(frozen=True)
class OnboardingResult:
    profile_id: uuid.UUID
    job_id: int
    created: bool


async def create_first_paper(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    selection: tuple[set[uuid.UUID], set[uuid.UUID]] | None = None,
) -> OnboardingResult:
    """Build the first edition of the onboarding paper; the route owns the commit.

    Prepares the paper first (a no-op when setup already did), so this works
    from a bare account too. An active or successful onboarding compose is
    reused; a failed job can be retried with a new job.
    """
    profile = await prepare_first_paper(session, user_id=user_id)
    if selection is not None:
        onboarded = await session.scalar(
            text("SELECT onboarded_at FROM users WHERE id = :u"), {"u": user_id}
        )
        if onboarded is None:
            await apply_initial_source_selection(
                session,
                user_id=user_id,
                profile_id=profile.id,
                shown=selection[0],
                selected=selection[1],
            )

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
            now=datetime.now(UTC),
        )
        created = True

    await session.execute(
        text("UPDATE users SET onboarded_at = COALESCE(onboarded_at, now()) WHERE id = :u"),
        {"u": user_id},
    )
    return OnboardingResult(profile_id=profile.id, job_id=job_id, created=created)
