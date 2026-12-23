"""Instance caps split out of app/config.py so Settings stays under budget.

The ceilings keep material, uploads, sources and papers bounded (§10, §8).
"""

from __future__ import annotations

from pydantic import AliasChoices, BaseModel, Field


class CapsConfig(BaseModel):
    max_item_versions_per_edition: int = Field(
        default=200,
        ge=1,
        description=(
            "Global per-edition item ceiling, so an edition is always finite "
            "(§8). A section without a cap is still bounded by this."
        ),
    )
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
    max_layout_bytes: int = Field(
        default=64 * 1024,
        ge=1024,
        description="Size cap for uploaded layout JSON (§10).",
    )
    max_source_config_bytes: int = Field(
        default=16 * 1024,
        ge=512,
        description="Size cap for a source's config JSON (§10).",
    )
    max_sources_per_user: int = Field(
        default=200,
        ge=1,
        description="Count cap on sources per user (§10).",
    )
    max_profiles_per_user: int = Field(
        default=20,
        ge=1,
        description="Count cap on papers per user (§10).",
    )
