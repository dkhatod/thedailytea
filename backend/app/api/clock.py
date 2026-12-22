"""The request's press clock dependency (docs/data-model.md#the-press-clock)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import Depends, Request

from app.services.clock import SYSTEM_CLOCK, Clock


def get_clock(request: Request) -> Clock:
    """The app's one press clock; tests build the app with a FixedClock."""
    return getattr(request.app.state, "clock", SYSTEM_CLOCK)


def request_now(clock: Annotated[Clock, Depends(get_clock)]) -> datetime:
    """Capture one instant per request; every decision in the request shares it."""
    return clock.now()


NowDep = Annotated[datetime, Depends(request_now)]
