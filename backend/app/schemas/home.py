"""One coherent Home observation: paper, counts, latest edition and status."""

from __future__ import annotations

from pydantic import BaseModel

from app.schemas.edition_summary import EditionSummary
from app.schemas.paper import PaperOut
from app.schemas.paper_status import PaperStatusOut


class TodayCounts(BaseModel):
    fresh: int
    quiet: int


class HomeObservationResponse(BaseModel):
    paper: PaperOut
    latest: EditionSummary | None
    counts: TodayCounts | None
    status: PaperStatusOut
