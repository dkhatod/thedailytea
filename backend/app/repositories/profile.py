"""The profile row as the compose loads it, locked."""

from __future__ import annotations

import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    """The profile row as the composer needs it, locked."""

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    schedule: dict[str, object]
