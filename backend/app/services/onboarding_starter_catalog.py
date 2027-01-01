"""The onboarding preview catalog: starter sources plus configured defaults."""

from __future__ import annotations

from app.onboarding.catalog import STARTER_SOURCES, StarterSource
from app.onboarding.configured_defaults import CONFIGURED_DEFAULTS


def starter_catalog() -> tuple[StarterSource, ...]:
    """Return the immutable catalog entries used for the onboarding preview."""
    return STARTER_SOURCES + CONFIGURED_DEFAULTS
