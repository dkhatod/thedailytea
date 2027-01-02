"""Recipe-level replay receipt: pure recomposition from the frozen recipe and stored rows."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.compose_families import compose_workers
from app.core.paywall import Verdict, classify, verdict
from app.curated.contracts.canonical import jcs_bytes
from app.curated.contracts.composition_identity import (
    CHECK_NAMES,
    ReplayReason,
    ReplayReceipt,
)
from app.curated.flow.furniture.end import goodbye_words
from app.curated.identity import build_editorial_identity
from app.curated.runtime import fanout as fanout_mod
from app.curated.styles import load_style
from app.repositories.edition_pictures import EditionPictureRepo
from app.services.artifact_contract import sha256_digest, shipped_assets
from app.services.artifact_manifest import build_artifact_manifest, font_records
from app.services.artifact_verify import verify_shipped_assets
from app.services.curated_compose import (
    CuratedComposeService,
    compose_plans,
    item_rows,
    stored_plans,
)
from app.services.curated_facts import load_plugin_declarations
from app.services.curated_recipe import (
    editorial_identity_args,
    engine_revision_for_publish,
    iso_utc,
    picture_facts_from_facts,
    renditions_from_rows,
    sha256_prefixed,
)
from app.services.edition_pictures import manifest_assets
from app.services.manifest_inclusions import inclusion_rows
from app.services.picture_fact_identity import frozen_picture_facts
from app.services.replay_finish import recipe_finish as _recipe_finish
from app.services.replay_finish import stages_for as _stages_for
from app.services.replay_finish import wire_rows_for_plans as _wire_rows
from app.services.replay_materials import (
    attach_recipe_renditions,
    bound_rendition_address,
    candidate,
    compare_identity,
    inputs_from_recipe,
    load_materials,
    material_error,
    verify_recipe_renditions,
)
from app.services.replay_receipt import (
    CheckState,
    parse_recipe,
    read_edition_row,
    unavailable_receipt,
)
from app.services.source_cap import cap_source_pool
from app.services.source_sections import style_for_followed_sources


def _digest(value: object) -> str | None:
    if value is None:
        return None
    return sha256_digest(jcs_bytes(value))


async def recipe_receipt(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID
) -> ReplayReceipt | None:
    row = await read_edition_row(session, user_id=user_id, edition_id=edition_id)
    if row is None:
        return None
    if row["replay_recipe"] is None:
        return unavailable_receipt(
            level="recipe",
            recipe_recorded=False,
            identity_digest=None,
            reasons=[ReplayReason(code="recipe_unrecorded")],
        )
    recipe, error = parse_recipe(row["replay_recipe"])
    if error is not None or recipe is None:
        check = "recipe_digest" if error and error.code == "recipe_digest_mismatch" else "recipe"
        states = dict.fromkeys(CHECK_NAMES, "skipped")
        states[check] = "fail"
        return unavailable_receipt(
            level="recipe",
            recipe_recorded=True,
            identity_digest=None,
            reasons=[error or ReplayReason(code="recipe_invalid")],
            states=states,
        )
    identity_digest = recipe.identity.identity_digest
    kind = recipe.identity.composition_kind
    if recipe.edition_identity is None or (
        (kind == "editorial" and recipe.editorial is None)
        or (kind == "section" and recipe.section is None)
    ):
        return unavailable_receipt(
            level="recipe",
            recipe_recorded=True,
            identity_digest=identity_digest,
            reasons=[ReplayReason(code="recipe_invalid", params={"field": "composition"})],
        )
    engine = recipe.identity.engine
    if engine.engine_revision is None:
        states = dict.fromkeys(CHECK_NAMES, "skipped")
        states["recipe"] = "pass"
        states["recipe_digest"] = "pass"
        states["engine"] = "fail"
        return unavailable_receipt(
            level="recipe",
            recipe_recorded=True,
            identity_digest=identity_digest,
            reasons=[ReplayReason(code="engine_revision_unrecorded")],
            states=states,
        )
    edition_identity = recipe.edition_identity
    expected_edition = {
        "edition_id": str(row["id"]),
        "paper_id": str(row["paper_id"]),
        "number": int(row["number"]),
        "local_date": row["local_date"].isoformat()
        if isinstance(row["local_date"], date)
        else str(row["local_date"]),
        "composed_at": iso_utc(row["composed_at"])
        if isinstance(row["composed_at"], datetime)
        else str(row["composed_at"]),
        "trigger": str(row["trigger"]),
        "scheduled_slot": iso_utc(row["scheduled_slot"])
        if isinstance(row["scheduled_slot"], datetime)
        else row["scheduled_slot"],
    }
    actual_edition = edition_identity.model_dump(mode="json", exclude={"pinned_timezone"})
    if actual_edition != expected_edition:
        return unavailable_receipt(
            level="recipe",
            recipe_recorded=True,
            identity_digest=identity_digest,
            reasons=[ReplayReason(code="recipe_invalid", params={"field": "edition_identity"})],
        )

    states: dict[str, CheckState] = dict.fromkeys(CHECK_NAMES, "skipped")
    for name in ("recipe", "recipe_digest"):
        states[name] = "pass"
    reasons: list[ReplayReason] = []
    if kind == "editorial":
        reasons.append(ReplayReason(code="scope_editorial_only"))
    for name in ("engine", "style", "presentation", "inputs", "materials", "picture_facts"):
        states[name] = "pass"
    for name in ("plan", "wire", "manifest", "assets", "inclusions", "shipped"):
        states[name] = "pass"

    if (
        engine.composition_version != str(row["composition_version"])
        or engine.plan_schema_version != int(row["plan_schema_version"])
        or engine.renderer_version != str(row["renderer_version"])
    ):
        states["engine"] = "fail"
        reasons.append(ReplayReason(code="engine_differs", params={"scope": "stored_row"}))
    current_revision = engine_revision_for_publish()
    if current_revision is not None and current_revision != engine.engine_revision:
        states["engine"] = "fail"
        reasons.append(
            ReplayReason(
                code="engine_revision_differs",
                params={
                    "recorded": str(engine.engine_revision),
                    "current": str(current_revision),
                },
            )
        )
    if sha256_prefixed(dict(row["style_snapshot"])) != recipe.frozen_layout_digest:
        states["manifest"] = "fail"
        reasons.append(ReplayReason(code="manifest_differs", params={"scope": "frozen_layout"}))
    if sha256_prefixed(dict(row["source_snapshot"])) != recipe.frozen_sources_digest:
        states["manifest"] = "fail"
        reasons.append(ReplayReason(code="manifest_differs", params={"scope": "frozen_sources"}))

    if kind == "section":
        from app.services.section_replay_recipe import section_recipe_receipt

        return await section_recipe_receipt(
            session,
            user_id=user_id,
            edition_id=edition_id,
            row=row,
            recipe=recipe,
            identity_digest=identity_digest,
            states=states,
            reasons=reasons,
        )
    editorial = recipe.editorial
    if editorial is None:
        return unavailable_receipt(
            level="recipe",
            recipe_recorded=True,
            identity_digest=identity_digest,
            reasons=[ReplayReason(code="recipe_invalid", params={"field": "composition"})],
        )
    all_materials = (*editorial.pool, *editorial.refused)
    stored_materials = await load_materials(session, user_id=user_id, materials=all_materials)
    for material in all_materials:
        failure = material_error(material, stored_materials.get(material.item_version_id))
        if failure is not None:
            states["materials"] = "fail"
            if failure.code == "input_version_missing":
                return unavailable_receipt(
                    level="recipe",
                    recipe_recorded=True,
                    identity_digest=identity_digest,
                    reasons=[ReplayReason(code="scope_editorial_only"), failure],
                    states=states,
                )
            reasons.append(failure)

    alias_by_source = {source.source_id: source.alias for source in editorial.sources}
    pool_candidates = []
    for material, expected_refused in (
        *((one, False) for one in editorial.pool),
        *((one, True) for one in editorial.refused),
    ):
        stored = stored_materials.get(material.item_version_id)
        if stored is None:
            continue
        alias = alias_by_source.get(material.source_id, "")
        material_candidate = candidate(material, stored, alias)
        printable = verdict(classify(material_candidate.payload)) is Verdict.PRINTABLE
        if printable == expected_refused:
            states["materials"] = "fail"
            reasons.append(
                ReplayReason(
                    code="material_differs",
                    params={
                        "item_version_id": material.item_version_id,
                        "scope": "classification",
                    },
                )
            )
        if printable:
            pool_candidates.append(material_candidate)

    picture_rows = await EditionPictureRepo(session, user_id=user_id).list(edition_id=edition_id)
    stored_plan_rows = await session.execute(
        text(
            "SELECT frame_id, page_plan FROM edition_page_plans"
            " WHERE edition_id = :e AND user_id = :u"
        ),
        {"e": edition_id, "u": user_id},
    )
    stored_plans_map: dict[str, dict[str, object]] = {
        str(one["frame_id"]): dict(one["page_plan"]) for one in stored_plan_rows.mappings()
    }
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
            reasons.append(ReplayReason(code="rendition_digest_differs"))
        bound_address = bound_rendition_address(stored_plans_map)
        if bound_address is not None:
            states["materials"] = "fail"
            reasons.append(
                ReplayReason(
                    code="rendition_missing",
                    params={"address_sha256": bound_address, "scope": "recipe_bindings"},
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
                reasons.append(ReplayReason(code="rendition_digest_differs"))

    style_name = recipe.identity.style.name
    try:
        base_style = load_style(style_name)
    except Exception:
        states["style"] = "fail"
        reasons.append(ReplayReason(code="presentation_unavailable", params={"style": style_name}))
        return _recipe_finish(
            status="diverged",
            identity_digest=identity_digest,
            states=states,
            reasons=reasons,
            stages=_stages_for(states),
        )
    style = style_for_followed_sources(
        base_style,
        editorial.topic_words,
        [source.desk for source in editorial.sources],
    )
    profile, sources, desks, history, editorial = inputs_from_recipe(recipe, user_id=user_id)
    service = CuratedComposeService(session, user_id=user_id, style_name=style_name)
    source_list = list(sources)
    candidates, capped = cap_source_pool(list(pool_candidates), source_list)
    plugin_ids = {
        source.source_id: source.plugin_id for source in sources if source.plugin_id is not None
    }
    declarations = await load_plugin_declarations(session)
    frozen_facts = frozen_picture_facts(recipe.identity.materials.picture_facts)
    facts, _left_out = await service.facts(
        candidates,
        source_list,
        plugin_ids=plugin_ids,
        declarations=declarations,
        frozen_picture_facts=frozen_facts,
    )
    source_by_item = {
        str(material_candidate.ref.item_id): str(material_candidate.source_id)
        for material_candidate in pool_candidates
    }
    capped_counts: dict[str, int] = {}
    for entry in capped:
        source_id = source_by_item.get(str(entry["item_id"]))
        if source_id is not None:
            capped_counts[source_id] = capped_counts.get(source_id, 0) + 1
    recomputed_facts = picture_facts_from_facts(facts, only=frozen_facts.keys())
    if recomputed_facts != recipe.identity.materials.picture_facts:
        states["materials"] = "fail"
        states["picture_facts"] = "fail"
        reasons.append(
            ReplayReason(code="picture_facts_differs", params={"scope": "derived_store"})
        )
        return unavailable_receipt(
            level="recipe",
            recipe_recorded=True,
            identity_digest=identity_digest,
            reasons=reasons,
            states=states,
        )
    identity_args = editorial_identity_args(editorial, recomputed_facts)
    recomputed_identity = build_editorial_identity(
        style,
        **identity_args,
        renditions=stored_renditions,
        base_style=style.name,
        engine_revision=engine.engine_revision,
    )
    compare_identity(recomputed_identity, recipe.identity, states, reasons)

    composed_at = cast(datetime, row["composed_at"])
    local_date = cast(date, row["local_date"])
    executor = fanout_mod.executor(compose_workers())
    try:
        variants = await service.editorial_set(
            profile=profile,
            now=composed_at,
            day=local_date,
            edition_id=uuid.UUID(edition_identity.edition_id),
            facts=facts,
            sources=source_list,
            capped=capped_counts,
            words_per_minute=style.words_per_minute,
            cut_rule=style.body_cut,
            style=style,
            executor=executor,
            memory=history,
            choices=desks,
        )
        goodbye = goodbye_words(profile.schedule, composed_at)
        plans = compose_plans(
            style=style,
            editorial=variants.variants[0].plan,
            facts=facts,
            goodbye=goodbye,
            variants=variants.variants,
            executor=executor,
        )
    except Exception:
        states["plan"] = "fail"
        reasons.append(ReplayReason(code="presentation_unavailable", params={"stage": "compose"}))
        return _recipe_finish(
            status="diverged",
            identity_digest=identity_digest,
            states=states,
            reasons=reasons,
            stages=_stages_for(states),
        )
    plan_docs: dict[str, dict[str, object]] = stored_plans(plans)
    if bindings is not None:
        attach_recipe_renditions(plan_docs, bindings)
    for frame in sorted(set(plan_docs) | set(stored_plans_map)):
        if _digest(plan_docs.get(frame)) != _digest(stored_plans_map.get(frame)):
            states["plan"] = "fail"
            reasons.append(ReplayReason(code="plan_differs", params={"frame": frame}))

    recomputed_wires = {
        (str(one["frame_id"]), int(cast(int, one["page_n"]))): (
            cast(bytes, one["gzip"]),
            str(one["etag"]),
        )
        for one in _wire_rows(plan_docs)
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
            reasons.append(
                ReplayReason(code="wire_differs", params={"frame": key[0], "page_n": key[1]})
            )

    edition_uuid = uuid.UUID(edition_identity.edition_id)
    rows = item_rows(edition_id=edition_uuid, user_id=user_id, plans=plans)
    inclusions = inclusion_rows(rows=rows, plans=plans)
    wire_rows = [
        {"frame_id": frame, "page_n": page_n, "gzip": body, "etag": etag}
        for (frame, page_n), (body, etag) in sorted(recomputed_wires.items())
    ]
    picture_assets = manifest_assets(plan_docs, picture_rows)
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
            item_rows=rows,
            inclusions=inclusions,
            picture_assets=picture_assets,
        )
    except Exception:
        recomputed_manifest = None
    stored_manifest = row["artifact_manifest"]
    if recomputed_manifest != stored_manifest:
        states["manifest"] = "fail"
        reasons.append(ReplayReason(code="manifest_differs"))
        states["assets"] = "fail"
        states["inclusions"] = "fail"
        states["shipped"] = "fail"
    else:
        shipped_failures = verify_shipped_assets(stored_manifest, shipped_assets().root)
        if shipped_failures:
            states["shipped"] = "fail"
            reasons.append(
                ReplayReason(
                    code="asset_missing",
                    params={
                        "asset": shipped_failures[0].asset or "shipped",
                        "failure": shipped_failures[0].code,
                    },
                )
            )
    return _recipe_finish(
        status="diverged" if any(states[name] == "fail" for name in CHECK_NAMES) else "match",
        identity_digest=identity_digest,
        states=states,
        reasons=reasons,
        stages=_stages_for(states),
    )


__all__ = ["recipe_receipt"]
