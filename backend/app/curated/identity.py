"""Composition identity builders: the compiler side over the pure identity contracts.

The models and digest owner live in `app.curated.contracts.composition_identity`; these
builders read the base style files through the pack loader (`app.curated.style_packs`), so
they live in the compiler package instead of the pure contracts package.
"""

from __future__ import annotations

import hashlib
import json

from .contracts.canonical import json_digest
from .contracts.common import SCHEMA_VERSION
from .contracts.composition_identity import (
    CompositionEditorial,
    CompositionIdentity,
    CompositionSection,
    CompositionStylePack,
    PictureFactMaterial,
    RenditionMaterial,
)
from .contracts.engine_versions import PLAN_SCHEMA_VERSION, RENDERER_VERSION
from .contracts.presentation import presentation_digest, words_digest
from .contracts.procedural_section import SectionContract, SectionInput
from .contracts.style import Style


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
