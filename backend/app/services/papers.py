"""Papers: the default-paper stand-in and the paper's source list.

STAND-IN for the onboarding story (docs/onboarding.md §2): until onboarding
creates a paper from a preset, `get_or_create_default` gives a user one the
first time they need it. Onboarding should call this same function (or replace
its body) so there is one creation path.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.papers import DEFAULT_PAPER_NAME, default_schedule, layout_preset
from app.core.schedule import compute_next_compose_at
from app.repositories.profiles import Profile, ProfileRepository
from app.repositories.sources import LinkedSource, SourceRepository


async def get_or_create_default(session: AsyncSession, *, user_id: uuid.UUID) -> Profile:
    """The user's first paper, created from the default layout if they have none.

    A per-user advisory lock stops two concurrent first requests from both
    creating a paper. The caller commits.
    """
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"default-paper:{user_id}"},
    )
    profiles = ProfileRepository(session, user_id=user_id)
    existing = await profiles.first()
    if existing is not None:
        return existing
    schedule = default_schedule(await profiles.owner_timezone())
    return await profiles.create(
        name=DEFAULT_PAPER_NAME,
        layout=layout_preset("front_page"),
        schedule=schedule,
        next_compose_at=compute_next_compose_at(schedule, datetime.now(UTC)),
    )


class PaperCreateError(AppError):
    """A paper could not be created; `code` names why (limit, name)."""

    http_status = 422

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


async def create_paper(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    name: str,
    layout: dict | None = None,
    max_papers: int,
) -> Profile:
    """Create one more paper for the reader (slice D3).

    The default layout/schedule machinery is reused, so a created paper is
    indistinguishable from the first: same preset, same cadence, its own
    advisory lock serializing the count check against concurrent creates.
    A supplied layout is validated by the one validator before it is stored.
    The caller commits.
    """
    from app.services.layouts import validate_layout

    clean = name.strip()
    if not clean:
        raise PaperCreateError("invalid_paper_name", "a paper needs a name")
    # Postgres text cannot contain NUL: a schema-valid name carrying one
    # would otherwise reach the insert and answer 500 instead of this 422.
    if "\x00" in clean:
        raise PaperCreateError("invalid_paper_name", "a paper name cannot contain a NUL byte")
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"create-paper:{user_id}"},
    )
    profiles = ProfileRepository(session, user_id=user_id)
    count = await session.scalar(
        text("SELECT count(*) FROM profiles WHERE user_id = :user_id AND archived_at IS NULL"),
        {"user_id": user_id},
    )
    if int(count or 0) >= max_papers:
        raise PaperCreateError("paper_limit", f"a reader may have at most {max_papers} papers")
    chosen_layout = layout if layout is not None else layout_preset("front_page")
    validate_layout(chosen_layout)
    schedule = default_schedule(await profiles.owner_timezone())
    return await profiles.create(
        name=clean[:80],
        layout=chosen_layout,
        schedule=schedule,
        next_compose_at=compute_next_compose_at(schedule, datetime.now(UTC)),
    )


async def list_papers(session: AsyncSession, *, user_id: uuid.UUID) -> list[Profile]:
    """The reader's live papers, oldest first."""
    return await ProfileRepository(session, user_id=user_id).list_live()


async def get_paper(session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID) -> Profile:
    """Return an owned paper; another user's paper is not found."""
    return await ProfileRepository(session, user_id=user_id).get(profile_id)


async def list_paper_sources(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID
) -> list[LinkedSource]:
    """The paper's sources with health and latest run. 404 if not theirs."""
    await ProfileRepository(session, user_id=user_id).get(profile_id)
    return await SourceRepository(session, user_id=user_id).list_for_profile(profile_id)
