"""Instance caps split out of app/config.py so Settings stays under budget."""

from __future__ import annotations

from pydantic import AliasChoices, BaseModel, Field


class CapsConfig(BaseModel):
    edition_pages_max: int = Field(
        default=100,
        ge=1,
        le=1000,
        description=(
            "Hard page ceiling for one edition: compose refuses material that "
            "would pass it rather than quietly truncating (docs/composition-engine.md). "
            "The operator parameter behind core.edition_limits.edition_pages_max()."
        ),
    )
    compose_workers: int = Field(
        default=0,
        ge=0,
        validation_alias=AliasChoices("TDT_COMPOSE_WORKERS"),
        description="Compose fan-out worker processes; 0 resolves the capacity profile.",
    )
    max_profiles_per_user: int = Field(
        default=20,
        ge=1,
        description="Count cap on papers per user (§10).",
    )
