"""CompositionIdentity v1 and ReplayReceipt v1: one identity for authoring and replay.

The identity is a closed body digested once through the existing artifact-json owner
(`json_digest`, JCS bytes and `sha256:`). Schema16 Slice A exports it
for preview compositions; a later stored edition reuses the same shape without a second
digest implementation. The receipt vocabulary is closed and scalar; schema16 layout and
refusal codes stay in the plan and never enter a receipt.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from .canonical import json_digest
from .common import SCHEMA_VERSION, CuratedModel, JsonScalar
from .engine_versions import PLAN_SCHEMA_VERSION, RENDERER_VERSION
from .presentation import presentation_digest, words_digest
from .procedural_section import SectionContract, SectionInput
from .style import Style

SHA256 = r"^sha256:[0-9a-f]{64}$"
HEX64 = r"^[0-9a-f]{64}$"
CHECK_NAMES = (
    "recipe",
    "recipe_digest",
    "engine",
    "style",
    "presentation",
    "inputs",
    "sections",
    "materials",
    "picture_facts",
    "strategy",
    "proposal",
    "plan",
    "wire",
    "manifest",
    "assets",
    "inclusions",
    "shipped",
)
STAGE_NAMES = ("inputs", "compose", "fit", "artifacts", "verify")
REASON_CODES = Literal[
    "recipe_unrecorded",
    "recipe_invalid",
    "recipe_digest_mismatch",
    "presentation_unavailable",
    "presentation_digest_differs",
    "words_digest_differs",
    "rendition_digest_differs",
    "rendition_missing",
    "scope_editorial_only",
    "scope_render_only",
    "identity_digest_differs",
    "engine_revision_unrecorded",
    "engine_revision_differs",
    "engine_differs",
    "style_digest_differs",
    "input_version_missing",
    "facts_missing",
    "material_differs",
    "picture_facts_differs",
    "pack_digest_differs",
    "contract_digest_differs",
    "plan_differs",
    "wire_differs",
    "manifest_differs",
    "asset_missing",
    "render_verify_failed",
    "scope_unstored_preview",
]


class CompositionStylePack(CuratedModel):
    id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    schema_version: str = Field(min_length=1)
    digest: str = Field(pattern=HEX64)
    presentation_digest: str = Field(pattern=SHA256)


class CompositionStyle(CuratedModel):
    name: str = Field(min_length=1)
    version: str = Field(min_length=1)
    base_style_digest: str = Field(pattern=SHA256)
    merged_style_digest: str = Field(pattern=SHA256)
    pack: CompositionStylePack | None = None
    frames_digest: str = Field(pattern=SHA256)


class CompositionPresentation(CuratedModel):
    presentation_digest: str = Field(pattern=SHA256)
    words_digest: str = Field(pattern=SHA256)


class CompositionSection(CuratedModel):
    section_id: str = Field(min_length=1)
    contract_digest: str = Field(pattern=SHA256)
    sheet: str | None = None
    seed: int = 0
    mode: str = Field(min_length=1)
    emphasis: str = Field(min_length=1)
    offers_digest: str = Field(pattern=SHA256)


class CompositionEditorial(CuratedModel):
    profile_id: str = Field(min_length=1)
    config_digest: str = Field(pattern=SHA256)
    sources_digest: str = Field(pattern=SHA256)
    desks: tuple[str, ...] = ()
    desks_digest: str | None = Field(default=None, pattern=SHA256)
    history_digest: str = Field(pattern=SHA256)
    pool_digest: str = Field(pattern=SHA256)
    refused_digest: str = Field(pattern=SHA256)
    topic_style: str | None = None


class CompositionPart(CuratedModel):
    section: CompositionSection | None = None
    editorial: CompositionEditorial | None = None

    @model_validator(mode="after")
    def _one_kind(self) -> CompositionPart:
        if (self.section is None) == (self.editorial is None):
            raise ValueError("a composition names one section or one editorial body")
        return self


class PictureFactMaterial(CuratedModel):
    address_sha256: str = Field(pattern=HEX64)
    facts_version: str = Field(min_length=1)
    content_digest: str = ""
    facts_digest: str = Field(pattern=SHA256)


class RenditionMaterial(CuratedModel):
    digest: str = Field(min_length=1)
    source_digest: str = Field(min_length=1)
    input_digest: str = Field(min_length=1)
    transform: str = Field(min_length=1)


class CompositionMaterials(CuratedModel):
    picture_facts: tuple[PictureFactMaterial, ...] = ()
    renditions: tuple[RenditionMaterial, ...] | None = None


class CompositionEngine(CuratedModel):
    composition_version: str = Field(min_length=1)
    plan_schema_version: int = Field(ge=1)
    renderer_version: str = Field(min_length=1)
    engine_revision: str | None = None


class CompositionIdentity(CuratedModel):
    identity_version: Literal[1] = 1
    composition_kind: Literal["section", "editorial"]
    style: CompositionStyle
    presentation: CompositionPresentation
    composition: CompositionPart
    materials: CompositionMaterials
    engine: CompositionEngine
    identity_digest: str = Field(pattern=SHA256)

    def body(self) -> dict[str, Any]:
        """The identity body without its own digest, for one independent recomputation."""
        return self.model_dump(mode="json", exclude={"identity_digest"})

    @model_validator(mode="after")
    def _kind_matches_body(self) -> CompositionIdentity:
        if self.composition_kind == "section" and self.composition.section is None:
            raise ValueError("a section identity states composition.section")
        if self.composition_kind == "editorial" and self.composition.editorial is None:
            raise ValueError("an editorial identity states composition.editorial")
        return self


class ReplayReason(CuratedModel):
    kind: Literal["replay"] = "replay"
    code: REASON_CODES
    params: dict[str, JsonScalar] = Field(default_factory=dict)

    @field_validator("params")
    @classmethod
    def _params_are_scalar(cls, value: dict[str, Any]) -> dict[str, Any]:
        for key, item in value.items():
            if not isinstance(item, (str, int, float, bool)):
                raise ValueError(f"replay reason param {key!r} is not a scalar")
        return value


class ReplayCheck(CuratedModel):
    name: str = Field(min_length=1)
    state: Literal["pass", "fail", "skipped"]
    params: dict[str, JsonScalar] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def _known_name(cls, value: str) -> str:
        if value not in CHECK_NAMES:
            raise ValueError(f"unknown replay check {value!r}")
        return value

    @field_validator("params")
    @classmethod
    def _params_scalar(cls, value: dict[str, Any]) -> dict[str, Any]:
        for key, item in value.items():
            if not isinstance(item, (str, int, float, bool)):
                raise ValueError(f"replay check param {key!r} is not a scalar")
        return value


class ReplayScope(CuratedModel):
    selection_ran: bool = False
    ranking_ran: bool = False
    layout_ran: Literal["none", "replay"] = "none"


class ReplayStage(CuratedModel):
    name: str = Field(min_length=1)
    state: Literal["pass", "fail", "skipped", "ran"]

    @field_validator("name")
    @classmethod
    def _known_stage(cls, value: str) -> str:
        if value not in STAGE_NAMES:
            raise ValueError(f"unknown replay stage {value!r}")
        return value


class ReplayReceipt(CuratedModel):
    receipt_version: Literal[1] = 1
    level: Literal["render", "recipe"]
    status: Literal["match", "diverged", "unavailable"]
    complete: bool
    scope: ReplayScope = Field(default_factory=ReplayScope)
    identity_digest: str | None = Field(default=None, pattern=SHA256)
    recipe_recorded: bool
    checks: tuple[ReplayCheck, ...]
    stages: tuple[ReplayStage, ...]
    reasons: tuple[ReplayReason, ...] = ()

    @field_validator("checks")
    @classmethod
    def _checks_are_ordered(cls, value: tuple[ReplayCheck, ...]) -> tuple[ReplayCheck, ...]:
        names = tuple(check.name for check in value)
        if names != CHECK_NAMES:
            raise ValueError("a receipt states the fixed ordered checks once each")
        return value

    @field_validator("stages")
    @classmethod
    def _stages_are_ordered(cls, value: tuple[ReplayStage, ...]) -> tuple[ReplayStage, ...]:
        names = tuple(stage.name for stage in value)
        if names != STAGE_NAMES:
            raise ValueError("a receipt states the fixed ordered stages once each")
        return value


def _json_digest(value: object) -> str:
    return json_digest(value)[0]


def _base_style_digest(base_style: str) -> str:
    from app.curated import style_packs

    document = style_packs.base_document(base_style)
    document.pop("presentation", None)
    tokens = json.loads((style_packs.STYLES / base_style / "tokens.json").read_text())
    return _json_digest({"document": document, "tokens": tokens})


def build_section_identity(
    style: Style,
    contract: SectionContract,
    input_: SectionInput,
    *,
    base_style: str = "magazine",
    engine_revision: str | None = None,
    renditions: tuple[RenditionMaterial, ...] | None = None,
) -> CompositionIdentity:
    """One closed identity over style, presentation, words, composition, materials and engine."""
    selected = contract.presentation
    style_digest = _json_digest(style.model_dump(mode="json", exclude={"presentation"}))
    frames_digest = _json_digest([frame.model_dump(mode="json") for frame in style.frames])
    pack = None
    if style.pack is not None:
        pack = CompositionStylePack(
            id=style.pack.id,
            version=style.pack.version,
            schema_version=style.pack.schema_version,
            digest=style.pack.digest,
            presentation_digest=presentation_digest(style.presentation, selected),
        )
    facts: list[PictureFactMaterial] = []
    for offer in sorted(input_.sources, key=lambda one: one.id):
        if offer.picture is None:
            continue
        url = (offer.picture.url or "").strip()
        if not url:
            continue
        record = offer.picture.facts
        facts.append(
            PictureFactMaterial(
                address_sha256=hashlib.sha256(url.encode("utf-8")).hexdigest(),
                facts_version=SCHEMA_VERSION,
                content_digest=record.content_hash or "",
                facts_digest=_json_digest(record.model_dump(mode="json")),
            )
        )
    facts.sort(key=lambda one: one.address_sha256)
    offers_document = input_.model_dump(mode="json")
    for offer in offers_document.get("sources", []):
        if offer.get("item_version_id") is None:
            offer.pop("item_version_id", None)
    section = CompositionSection(
        section_id=input_.id,
        contract_digest=_json_digest(contract.model_dump(mode="json")),
        sheet=selected.sheet if selected is not None else None,
        seed=input_.seed,
        mode=input_.mode,
        emphasis=input_.intent.emphasis,
        offers_digest=_json_digest(offers_document),
    )
    body = {
        "identity_version": 1,
        "composition_kind": "section",
        "style": {
            "name": style.name,
            "version": style.version,
            "base_style_digest": _base_style_digest(base_style),
            "merged_style_digest": style_digest,
            "pack": pack.model_dump(mode="json") if pack is not None else None,
            "frames_digest": frames_digest,
        },
        "presentation": {
            "presentation_digest": presentation_digest(style.presentation, selected),
            "words_digest": words_digest(style.labels),
        },
        "composition": {"section": section.model_dump(mode="json"), "editorial": None},
        "materials": {
            "picture_facts": [one.model_dump(mode="json") for one in facts],
            "renditions": (
                [one.model_dump(mode="json") for one in renditions]
                if renditions is not None
                else None
            ),
        },
        "engine": {
            "composition_version": f"curated/{SCHEMA_VERSION}",
            "plan_schema_version": PLAN_SCHEMA_VERSION,
            "renderer_version": RENDERER_VERSION,
            "engine_revision": engine_revision,
        },
    }
    digest = _json_digest(body)
    return CompositionIdentity.model_validate({**body, "identity_digest": digest})


def build_editorial_identity(
    style: Style,
    *,
    profile_id: str,
    config_digest: str,
    sources_digest: str,
    desks: tuple[str, ...],
    desks_digest: str | None,
    history_digest: str,
    pool_digest: str,
    refused_digest: str,
    topic_style: str | None,
    picture_facts: tuple[PictureFactMaterial, ...] = (),
    renditions: tuple[RenditionMaterial, ...] | None = None,
    base_style: str = "magazine",
    engine_revision: str | None = None,
) -> CompositionIdentity:
    """One closed editorial identity over style, presentation, frozen inputs and engine."""
    style_digest = _json_digest(style.model_dump(mode="json", exclude={"presentation"}))
    frames_digest = _json_digest([frame.model_dump(mode="json") for frame in style.frames])
    selected_presentation = presentation_digest(style.presentation, None)
    pack = None
    if style.pack is not None:
        pack = CompositionStylePack(
            id=style.pack.id,
            version=style.pack.version,
            schema_version=style.pack.schema_version,
            digest=style.pack.digest,
            presentation_digest=selected_presentation,
        )
    facts = sorted(picture_facts, key=lambda one: one.address_sha256)
    listed_renditions = (
        sorted(renditions, key=lambda one: one.digest) if renditions is not None else None
    )
    editorial = CompositionEditorial(
        profile_id=profile_id,
        config_digest=config_digest,
        sources_digest=sources_digest,
        desks=desks,
        desks_digest=desks_digest,
        history_digest=history_digest,
        pool_digest=pool_digest,
        refused_digest=refused_digest,
        topic_style=topic_style,
    )
    body = {
        "identity_version": 1,
        "composition_kind": "editorial",
        "style": {
            "name": style.name,
            "version": style.version,
            "base_style_digest": _base_style_digest(base_style),
            "merged_style_digest": style_digest,
            "pack": pack.model_dump(mode="json") if pack is not None else None,
            "frames_digest": frames_digest,
        },
        "presentation": {
            "presentation_digest": selected_presentation,
            "words_digest": words_digest(style.labels),
        },
        "composition": {
            "section": None,
            "editorial": editorial.model_dump(mode="json"),
        },
        "materials": {
            "picture_facts": [one.model_dump(mode="json") for one in facts],
            "renditions": (
                [one.model_dump(mode="json") for one in listed_renditions]
                if listed_renditions is not None
                else None
            ),
        },
        "engine": {
            "composition_version": f"curated/{SCHEMA_VERSION}",
            "plan_schema_version": PLAN_SCHEMA_VERSION,
            "renderer_version": RENDERER_VERSION,
            "engine_revision": engine_revision,
        },
    }
    digest = _json_digest(body)
    return CompositionIdentity.model_validate({**body, "identity_digest": digest})


def identity_body_digest(identity: CompositionIdentity) -> str:
    """Recompute the one digest a stranger checks without trusting the builder."""
    return _json_digest(identity.body())


__all__ = [
    "CHECK_NAMES",
    "REASON_CODES",
    "STAGE_NAMES",
    "CompositionEditorial",
    "CompositionEngine",
    "CompositionIdentity",
    "CompositionMaterials",
    "CompositionPart",
    "CompositionPresentation",
    "CompositionSection",
    "CompositionStyle",
    "CompositionStylePack",
    "PictureFactMaterial",
    "RenditionMaterial",
    "ReplayCheck",
    "ReplayReason",
    "ReplayReceipt",
    "ReplayScope",
    "ReplayStage",
    "build_editorial_identity",
    "build_section_identity",
    "identity_body_digest",
]
