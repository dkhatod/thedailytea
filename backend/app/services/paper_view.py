"""The one PaperOut projection: stored schedule zone plus captured as_of/today."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import datetime
from typing import Protocol

from app.schemas.paper import PaperOut
from app.services.edition_day import paper_local_date, paper_timezone


class PaperProfile(Protocol):
    @property
    def id(self) -> uuid.UUID: ...

    @property
    def name(self) -> str: ...

    @property
    def schedule(self) -> Mapping[str, object]: ...


def paper_out(profile: PaperProfile, *, now: datetime) -> PaperOut:
    """The paper's wire shape from one captured instant and its stored zone."""
    return PaperOut(
        id=profile.id,
        name=profile.name,
        timezone=paper_timezone(profile.schedule),
        as_of=now,
        today=paper_local_date(now, profile.schedule),
    )
