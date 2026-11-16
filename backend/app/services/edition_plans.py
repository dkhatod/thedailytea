"""Reading a curated edition's page plan, for the reader that draws it (ADR-0089 §6).

The route may not reach a repository (`pyproject.toml`, "Entry points do not touch
repositories or models"), so the one read a page plan needs lives here: one repository
call, scoped by the reader, and nothing composed — the plan was frozen with its edition.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.page_plans import EditionPagePlanRepo


async def page_plan(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID, frame_id: str
) -> dict[str, object] | None:
    """One frame's stored plan, or `None` when this reader has no such plan.

    `None` is the answer for another reader's edition and for a frame that was never
    composed alike: the caller answers 404, so neither case can be used to probe for the
    other reader's rows (`docs/auth-and-api.md` §3).
    """
    return await EditionPagePlanRepo(session, user_id=user_id).read(
        edition_id=edition_id, frame_id=frame_id
    )
