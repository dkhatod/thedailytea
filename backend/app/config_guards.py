"""Operational guard switches; hard invariants stay untoggleable."""

from __future__ import annotations

import logging

from pydantic import AliasChoices, BaseModel, Field, model_validator


class GuardsConfig(BaseModel):
    guards_enabled: bool | None = Field(
        default=None,
        validation_alias=AliasChoices("TDT_GUARDS_ENABLED"),
        description=(
            "Operational throttles and quotas. Unset means on in production and off in "
            "development/test; an explicit value overrides the profile."
        ),
    )
    auth_throttles_enabled: bool | None = Field(
        default=None,
        validation_alias=AliasChoices("TDT_AUTH_THROTTLES_ENABLED"),
        description=(
            "Auth signup/login throttles. Unset follows guards_enabled; explicit true/false "
            "overrides just the auth throttles."
        ),
    )

    @property
    def auth_throttles_on(self) -> bool:
        if self.auth_throttles_enabled is not None:
            return self.auth_throttles_enabled
        if self.guards_enabled is not None:
            return self.guards_enabled
        return getattr(self, "environment", "development") == "production"

    @model_validator(mode="after")
    def _warn_if_production_auth_throttles_off(self) -> GuardsConfig:
        if getattr(self, "environment", None) == "production" and not self.auth_throttles_on:
            logging.getLogger(__name__).warning("auth throttles are disabled in production")
        return self
