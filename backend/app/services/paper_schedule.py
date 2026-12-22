"""A paper's schedule read model."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class PaperSchedule:
    days: list[int]
    time: str
    timezone: str
    # why: UTC; None only for an unreadable stored schedule · proof3
    next_compose_at: datetime | None
