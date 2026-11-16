"""The page-plan route's answer: one frame of one curated edition (ADR-0089 §6).

`page_plan` is the curated contract itself (`app.curated.contracts.page_plan.PagePlan`),
not a copy of it. The plan carries its own `schema_version`, so a shape change raises the
version instead of forking a transport model that could drift from the contract
(ADR-0089 §8: a transport copy, not a second contract). `openapi.json` therefore carries
the plan's real schema and the browser's generated types come from it.
"""

from __future__ import annotations

from pydantic import BaseModel

from app.curated.contracts.page_plan import PagePlan


class EditionPagePlanResponse(BaseModel):
    """One frame's page plan, in the envelope that names what it is."""

    edition_id: str
    frame_id: str
    schema_version: str
    page_plan: PagePlan
