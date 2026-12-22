"""The by-number edition lookup answer (read-path-1, scout study §7.2e)."""

from __future__ import annotations

from pydantic import BaseModel

from app.schemas.edition_summary import EditionSummary


class EditionLookupResponse(BaseModel):
    """One edition by its paper number, its neighbours, and the reader sidebar page."""

    edition: EditionSummary
    previous: EditionSummary | None
    next: EditionSummary | None
    recent: list[EditionSummary]
    has_more: bool
