"""Reading a curated edition's stored page plan: the judge view (ADR-0089 §6).

The route may not reach a repository (`pyproject.toml`, "Entry points do not touch
repositories or models"), so the stored-plan read lives here: one repository call,
scoped by the reader, and nothing composed — the plan was frozen with its edition.
`page_plan` is the **judge/critic view**: the full stored document, with its ledger,
findings, score, provenance and page fit records. The critique and the review
station read it server-side; the reader never fetches it. The reader wire is served
by `app.services.edition_artifacts` under the same ownership-first gate; there is no
on-demand compression fallback.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.page_plans import EditionPagePlanRepo


async def page_plan(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID, frame_id: str
) -> dict[str, object] | None:
    """The full stored plan (judge/critic view), or `None` when this reader has none."""
    return await EditionPagePlanRepo(session, user_id=user_id).read(
        edition_id=edition_id, frame_id=frame_id
    )
