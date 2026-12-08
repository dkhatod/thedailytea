"""Request and response shapes for first-paper onboarding."""

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict


class OnboardingSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shown: list[uuid.UUID]
    selected: list[uuid.UUID]


class OnboardingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skip_setup: Literal[True]
    selection: OnboardingSelection | None = None


class OnboardingResponse(BaseModel):
    profile_id: uuid.UUID
    job_id: int


class StarterSourceResponse(BaseModel):
    alias: str
    name: str
    genre: str
    description: str
    feed_url: str
    plugin_id: str = "substack"
    config: dict[str, object] | None = None


class OnboardingPaperResponse(BaseModel):
    profile_id: uuid.UUID
    name: str
