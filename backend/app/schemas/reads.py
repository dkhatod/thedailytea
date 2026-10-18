"""Read state on the wire (ADR-0014)."""

from __future__ import annotations

import uuid

from pydantic import BaseModel


class ReadMarkPayload(BaseModel):
    item_id: uuid.UUID


class ReadSetPayload(BaseModel):
    items: list[uuid.UUID]
