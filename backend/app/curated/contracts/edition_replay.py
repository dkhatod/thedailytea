"""ReplayRecipe v1 for a stored edition: one frozen recipe around CompositionIdentity.

The recipe carries only closed, scalar or digest references: no item bodies, no raw
URLs, no source secrets. Its digest is the existing RFC 8785 JCS bytes with floats
rejected, over the body without `recipe_digest`. ReplayReceipt v1 stays the shared
receipt vocabulary exported from `composition_identity`.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from itertools import pairwise
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator, model_validator

from .canonical import jcs_bytes, sha256_digest
from .common import CuratedModel
from .composition_identity import (
    CHECK_NAMES,
    REASON_CODES,
    STAGE_NAMES,
    CompositionIdentity,
    ReplayCheck,
    ReplayReason,
    ReplayReceipt,
    ReplayScope,
    ReplayStage,
    identity_body_digest,
)
from .procedural_section import (
    FormName,
    SectionConstraints,
    SectionGraph,
    SectionIntent,
    SectionMode,
)

SHA256 = r"^sha256:[0-9a-f]{64}$"
HEX64 = r"^[0-9a-f]{64}$"
PositivePx = Annotated[int, Field(strict=True, gt=0)]
EditionTrigger = Literal["schedule", "manual", "catchup"]


def recipe_digest(body: Mapping[str, object]) -> str:
    """The recipe body digest: strict JCS (floats rejected), one shared implementation."""
    return sha256_digest(jcs_bytes(dict(body), reject_floats=True))


class RecipeLineage(CuratedModel):
    kind: Literal["original"] = "original"


class RecipeEditionIdentity(CuratedModel):
    edition_id: str = Field(min_length=1)
    paper_id: str = Field(min_length=1)
    number: int = Field(ge=1)
    local_date: str = Field(min_length=1)
    composed_at: str = Field(min_length=1)
    trigger: EditionTrigger
    scheduled_slot: str | None = None
    pinned_timezone: str | None = None


class RecipeProfile(CuratedModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    schedule: dict[str, Any]


class RecipeSource(CuratedModel):
    source_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    alias: str = Field(min_length=1)
    priority: int
    tags: tuple[str, ...] = ()
    plugin_id: str | None = None
    desk: str | None = None
    treatment: str | None = None
    stated_name: str | None = None


class RecipeDesk(CuratedModel):
    desk_id: str = Field(min_length=1)
    room: str = Field(min_length=1)
    hidden: bool
    position: int | None = None
    name: str | None = None
    parent_desk_id: str | None = None
    cloth: str | None = None


class RecipeFeatured(CuratedModel):
    item_id: str = Field(min_length=1)
    local_date: str = Field(min_length=1)


class RecipeHistory(CuratedModel):
    featured: tuple[RecipeFeatured, ...] = ()
    opened: tuple[str, ...] = ()


class RecipeMaterial(CuratedModel):
    item_version_id: str = Field(min_length=1)
    item_id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    content_hash: str = Field(pattern=HEX64)
    content_hash_version: int = Field(ge=1)
    version_digest: str = Field(pattern=SHA256)
    kind: str = Field(min_length=1)


class RecipeEditorial(CuratedModel):
    profile: RecipeProfile
    sources: tuple[RecipeSource, ...]
    desks: tuple[RecipeDesk, ...]
    history: RecipeHistory
    topic_words: tuple[str, ...] = ()
    pool: tuple[RecipeMaterial, ...]
    refused: tuple[RecipeMaterial, ...]
    config_digest: str = Field(pattern=SHA256)


class RecipeSectionInput(CuratedModel):
    id: str = Field(min_length=1, pattern=r"^[a-z][a-z0-9_-]*$")
    name: str = Field(min_length=1)
    date: str | None = None
    intent: SectionIntent = Field(default_factory=SectionIntent)
    mode: SectionMode = "derived"
    seed: int = 0
    constraints: SectionConstraints = Field(default_factory=SectionConstraints)
    reading_order: tuple[str, ...] = ()
    form_preference: tuple[FormName, ...] | None = None
    graph: SectionGraph | None = None


class RecipeSectionOffer(CuratedModel):
    id: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    capabilities: tuple[str, ...] = Field(min_length=1)
    priority: int = 99
    published_at: str | None = None
    source_key: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9-]{0,31}$")
    item_id: str = Field(min_length=1)
    item_version_id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    content_hash: str = Field(pattern=HEX64)
    content_hash_version: int = Field(ge=1)
    version_digest: str = Field(pattern=SHA256)
    material_kind: str = Field(min_length=1)

    @field_validator("published_at")
    @classmethod
    def _published_is_aware(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError("published_at is not an ISO-8601 instant") from error
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("published_at states an aware instant")
        return value

    def material(self) -> RecipeMaterial:
        return RecipeMaterial(
            item_version_id=self.item_version_id,
            item_id=self.item_id,
            source_id=self.source_id,
            content_hash=self.content_hash,
            content_hash_version=self.content_hash_version,
            version_digest=self.version_digest,
            kind=self.material_kind,
        )


class RecipeSection(CuratedModel):
    input: RecipeSectionInput
    sources: tuple[RecipeSource, ...] = Field(min_length=1)
    offers: tuple[RecipeSectionOffer, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _offers_are_distinct(self) -> RecipeSection:
        ids = [offer.id for offer in self.offers]
        if len(set(ids)) != len(ids):
            raise ValueError("a section recipe names each offer once")
        return self


class RecipeStoredRenditionBinding(CuratedModel):
    address_sha256: str = Field(pattern=HEX64)
    state: Literal["stored"] = "stored"
    digest: str = Field(pattern=HEX64)
    source_digest: str = Field(pattern=HEX64)
    input_digest: str = Field(pattern=HEX64)
    transform: Literal["rendition-v1"] = "rendition-v1"
    media_type: Literal["image/webp"] = "image/webp"
    stored_px: tuple[PositivePx, PositivePx]
    bytes: int = Field(strict=True, ge=1)


class RecipeMissingRenditionBinding(CuratedModel):
    address_sha256: str = Field(pattern=HEX64)
    state: Literal["missing"] = "missing"
    cause: Literal[
        "source_unavailable",
        "source_changed",
        "derived_unavailable",
        "not_decodable",
        "too_large",
    ]
    source_digest: str | None = Field(default=None, pattern=HEX64)


RecipeRenditionBinding = Annotated[
    RecipeStoredRenditionBinding | RecipeMissingRenditionBinding,
    Field(discriminator="state"),
]


class ReplayRecipe(CuratedModel):
    recipe_version: Literal[1] = 1
    recipe_digest: str = Field(pattern=SHA256)
    identity: CompositionIdentity
    lineage: RecipeLineage = Field(default_factory=RecipeLineage)
    edition_identity: RecipeEditionIdentity | None = None
    editorial: RecipeEditorial | None = None
    section: RecipeSection | None = None
    frozen_layout_digest: str | None = Field(default=None, pattern=SHA256)
    frozen_sources_digest: str | None = Field(default=None, pattern=SHA256)
    strategy: None = None
    strategy_input_digest: None = None
    proposal: None = None
    rendition_bindings: tuple[RecipeRenditionBinding, ...] | None = None

    @model_validator(mode="after")
    def _rendition_bindings_match_identity(self) -> ReplayRecipe:
        bindings = self.rendition_bindings
        if bindings is None:
            return self
        if not bindings:
            raise ValueError("a recipe states rendition bindings only when non-empty")
        addresses = [one.address_sha256 for one in bindings]
        if any(left >= right for left, right in pairwise(addresses)):
            raise ValueError("rendition bindings are strictly sorted by address_sha256")
        identity_rows = self.identity.materials.renditions or ()
        identity_tuples = {
            (one.digest, one.source_digest, one.input_digest, one.transform)
            for one in identity_rows
        }
        stored = [one for one in bindings if isinstance(one, RecipeStoredRenditionBinding)]
        stored_tuples = {
            (one.digest, one.source_digest, one.input_digest, one.transform) for one in stored
        }
        if not stored_tuples <= identity_tuples:
            raise ValueError("a stored rendition binding matches the identity renditions")
        if {one.digest for one in stored} != {one.digest for one in identity_rows}:
            raise ValueError("rendition bindings name every stored identity rendition")
        return self

    @model_validator(mode="after")
    def _kind_fields_are_whole(self) -> ReplayRecipe:
        if self.identity.composition_kind == "editorial":
            if (
                self.edition_identity is None
                or self.editorial is None
                or self.section is not None
                or self.frozen_layout_digest is None
                or self.frozen_sources_digest is None
            ):
                raise ValueError(
                    "an editorial recipe states its edition, frozen inputs and snapshots"
                )
        elif (
            self.edition_identity is None
            and self.editorial is None
            and self.section is None
            and self.frozen_layout_digest is None
            and self.frozen_sources_digest is None
        ):
            return self
        elif (
            self.edition_identity is None
            or self.editorial is not None
            or self.section is None
            or self.frozen_layout_digest is None
            or self.frozen_sources_digest is None
        ):
            raise ValueError("a section recipe states its edition, section inputs and snapshots")
        return self

    @model_validator(mode="after")
    def _section_matches_identity(self) -> ReplayRecipe:
        if self.section is None:
            return self
        part = self.identity.composition.section
        recipe_input = self.section.input
        if (
            part is None
            or part.section_id != recipe_input.id
            or part.seed != recipe_input.seed
            or part.mode != recipe_input.mode
            or part.emphasis != recipe_input.intent.emphasis
        ):
            raise ValueError("a section recipe matches its identity")
        return self

    def body(self) -> dict[str, Any]:
        """The recipe body without its own digest, for one independent recomputation."""
        document = self.model_dump(mode="json", exclude={"recipe_digest"})
        if self.rendition_bindings is None:
            document.pop("rendition_bindings", None)
        if self.section is None:
            document.pop("section", None)
        return document

    def identity_digest_ok(self) -> bool:
        return self.identity.identity_digest == identity_body_digest(self.identity)


def recipe_digest_of(recipe: ReplayRecipe) -> str:
    return recipe_digest(recipe.body())


__all__ = [
    "CHECK_NAMES",
    "REASON_CODES",
    "STAGE_NAMES",
    "EditionTrigger",
    "RecipeDesk",
    "RecipeEditionIdentity",
    "RecipeEditorial",
    "RecipeFeatured",
    "RecipeHistory",
    "RecipeLineage",
    "RecipeMaterial",
    "RecipeMissingRenditionBinding",
    "RecipeProfile",
    "RecipeRenditionBinding",
    "RecipeSection",
    "RecipeSectionInput",
    "RecipeSectionOffer",
    "RecipeSource",
    "RecipeStoredRenditionBinding",
    "ReplayCheck",
    "ReplayReason",
    "ReplayReceipt",
    "ReplayRecipe",
    "ReplayScope",
    "ReplayStage",
    "recipe_digest",
    "recipe_digest_of",
]
