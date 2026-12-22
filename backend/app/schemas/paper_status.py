"""Paper status wire shapes: one reason and its notes, under one as_of."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class StatusReason(BaseModel):
    """A structured reason (docs/composition-engine.md); the UI owns the sentence."""

    kind: str
    code: str
    params: dict[str, object]


class PaperStatusOut(BaseModel):
    # why: captured server observation instant used to evaluate this status · docs/data-model.md
    as_of: datetime
    # why: at most one status kind · docs/composition-engine.md
    status: StatusReason | None
    # why: notes on the latest edition, e.g. catchup · docs/composition-engine.md
    notes: list[StatusReason]
