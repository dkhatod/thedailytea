"""Signup and auth-throttle settings for Settings."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class SignupMode(StrEnum):
    """§10 signup modes, the first-start default for `instance_settings`."""

    OPEN = "open"
    INVITE = "invite"
    CLOSED = "closed"


class AuthConfig(BaseModel):
    signup_mode: SignupMode = Field(
        default=SignupMode.OPEN,
        description="First-start default for instance_settings.signup_mode (§10).",
    )
    signup_attempts_per_hour: int = Field(
        default=10,
        ge=1,
        description=(
            "Signup attempts allowed per client address per hour (§1 throttling). "
            "Failed attempts count, so guessing usernames is bounded too."
        ),
    )
    login_attempts_per_ip_per_hour: int = Field(
        default=30,
        ge=1,
        description="Login attempts allowed per client address per hour (§1 throttling).",
    )
    login_attempts_per_user_per_hour: int = Field(
        default=10,
        ge=1,
        description=(
            "Login attempts allowed per username per hour, known or not (§1 throttling). "
            "Bounds a guess spread over many addresses."
        ),
    )
