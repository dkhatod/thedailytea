"""Environment profiles: one table of profile defaults and typed refusals."""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum


class ConfigProfile(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class ConfigRefused(RuntimeError):
    """A boot-time configuration refusal that never echoes a secret value."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


PROFILE_DEFAULTS: Mapping[str, Mapping[ConfigProfile, bool]] = {
    "telemetry": {
        ConfigProfile.DEVELOPMENT: True,
        ConfigProfile.TEST: True,
        ConfigProfile.PRODUCTION: False,
    },
}


def profile_default(key: str, profile: ConfigProfile | str) -> bool | None:
    """The profile default for a profile-aware key, or None when it has none."""
    table = PROFILE_DEFAULTS.get(key)
    if table is None:
        return None
    return table.get(ConfigProfile(profile))
