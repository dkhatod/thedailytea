"""Immutable saved content for notebook inspection, not edition composition (ADR-0027)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.core.errors import AppError


class ItemVersionNotFound(AppError):
    code = "not_found"
    http_status = 404

    def __init__(self) -> None:
        super().__init__("item version not found")


@dataclass(frozen=True)
class ItemVersion:
    item_version_id: uuid.UUID
    item_id: uuid.UUID
    type: str
    title: str | None
    url: str | None
    published_at: datetime | None
    payload: dict[str, Any]
