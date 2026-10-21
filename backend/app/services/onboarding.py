"""Create a user's first paper and enqueue its initial edition."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.papers import DEFAULT_PAPER_NAME, default_schedule, layout_preset
from app.core.schedule import compute_next_compose_at
from app.onboarding.catalog import STARTER_SOURCES, StarterSource
from app.repositories.profiles import ProfileRepository
from app.services.jobs import enqueue_compose
from app.services.papers import get_or_create_default
from app.services.sources import add_substack


@dataclass(frozen=True)
class OnboardingResult:
    profile_id: uuid.UUID
    job_id: int
    created: bool


def starter_catalog() -> tuple[StarterSource, ...]:
    """Return the immutable catalog entries used for the onboarding preview."""
    return STARTER_SOURCES


async def create_first_paper(session: AsyncSession, *, user_id: uuid.UUID) -> OnboardingResult:
    """Create onboarding data atomically; the route owns the commit.

    Locking the user serializes repeated submissions. An active or successful
    onboarding compose is reused; a failed job can be retried with a new job.
    """
    user = await session.execute(
        text("SELECT timezone, onboarded_at FROM users WHERE id = :u FOR UPDATE"),
        {"u": user_id},
    )
    account = user.mappings().first()
    if account is None:
        raise ValueError("user not found")

    profiles = ProfileRepository(session, user_id=user_id)
    profile = await profiles.first()
    if profile is None:
        profile = await get_or_create_default(session, user_id=user_id)
    elif account["onboarded_at"] is None:
        schedule = default_schedule(account["timezone"])
        # A default paper may have been created by the old stand-in before the
        # user reaches onboarding. Bring that unconfigured paper onto the preset.
        await session.execute(
            text(
                "UPDATE profiles SET name = :name, layout = CAST(:layout AS jsonb),"
                " schedule = CAST(:schedule AS jsonb), next_compose_at = :next"
                " WHERE id = :p AND user_id = :u"
            ),
            {
                "name": DEFAULT_PAPER_NAME,
                "layout": json.dumps(layout_preset("front_page")),
                "schedule": json.dumps(schedule),
                "next": compute_next_compose_at(schedule, datetime.now(UTC)),
                "p": profile.id,
                "u": user_id,
            },
        )

    if account["onboarded_at"] is None:
        for source in STARTER_SOURCES:
            await add_substack(
                session,
                user_id=user_id,
                profile_id=profile.id,
                handle_or_url=source.publication_url,
                alias=source.alias,
                name=source.name,
            )

    job = await session.execute(
        text(
            "SELECT id, state FROM jobs WHERE user_id = :u AND dedupe_key = :key"
            " ORDER BY id DESC LIMIT 1"
        ),
        {"u": user_id, "key": f"compose:{profile.id}:onboarding"},
    )
    previous = job.mappings().first()
    if previous is not None and previous["state"] in {"pending", "running", "succeeded"}:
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
