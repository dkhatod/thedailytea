"""Schedule wire shapes for one paper."""

from __future__ import annotations

import datetime as dt
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

IsoWeekday = Annotated[int, Field(ge=1, le=7)]


class ScheduleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # why: ISO weekdays Monday=1; duplicates dropped · docs/composition-engine.md
    days: list[IsoWeekday] = Field(min_length=1, max_length=7)
    # why: local time is 24-hour HH:MM · docs/composition-engine.md
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class ScheduleOut(BaseModel):
    days: list[int]
    time: str
    timezone: str
    # why: UTC; null only for a stored schedule the worker cannot read · docs/composition-engine.md
    next_compose_at: dt.datetime | None
