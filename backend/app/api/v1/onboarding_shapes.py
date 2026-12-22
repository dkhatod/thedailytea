"""Request and response shapes for first-paper onboarding."""

import uuid

from pydantic import BaseModel, ConfigDict


class OnboardingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OnboardingResponse(BaseModel):
    profile_id: uuid.UUID
    job_id: int


class OnboardingPaperResponse(BaseModel):
    profile_id: uuid.UUID
    name: str
