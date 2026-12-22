"""Typed onboarding errors."""

from __future__ import annotations

from app.core.errors import AppError


class OnboardingSourcesRequiredError(AppError):
    code = "onboarding_sources_required"
    http_status = 422

    def __init__(self) -> None:
        super().__init__("add at least one source before creating the first edition")
