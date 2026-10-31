"""The original saved payload, without rewriting blocks or annotation offsets."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ItemVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    item_version_id: uuid.UUID
    item_id: uuid.UUID
    type: str
    title: str | None
    url: str | None
    published_at: datetime | None
    payload: dict[str, Any]
