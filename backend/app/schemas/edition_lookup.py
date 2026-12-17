"""The by-number edition lookup answer (read-path-1, scout study §7.2e)."""

from __future__ import annotations

from pydantic import BaseModel

from app.schemas.editions import EditionSummary


class EditionLookupResponse(BaseModel):
    """One edition by its paper number, its neighbours, and the reader sidebar page."""

    edition: EditionSummary
    previous: EditionSummary | None = None
    next: EditionSummary | None = None
    recent: list[EditionSummary]
    has_more: bool
