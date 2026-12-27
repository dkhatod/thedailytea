"""Material, identity and rendition helpers for recipe-level edition replay."""

from __future__ import annotations

import copy
import uuid
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.item_ref import ItemRef
from app.core.itemtime import parse_event_time
from app.curated.contracts.composition_identity import (
    CompositionIdentity,
    RenditionMaterial,
    ReplayReason,
)
from app.curated.contracts.edition_replay import RecipeEditorial, RecipeMaterial, ReplayRecipe
from app.repositories.curated_history import CuratedMemory
from app.repositories.edition_pool import PoolCandidate
from app.repositories.edition_sources import Source
from app.repositories.editions import Profile
from app.repositories.paper_section_choices import DeskChoice
from app.services.artifact_contract import sha256_digest
from app.services.curated_recipe import hex_digest, material_version_digest
from app.services.replay_receipt import CheckState


async def load_materials(
    session: AsyncSession, *, user_id: uuid.UUID, materials: Sequence[RecipeMaterial]
) -> dict[str, Mapping[str, Any]]:
    ids = [uuid.UUID(material.item_version_id) for material in materials]
    if not ids:
        return {}
    result = await session.execute(
        text(
            "SELECT v.id AS item_version_id, v.item_id, i.source_id, v.type, v.title,"
            " v.url, v.canonical_url, v.published_at, v.fetched_at, v.payload,"
            " v.content_hash, v.content_hash_version, i.created_at AS first_seen_at"
            " FROM item_versions v JOIN items i"
            "   ON i.id = v.item_id AND i.user_id = v.user_id"
            " WHERE v.user_id = :u AND v.id = ANY(CAST(:ids AS uuid[]))"
        ),
        {"u": user_id, "ids": ids},
    )
    return {str(row["item_version_id"]): dict(row) for row in result.mappings()}


def material_error(material: RecipeMaterial, row: Mapping[str, Any] | None) -> ReplayReason | None:
    if row is None:
        return ReplayReason(
            code="input_version_missing",
            params={"item_version_id": material.item_version_id},
        )
    content_hash = hex_digest(row["content_hash"])
    if (
        str(row["item_id"]) != material.item_id
        or str(row["source_id"]) != material.source_id
        or str(row["type"]) != material.kind
        or content_hash != material.content_hash
        or int(row["content_hash_version"]) != material.content_hash_version
    ):
        return ReplayReason(
            code="material_differs",
            params={"item_version_id": material.item_version_id},
        )
    digest = material_version_digest(
        item_id=row["item_id"],
        item_version_id=row["item_version_id"],
        source_id=row["source_id"],
        kind=row["type"],
        title=row["title"],
        url=row["url"],
        canonical_url=row["canonical_url"],
        published_at=row["published_at"],
        first_seen_at=row["first_seen_at"],
        payload=row["payload"],
        content_hash=content_hash,
        content_hash_version=int(row["content_hash_version"]),
    )
    if digest != material.version_digest:
        return ReplayReason(
            code="material_differs",
            params={"item_version_id": material.item_version_id},
        )
    return None


def candidate(material: RecipeMaterial, row: Mapping[str, Any], alias: str) -> PoolCandidate:
    payload = row["payload"] if isinstance(row["payload"], dict) else {}
    return PoolCandidate(
        ref=ItemRef(
            item_id=row["item_id"],
            item_version_id=row["item_version_id"],
            canonical_url=row["canonical_url"],
            published_at=row["published_at"],
            first_seen_at=row["first_seen_at"],
            source_alias=alias,
            kind=str(row["type"]),
            event_at=parse_event_time(str(row["type"]), payload),
        ),
        source_id=row["source_id"],
        item_type=str(row["type"]),
        title=row["title"],
        url=row["url"],
        payload=payload,
        content_hash=bytes(row["content_hash"]),
        content_hash_version=int(row["content_hash_version"]),
    )


def inputs_from_recipe(
    recipe: ReplayRecipe, *, user_id: uuid.UUID
) -> tuple[Profile, tuple[Source, ...], tuple[DeskChoice, ...], CuratedMemory, RecipeEditorial]:
    editorial = recipe.editorial
    if editorial is None or recipe.edition_identity is None:
        raise ValueError("an editorial recipe states its frozen inputs")
    profile = Profile(
        id=uuid.UUID(editorial.profile.id),
        user_id=user_id,
        name=editorial.profile.name,
        schedule=dict(editorial.profile.schedule),
    )
    sources = tuple(
        Source(
            source_id=uuid.UUID(source.source_id),
            name=source.name,
            alias=source.alias,
            priority=source.priority,
            tags=tuple(source.tags),
            plugin_id=source.plugin_id,
            desk=source.desk,
            treatment=source.treatment,
            stated_name=source.stated_name,
        )
        for source in editorial.sources
    )
    desks = tuple(
        DeskChoice(
            desk_id=desk.desk_id,
            room=desk.room,
            hidden=desk.hidden,
            position=desk.position,
            name=desk.name,
            parent_desk_id=desk.parent_desk_id,
            cloth=desk.cloth,
        )
        for desk in editorial.desks
    )
    history = CuratedMemory(
        featured={
            one.item_id: date.fromisoformat(one.local_date) for one in editorial.history.featured
        },
        opened=frozenset(editorial.history.opened),
    )
    return profile, sources, desks, history, editorial


def compare_identity(
    now: CompositionIdentity,
    then: CompositionIdentity,
    states: dict[str, CheckState],
    reasons: list[ReplayReason],
) -> None:
    if now.engine != then.engine:
        states["engine"] = "fail"
        reasons.append(ReplayReason(code="engine_differs"))
    if now.style.name != then.style.name or now.style.version != then.style.version:
        states["style"] = "fail"
        reasons.append(ReplayReason(code="style_digest_differs", params={"field": "name_version"}))
    if (
        now.style.base_style_digest != then.style.base_style_digest
        or now.style.merged_style_digest != then.style.merged_style_digest
        or now.style.frames_digest != then.style.frames_digest
    ):
        states["style"] = "fail"
        reasons.append(ReplayReason(code="style_digest_differs"))
    now_pack = now.style.pack.model_dump(mode="json") if now.style.pack else None
    then_pack = then.style.pack.model_dump(mode="json") if then.style.pack else None
    if now_pack != then_pack:
        states["style"] = "fail"
        if (now_pack or {}).get("digest") != (then_pack or {}).get("digest"):
            reasons.append(ReplayReason(code="pack_digest_differs"))
        if (now_pack or {}).get("presentation_digest") != (then_pack or {}).get(
            "presentation_digest"
        ):
            reasons.append(ReplayReason(code="presentation_digest_differs"))
    if now.presentation.presentation_digest != then.presentation.presentation_digest:
        states["presentation"] = "fail"
        reasons.append(ReplayReason(code="presentation_digest_differs"))
    if now.presentation.words_digest != then.presentation.words_digest:
        states["presentation"] = "fail"
        reasons.append(ReplayReason(code="words_digest_differs"))
    if now.composition != then.composition:
        states["inputs"] = "fail"
        reasons.append(ReplayReason(code="identity_digest_differs", params={"scope": "inputs"}))
    now_facts = [one.model_dump(mode="json") for one in now.materials.picture_facts]
    then_facts = [one.model_dump(mode="json") for one in then.materials.picture_facts]
    if now_facts != then_facts:
        states["materials"] = "fail"
        states["picture_facts"] = "fail"
        reasons.append(ReplayReason(code="picture_facts_differs"))
    now_renditions = (
        [one.model_dump(mode="json") for one in now.materials.renditions]
        if now.materials.renditions is not None
        else None
    )
    then_renditions = (
        [one.model_dump(mode="json") for one in then.materials.renditions]
        if then.materials.renditions is not None
        else None
    )
    if now_renditions != then_renditions:
        states["materials"] = "fail"
        reasons.append(ReplayReason(code="rendition_digest_differs"))
    if now.identity_digest != then.identity_digest:
        reasons.append(ReplayReason(code="identity_digest_differs"))


def attach_renditions(
    recomputed: Mapping[str, Mapping[str, object]],
    stored: Mapping[str, Mapping[str, object]],
    allowed: Sequence[RenditionMaterial] | None,
) -> None:
    """Copy only recipe-verified edition-bound rendition attachments onto a recomposition."""
    allowed_rows = set()
    allowed_sources = set()
    if allowed is not None:
        for one in allowed:
            allowed_rows.add((one.digest, one.source_digest, one.transform))
            allowed_sources.add(one.source_digest)
    by_locator: dict[str, tuple[dict[str, object], tuple[object, ...]]] = {}
    for document in stored.values():
        pages = document.get("pages")
        for page in pages if isinstance(pages, list) else []:
            if not isinstance(page, dict):
                continue
            primitives = page.get("primitives")
            for primitive in primitives if isinstance(primitives, list) else []:
                if not isinstance(primitive, dict) or primitive.get("type") != "picture":
                    continue
                locator = primitive.get("src")
                rendition = primitive.get("picture_rendition")
                if not isinstance(locator, str) or not isinstance(rendition, dict):
                    continue
                state = rendition.get("state")
                if state == "stored":
                    if (
                        str(rendition.get("digest")),
                        str(rendition.get("source_digest")),
                        str(rendition.get("transform")),
                    ) not in allowed_rows:
                        continue
                elif state == "missing":
                    if (
                        str(rendition.get("source_digest")) not in allowed_sources
                        or rendition.get("transform") is not None
                    ):
                        continue
                else:
                    continue
                scale = primitive.get("picture_scale")
                values = scale.get("reasons") if isinstance(scale, Mapping) else None
                rendition_reasons = tuple(
                    one
                    for one in (values if isinstance(values, list) else [])
                    if isinstance(one, Mapping)
                    and str(one.get("code", "")).startswith("art.rendition")
                )
                by_locator[sha256_digest(locator.encode("utf-8"))] = (
                    copy.deepcopy(rendition),
                    rendition_reasons,
                )
    for document in recomputed.values():
        pages = document.get("pages")
        for page in pages if isinstance(pages, list) else []:
            if not isinstance(page, dict):
                continue
            primitives = page.get("primitives")
            for primitive in primitives if isinstance(primitives, list) else []:
                if not isinstance(primitive, dict) or primitive.get("type") != "picture":
                    continue
                locator = primitive.get("src")
                if not isinstance(locator, str):
                    continue
                found = by_locator.get(sha256_digest(locator.encode("utf-8")))
                if found is None:
                    continue
                rendition, rendition_reasons = found
                primitive["picture_rendition"] = copy.deepcopy(rendition)
                if rendition_reasons:
                    scale = primitive.get("picture_scale")
                    if isinstance(scale, dict):
                        existing = list(scale.get("reasons") or [])
                        codes = {
                            (one.get("code"), str(one.get("params")))
                            for one in existing
                            if isinstance(one, Mapping)
                        }
                        for one in rendition_reasons:
                            if (
                                isinstance(one, Mapping)
                                and (
                                    one.get("code"),
                                    str(one.get("params")),
                                )
                                not in codes
                            ):
                                existing.append(copy.deepcopy(one))
                        scale["reasons"] = existing


__all__ = [
    "attach_renditions",
    "candidate",
    "compare_identity",
    "inputs_from_recipe",
    "load_materials",
    "material_error",
]
