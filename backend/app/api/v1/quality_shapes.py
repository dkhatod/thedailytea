"""Source quality shapes on the settings read (docs/plugins.md#quality-card)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.services.plugin_quality import SourceQuality


class QualityRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    statement: str


class SourceQualityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tier: Literal["none", "bronze", "silver", "gold"]
    unmet: list[QualityRuleOut]
    capability: str


def source_quality_out(quality: SourceQuality) -> SourceQualityOut:
    return SourceQualityOut.model_validate(quality)
