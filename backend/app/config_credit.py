"""Operator configuration for source attribution (owner credit policy, 2026-12-26).

Credits are ON by default and shown everywhere a source's material is read. A self-hosted
operator may choose footer-only placement, or explicitly hide credits for private/personal
use after acknowledging that they assume responsibility for the source's terms. Hiding is
never a silent default: an unacknowledged `CREDIT_DISPLAY=hide` stops startup, the same
fail-fast rule every other setting holds.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator

from app.config_profiles import ConfigRefused


class CreditDisplay(StrEnum):
    SHOW = "show"
    HIDE = "hide"


class CreditPlacement(StrEnum):
    ALL = "all"
    FOOTER = "footer"


class CreditConfig(BaseModel):
    credit_display: CreditDisplay = Field(
        default=CreditDisplay.SHOW,
        description=(
            "Show source credits (default) or hide them. Hiding is for private/personal "
            "self-hosted use only and requires CREDIT_OPTOUT_ACKNOWLEDGED=true."
        ),
    )
    credit_placement: CreditPlacement = Field(
        default=CreditPlacement.ALL,
        description="Where credits render: everywhere (reader, colophon, footers) or footers only.",
    )
    credit_optout_acknowledged: bool = Field(
        default=False,
        description=(
            "Explicit acknowledgement that hiding credits is for private/personal self-hosted "
            "use and the operator assumes responsibility for the source's terms."
        ),
    )

    @model_validator(mode="after")
    def _credit_opt_out_is_acknowledged(self) -> CreditConfig:
        if self.credit_display is CreditDisplay.HIDE and not self.credit_optout_acknowledged:
            raise ConfigRefused(
                "credit_optout_unacknowledged",
                "CREDIT_DISPLAY=hide requires CREDIT_OPTOUT_ACKNOWLEDGED=true. Credits are on "
                "by default; hiding them is only for private/personal self-hosted use, and "
                "you assume responsibility for the source's terms.",
            )
        return self
