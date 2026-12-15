"""Read state on the wire (ADR-0014, ADR-0096 amendment 1 §4.1)."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field, model_validator


class ReadMarkPayload(BaseModel):
    item_id: uuid.UUID
    # The clearing generations this write was issued under, when the client
    # carries them (slice D fence); absent writes are accepted unfenced.
    generation: int | None = Field(default=None, ge=0)
    paper_generation: int | None = Field(default=None, ge=0)


class ReadActPayload(BaseModel):
    """One act of the reader on one printed piece.

    Every field but `depth_bp` is a yes/no act; a body that states none of them is refused,
    because a request that names no act cannot answer honestly. The bounds are the database's
    (`item_reads_depth_check`), stated here too so a bad number is a 422 rather than a 500.
    """

    opened: bool = False
    seen: bool = False
    passed: bool = False
    depth_bp: int | None = Field(default=None, ge=0, le=10000)
    dismissed: bool = False
    generation: int | None = Field(default=None, ge=0)
    paper_generation: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _states_an_act(self) -> ReadActPayload:
        stated = self.opened or self.seen or self.passed or self.dismissed
        if not stated and self.depth_bp is None:
            raise ValueError("state at least one act")
        return self


class ReadSetPayload(BaseModel):
    items: list[uuid.UUID]
