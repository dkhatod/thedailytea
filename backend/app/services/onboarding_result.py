"""The result of creating a user's first paper and initial compose job."""

from __future__ import annotations

import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class OnboardingResult:
    profile_id: uuid.UUID
    job_id: int
    created: bool
