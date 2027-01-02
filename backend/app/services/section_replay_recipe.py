"""Recipe-level replay for a stored section edition: recompose from the frozen section."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any, cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.canonical import jcs_bytes
from app.curated.contracts.composition_identity import (
    CHECK_NAMES,
    ReplayReason,
    ReplayReceipt,
)
from app.curated.contracts.edition_replay import ReplayRecipe
from app.curated.flow.section_engine import compose_sections
from app.curated.identity import build_section_identity
from app.curated.style_packs import PACKS, pack_style, read_section_pack
from app.repositories.edition_pictures import EditionPictureRepo
from app.services.artifact_contract import sha256_digest, shipped_assets
from app.services.artifact_manifest import build_artifact_manifest, font_records
from app.services.artifact_verify import verify_shipped_assets
from app.services.curated_facts import load_plugin_declarations
from app.services.curated_recipe import renditions_from_rows
from app.services.edition_pictures import manifest_assets
from app.services.picture_fact_identity import frozen_picture_facts
from app.services.replay_finish import recipe_finish, stages_for, wire_rows_for_plans
from app.services.replay_materials import (
    attach_recipe_renditions,
    bound_rendition_address,
    compare_identity,
    load_materials,
    verify_recipe_renditions,
)
from app.services.replay_receipt import CheckState, unavailable_receipt
from app.services.section_recipe import build_section_input, section_rows


def _digest(value: object) -> str | None:
    if value is None:
        return None
    return sha256_digest(jcs_bytes(value))


def _reason(code: str, params: Mapping[str, Any] | None = None) -> ReplayReason:
    return ReplayReason.model_validate(
        {"code": code, "params": {str(key): value for key, value in (params or {}).items()}}
    )


async def _stored_plans(
    session: AsyncSession, *, edition_id: uuid.UUID, user_id: uuid.UUID
) -> dict[str, dict[str, object]]:
    result = await session.execute(
        text(
            "SELECT frame_id, page_plan FROM edition_page_plans"
            " WHERE edition_id = :e AND user_id = :u"
        ),
        {"e": edition_id, "u": user_id},
    )
    return {str(one["frame_id"]): dict(one["page_plan"]) for one in result.mappings()}


async def section_recipe_receipt(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
    row: Mapping[str, Any],
    recipe: ReplayRecipe,
    identity_digest: str,
    states: dict[str, CheckState],
    reasons: list[ReplayReason],
) -> ReplayReceipt:
    section = recipe.section
    edition_identity = recipe.edition_identity
    if section is None or edition_identity is None:
        return unavailable_receipt(
            level="recipe",
            recipe_recorded=True,
            identity_digest=identity_digest,
            reasons=[_reason("recipe_invalid", {"field": "composition"})],
        )
    picture_rows = await EditionPictureRepo(session, user_id=user_id).list(edition_id=edition_id)
    stored_plans_map = await _stored_plans(session, edition_id=edition_id, user_id=user_id)
    bindings = recipe.rendition_bindings
    recipe_renditions = recipe.identity.materials.renditions
    if bindings is None:
        stored_renditions = renditions_from_rows(picture_rows)
        now_renditions = (
            [one.model_dump(mode="json") for one in stored_renditions]
            if stored_renditions is not None
            else None
        )
        then_renditions = (
            [one.model_dump(mode="json") for one in recipe_renditions]
            if recipe_renditions is not None
            else None
        )
        if now_renditions != then_renditions:
            states["materials"] = "fail"
            reasons.append(_reason("rendition_digest_differs"))
        bound_address = bound_rendition_address(stored_plans_map)
        if bound_address is not None:
            states["materials"] = "fail"
            reasons.append(
                _reason(
                    "rendition_missing",
                    {"address_sha256": bound_address, "scope": "recipe_bindings"},
                )
            )
            return unavailable_receipt(
                level="recipe",
                recipe_recorded=True,
                identity_digest=identity_digest,
                reasons=reasons,
                states=states,
            )
    else:
        rendition_reasons, unavailable = verify_recipe_renditions(bindings, picture_rows)
        if unavailable:
            states["materials"] = "fail"
            reasons.extend(rendition_reasons)
            return unavailable_receipt(
                level="recipe",
                recipe_recorded=True,
                identity_digest=identity_digest,
                reasons=reasons,
                states=states,
            )
        if rendition_reasons:
            states["materials"] = "fail"
            reasons.extend(rendition_reasons)
        stored_renditions = renditions_from_rows(picture_rows)
        if not rendition_reasons:
            now_renditions = (
                [one.model_dump(mode="json") for one in stored_renditions]
                if stored_renditions is not None
                else None
            )
            then_renditions = (
                [one.model_dump(mode="json") for one in recipe_renditions]
                if recipe_renditions is not None
                else None
            )
            if now_renditions != then_renditions:
                states["materials"] = "fail"
                reasons.append(_reason("rendition_digest_differs"))

    stored_rows = await load_materials(
        session, user_id=user_id, materials=[offer.material() for offer in section.offers]
    )
    declarations = await load_plugin_declarations(session)
    frozen_facts = frozen_picture_facts(recipe.identity.materials.picture_facts)
    input_, issues = build_section_input(
        section,
        stored_rows,
        declarations=declarations,
        frozen_picture_facts=frozen_facts,
    )
    blocking = [issue for issue in issues if issue.blocking]
    if input_ is None or blocking:
        states["materials"] = "fail"
        for issue in issues:
            if issue.blocking:
                reasons.append(_reason(issue.code, issue.params))
        return unavailable_receipt(
            level="recipe",
            recipe_recorded=True,
            identity_digest=identity_digest,
            reasons=reasons,
            states=states,
        )
    for issue in issues:
        states["materials"] = "fail"
        reasons.append(_reason(issue.code, issue.params))

    style_name = recipe.identity.style.name
    try:
        manifest, contract, _preview = read_section_pack(PACKS / style_name)
        style = pack_style(PACKS / style_name)
    except Exception:
        states["style"] = "fail"
        states["sections"] = "fail"
        reasons.append(_reason("presentation_unavailable", {"style": style_name}))
        return recipe_finish(
            status="diverged",
            identity_digest=identity_digest,
            states=states,
            reasons=reasons,
            stages=stages_for(states),
        )

    recomputed_identity = build_section_identity(
        style,
        contract,
        input_,
        base_style=manifest.base_style,
        engine_revision=recipe.identity.engine.engine_revision,
        renditions=stored_renditions,
    )
    compare_identity(recomputed_identity, recipe.identity, states, reasons)
    if states.get("picture_facts") == "fail":
        return unavailable_receipt(
            level="recipe",
            recipe_recorded=True,
            identity_digest=identity_digest,
            reasons=reasons,
            states=states,
        )
    now_sec = recomputed_identity.composition.section
    then_sec = recipe.identity.composition.section
    if now_sec is None or then_sec is None:
        states["sections"] = "fail"
        reasons.append(_reason("recipe_invalid", {"field": "composition"}))
    else:
        if now_sec.contract_digest != then_sec.contract_digest or now_sec.sheet != then_sec.sheet:
            states["sections"] = "fail"
            reasons.append(_reason("contract_digest_differs"))
        if now_sec.offers_digest != then_sec.offers_digest:
            states["inputs"] = "fail"
            reasons.append(_reason("identity_digest_differs", {"scope": "inputs"}))

    try:
        results = compose_sections(
            style,
            contract,
            input_,
            frames=tuple(frame.frame_id for frame in style.frames),
            page_id=style.name,
            edition_id=edition_identity.edition_id,
        )
    except Exception:
        states["plan"] = "fail"
        reasons.append(_reason("presentation_unavailable", {"stage": "compose"}))
        return recipe_finish(
            status="diverged",
            identity_digest=identity_digest,
            states=states,
            reasons=reasons,
            stages=stages_for(states),
        )
    refused = [frame for frame, result in results.items() if result.refused or result.plan is None]
    if refused:
        states["plan"] = "fail"
        reasons.append(_reason("presentation_unavailable", {"frame": refused[0]}))
        return recipe_finish(
            status="diverged",
            identity_digest=identity_digest,
            states=states,
            reasons=reasons,
            stages=stages_for(states),
        )
    plan_docs = {
        frame: cast("dict[str, object]", result.plan.model_dump(mode="json"))
        for frame, result in results.items()
        if result.plan is not None
    }
    if bindings is not None:
        attach_recipe_renditions(plan_docs, bindings)
    for frame in sorted(set(plan_docs) | set(stored_plans_map)):
        if _digest(plan_docs.get(frame)) != _digest(stored_plans_map.get(frame)):
            states["plan"] = "fail"
            reasons.append(_reason("plan_differs", {"frame": frame}))

    recomputed_wires = {
        (str(one["frame_id"]), int(cast(int, one["page_n"]))): (
            cast(bytes, one["gzip"]),
            str(one["etag"]),
        )
        for one in wire_rows_for_plans(plan_docs)
    }
    stored_wire_rows = await session.execute(
        text(
            "SELECT frame_id, page_n, gzip, etag FROM edition_plan_wire"
            " WHERE edition_id = :e AND user_id = :u"
        ),
        {"e": edition_id, "u": user_id},
    )
    stored_wires = {
        (str(one["frame_id"]), int(cast(int, one["page_n"]))): (
            bytes(cast(bytes, one["gzip"])),
            str(one["etag"]),
        )
        for one in stored_wire_rows.mappings()
    }
    for key in sorted(set(recomputed_wires) | set(stored_wires)):
        expected = recomputed_wires.get(key)
        actual = stored_wires.get(key)
        if (
            expected is None
            or actual is None
            or expected[0] != actual[0]
            or expected[1] != actual[1]
        ):
            states["wire"] = "fail"
            reasons.append(_reason("wire_differs", {"frame": key[0], "page_n": key[1]}))

    edition_uuid = uuid.UUID(edition_identity.edition_id)
    item_rows, inclusions = section_rows(
        section, input_, results, edition_id=edition_uuid, user_id=user_id
    )
    wire_rows = [
        {"frame_id": frame, "page_n": page_n, "gzip": body, "etag": etag}
        for (frame, page_n), (body, etag) in sorted(recomputed_wires.items())
    ]
    picture_assets = manifest_assets(plan_docs, picture_rows)
    engine = recipe.identity.engine
    try:
        recomputed_manifest = build_artifact_manifest(
            edition={
                "id": edition_identity.edition_id,
                "paper_id": edition_identity.paper_id,
                "number": edition_identity.number,
                "local_date": edition_identity.local_date,
                "composed_at": edition_identity.composed_at,
                "trigger": edition_identity.trigger,
                "scheduled_slot": edition_identity.scheduled_slot,
            },
            style_snapshot=row["style_snapshot"],
            source_snapshot=row["source_snapshot"],
            composition_version=engine.composition_version,
            plan_schema_version=int(engine.plan_schema_version),
            renderer_version=engine.renderer_version,
            page_plans=plan_docs,
            wire_artifacts=wire_rows,
            fonts=font_records(style),
            item_rows=item_rows,
            inclusions=inclusions,
            picture_assets=picture_assets,
        )
    except Exception:
        recomputed_manifest = None
    stored_manifest = row["artifact_manifest"]
    if recomputed_manifest != stored_manifest:
        states["manifest"] = "fail"
        reasons.append(_reason("manifest_differs"))
        states["assets"] = "fail"
        states["inclusions"] = "fail"
        states["shipped"] = "fail"
    else:
        shipped_failures = verify_shipped_assets(stored_manifest, shipped_assets().root)
        if shipped_failures:
            states["shipped"] = "fail"
            reasons.append(
                _reason(
                    "asset_missing",
                    {
                        "asset": shipped_failures[0].asset or "shipped",
                        "failure": shipped_failures[0].code,
                    },
                )
            )
    return recipe_finish(
        status="diverged" if any(states[name] == "fail" for name in CHECK_NAMES) else "match",
        identity_digest=identity_digest,
        states=states,
        reasons=reasons,
        stages=stages_for(states),
    )


__all__ = ["section_recipe_receipt"]
