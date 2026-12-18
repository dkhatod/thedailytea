"""The page-plan route's answer: one slice of one frame of one curated edition.

The wire is the reader's projection (`app.services.reader_plan`, ADR-0197): only the
fields `frontend/src/lib/curated/page-plan.ts` declares, never the ledger, findings,
score, provenance or fit records those belong to the judge/critic view. The schema is
what the route documents in `openapi.json`; `page_plan` is the projected document and
`page_count` is the whole plan's page count so a one-page slice can say how many pages
follow.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.curated.contracts.page_plan import BlockRef, NativeFace, Palette, PrimitiveRef
from app.curated.contracts.page_roles import PageRole


class ReaderPage(BaseModel):
    """One page on the reader wire: what `Page.svelte` and the reader state read."""

    n: int
    role: PageRole
    #: Optional and absent when the composer wrote none: the projection copies only keys the
    #: stored page carries (the TS `Page` marks each optional), so a non-null schema default
    #: would document a value the wire never sends.
    section: str | None = None
    stock: bool | None = None
    palette: Palette | None = None
    primitives: list[dict[str, Any]] = Field(
        default_factory=list,
        description=(
            "The drawing vocabulary's reader fields (see reader_plan.READER_PRIMITIVE_FIELDS); "
            "nested lines, shapes and clips stay whole."
        ),
    )
    blocks: list[BlockRef] | None = None
    refs: dict[str, int] | None = None


class ReaderPagePlan(BaseModel):
    """The projected page plan the reader draws, whole or one page at a time."""

    schema_version: str
    edition_id: str
    frame_id: str
    palette: Palette
    print_palette: Palette | None = None
    pages: list[ReaderPage]
    reading_order: list[PrimitiveRef] | None = None
    native_face: NativeFace | None = None
    page_count: int = Field(description="How many pages the whole plan has.")


class ReaderEditionPlanResponse(BaseModel):
    """One frame's reader plan, in the envelope that names what it is."""

    edition_id: str
    frame_id: str
    schema_version: str
    page_plan: ReaderPagePlan
