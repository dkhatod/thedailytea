"""The result of following a source in a paper."""

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class FollowResult:
    source_id: uuid.UUID
    profile_id: uuid.UUID
    alias: str
    name: str
    feed_url: str | None
    created: bool
    already_following: bool
    needs_first_fetch: bool
    source_updated_at: dt.datetime
