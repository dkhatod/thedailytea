"""Shared ReplayReceipt v1 assembly and the cheap render-level receipt.

Render level verifies stored plan/wire/manifest bytes and the recorded recipe's
self-digest. It never composes and works for every stored edition, including rows
whose `replay_recipe` is NULL.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.composition_identity import (
    CHECK_NAMES,
    STAGE_NAMES,
    ReplayCheck,
    ReplayReason,
    ReplayReceipt,
    ReplayScope,
    ReplayStage,
    identity_body_digest,
)
from app.curated.contracts.edition_replay import ReplayRecipe, recipe_digest_of
from app.services.edition_artifacts import verify_edition_artifacts
from app.services.receipt_fingerprint import content_digest_of, shipped_assets_digest
from app.services.render_receipt_cache import render_receipt_cache

CheckState = Literal["pass", "fail", "skipped"]
ReceiptStatus = Literal["match", "diverged", "unavailable"]
StageState = Literal["pass", "fail", "skipped", "ran"]

_RENDER_ARTIFACT_CHECKS = ("plan", "wire", "manifest", "assets", "inclusions", "shipped")
_ROW_QUERY = text(
    "SELECT id, paper_id, number, local_date, composed_at, trigger, scheduled_slot,"
    " style_snapshot, source_snapshot, composition_version, plan_schema_version,"
    " renderer_version, artifact_manifest, replay_recipe,"
    " encode(sha256(convert_to(jsonb_build_array(id::text, paper_id::text,"
    " renderer_version, plan_schema_version, artifact_manifest, replay_recipe)::text,"
    " 'UTF8')), 'hex') AS row_digest"
    " FROM editions WHERE id = :e AND user_id = :u"
)
_CONTENT_DIGEST_QUERY = text(
    "SELECT"
    " encode(sha256(convert_to(coalesce(("
    " SELECT string_agg(frame_id || ':' ||"
    " encode(sha256(convert_to(page_plan::text, 'UTF8')), 'hex'), E'\\n'"
    ' ORDER BY frame_id COLLATE "C")'
    " FROM edition_page_plans WHERE edition_id = :e AND user_id = :u), ''),"
    " 'UTF8')), 'hex') AS plans_digest,"
    " encode(sha256(convert_to(coalesce(("
    " SELECT string_agg(frame_id || ':' || page_n::text || ':' ||"
    " encode(sha256(gzip), 'hex') || ':' || etag, E'\\n'"
    ' ORDER BY frame_id COLLATE "C", page_n)'
    " FROM edition_plan_wire WHERE edition_id = :e AND user_id = :u), ''),"
    " 'UTF8')), 'hex') AS wires_digest,"
    " encode(sha256(convert_to(coalesce(("
    " SELECT string_agg(ei.item_version_id::text || ':' || v.item_id::text || ':' ||"
    " i.source_id::text || ':' || ei.rundown_group || ':' || ei.position::text || ':' ||"
    " encode(sha256(convert_to(ei.reasons::text, 'UTF8')), 'hex'), E'\\n'"
    ' ORDER BY ei.rundown_group COLLATE "C", ei.position,'
    ' ei.item_version_id::text COLLATE "C", v.item_id::text COLLATE "C",'
    ' i.source_id::text COLLATE "C")'
    " FROM edition_items ei"
    " JOIN item_versions v ON v.id = ei.item_version_id AND v.user_id = ei.user_id"
    " JOIN items i ON i.id = v.item_id AND i.user_id = v.user_id"
    " WHERE ei.edition_id = :e AND ei.user_id = :u), ''),"
    " 'UTF8')), 'hex') AS inclusions_digest"
)


def dedupe_reasons(reasons: Sequence[ReplayReason]) -> tuple[ReplayReason, ...]:
    unique: list[ReplayReason] = []
    seen: set[tuple[str, tuple[tuple[str, object], ...]]] = set()
    for one in reasons:
        key = (str(one.code), tuple(sorted(one.params.items())))
        if key not in seen:
            seen.add(key)
            unique.append(one)
    return tuple(unique)


def build_receipt(
    *,
    level: Literal["render", "recipe"],
    status: ReceiptStatus,
    complete: bool,
    scope: ReplayScope,
    identity_digest: str | None,
    recipe_recorded: bool,
    states: Mapping[str, CheckState],
    stage_states: Mapping[str, StageState],
    reasons: Sequence[ReplayReason],
) -> ReplayReceipt:
    checks = tuple(
        ReplayCheck(name=name, state=states.get(name, "skipped")) for name in CHECK_NAMES
    )
    stages = tuple(
        ReplayStage(name=name, state=stage_states.get(name, "skipped")) for name in STAGE_NAMES
    )
    return ReplayReceipt(
        level=level,
        status=status,
        complete=complete,
        scope=scope,
        identity_digest=identity_digest,
        recipe_recorded=recipe_recorded,
        checks=checks,
        stages=stages,
        reasons=dedupe_reasons(reasons),
    )


def unavailable_receipt(
    *,
    level: Literal["render", "recipe"],
    recipe_recorded: bool,
    identity_digest: str | None,
    reasons: Sequence[ReplayReason],
    states: Mapping[str, CheckState] | None = None,
) -> ReplayReceipt:
    base: dict[str, CheckState] = dict.fromkeys(CHECK_NAMES, "skipped")
    if states:
        base.update(states)
    return build_receipt(
        level=level,
        status="unavailable",
        complete=False,
        scope=ReplayScope(selection_ran=False, ranking_ran=False, layout_ran="none"),
        identity_digest=identity_digest,
        recipe_recorded=recipe_recorded,
        states=base,
        stage_states=dict.fromkeys(STAGE_NAMES, "skipped"),
        reasons=reasons,
    )


async def read_edition_row(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID
) -> Mapping[str, Any] | None:
    result = await session.execute(_ROW_QUERY, {"e": edition_id, "u": user_id})
    found = result.mappings().one_or_none()
    return dict(found) if found is not None else None


def parse_recipe(payload: object) -> tuple[ReplayRecipe | None, ReplayReason | None]:
    try:
        recipe = ReplayRecipe.model_validate(payload)
    except Exception:
        return None, ReplayReason(code="recipe_invalid")
    if recipe.recipe_digest != recipe_digest_of(recipe):
        return None, ReplayReason(code="recipe_digest_mismatch")
    if recipe.identity.identity_digest != identity_body_digest(recipe.identity):
        return None, ReplayReason(code="recipe_invalid", params={"field": "identity_digest"})
    return recipe, None


async def read_content_digest(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID
) -> str:
    result = await session.execute(_CONTENT_DIGEST_QUERY, {"e": edition_id, "u": user_id})
    row = result.mappings().one()
    return content_digest_of(
        str(row["plans_digest"]), str(row["wires_digest"]), str(row["inclusions_digest"])
    )


async def render_receipt(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID
) -> ReplayReceipt | None:
    row = await read_edition_row(session, user_id=user_id, edition_id=edition_id)
    if row is None:
        return None
    cache_key: tuple[str, str, str] | None = None
    assets_digest = ""
    row_digest = row.get("row_digest")
    if isinstance(row_digest, str):
        cache_key = (str(user_id), str(edition_id), row_digest)
        assets_digest = shipped_assets_digest()
        entry = render_receipt_cache.lookup(cache_key)
        if entry is not None:
            if entry.assets_digest == assets_digest:
                content_digest = await read_content_digest(
                    session, user_id=user_id, edition_id=edition_id
                )
                if entry.content_digest == content_digest:
                    return entry.receipt
            render_receipt_cache.discard(cache_key)
    fingerprint_sink: dict[str, str] | None = {} if cache_key is not None else None
    report = await verify_edition_artifacts(
        session,
        user_id=user_id,
        edition_id=edition_id,
        row=row,
        fingerprint_sink=fingerprint_sink,
    )
    if report is None:
        return None
    states: dict[str, CheckState] = dict.fromkeys(CHECK_NAMES, "skipped")
    reasons: list[ReplayReason] = [ReplayReason(code="scope_render_only")]
    recipe_recorded = row["replay_recipe"] is not None
    identity_digest: str | None = None
    recipe_failed = False
    if row["replay_recipe"] is not None:
        recipe, error = parse_recipe(row["replay_recipe"])
        if error is not None or recipe is None:
            recipe_failed = True
            states["recipe"] = "fail"
            states["recipe_digest"] = "fail"
            reasons.append(error or ReplayReason(code="recipe_invalid"))
        else:
            states["recipe"] = "pass"
            states["recipe_digest"] = "pass"
            identity_digest = recipe.identity.identity_digest
    else:
        reasons.append(ReplayReason(code="recipe_unrecorded"))

    failures = report.get("failures")
    failure_list = failures if isinstance(failures, list) else []
    for check in _RENDER_ARTIFACT_CHECKS:
        states[check] = "pass"
    for failure in failure_list:
        if not isinstance(failure, Mapping):
            continue
        kind = str(failure.get("kind") or "")
        code = str(failure.get("code") or "")
        frame = failure.get("frame")
        page_n = failure.get("page_n")
        asset = failure.get("asset")
        if kind == "part":
            if page_n is not None or code in ("wire_mismatch", "wire_invalid", "etag_mismatch"):
                states["wire"] = "fail"
                reasons.append(
                    ReplayReason(
                        code="wire_differs",
                        params={
                            "frame": str(frame or ""),
                            "page_n": int(page_n) if isinstance(page_n, int) else -1,
                            "failure": code,
                        },
                    )
                )
            else:
                states["plan"] = "fail"
                reasons.append(
                    ReplayReason(
                        code="plan_differs",
                        params={"frame": str(frame or ""), "failure": code},
                    )
                )
        elif kind == "manifest":
            states["manifest"] = "fail"
            reasons.append(ReplayReason(code="manifest_differs", params={"failure": code}))
            if code in ("contracts_mismatch", "contracts_invalid", "renderer_unavailable"):
                states["engine"] = "fail"
                reasons.append(ReplayReason(code="engine_differs", params={"scope": "contracts"}))
        elif kind == "renderer":
            states["engine"] = "fail"
            reasons.append(ReplayReason(code="engine_differs", params={"scope": "renderer"}))
        elif kind == "inclusions":
            states["inclusions"] = "fail"
            reasons.append(ReplayReason(code="manifest_differs", params={"scope": "inclusions"}))
        elif kind in ("font", "licence", "style_asset", "pinned_asset"):
            states["assets"] = "fail"
            reasons.append(
                ReplayReason(
                    code="asset_missing",
                    params={"asset": str(asset or ""), "failure": code},
                )
            )
        else:
            states["manifest"] = "fail"
            reasons.append(
                ReplayReason(code="render_verify_failed", params={"kind": kind, "code": code})
            )
    report_failed = report.get("status") != "verified" or report.get("verified") is not True
    failed = (
        report_failed
        or recipe_failed
        or any(states[name] == "fail" for name in (*_RENDER_ARTIFACT_CHECKS, "engine"))
    )
    status: ReceiptStatus = "diverged" if failed else "match"
    stages: dict[str, StageState] = {
        "inputs": "skipped",
        "compose": "skipped",
        "fit": "skipped",
        "artifacts": "fail" if failed else "pass",
        "verify": "fail" if failed else "pass",
    }
    receipt = build_receipt(
        level="render",
        status=status,
        complete=True,
        scope=ReplayScope(selection_ran=False, ranking_ran=False, layout_ran="none"),
        identity_digest=identity_digest,
        recipe_recorded=recipe_recorded,
        states=states,
        stage_states=stages,
        reasons=reasons,
    )
    if cache_key is not None and fingerprint_sink is not None:
        content_digest = fingerprint_sink.get("content_digest")
        if content_digest is not None:
            render_receipt_cache.store(
                cache_key,
                content_digest=content_digest,
                assets_digest=assets_digest,
                receipt=receipt,
            )
    return receipt


__all__ = [
    "CheckState",
    "ReceiptStatus",
    "StageState",
    "build_receipt",
    "dedupe_reasons",
    "parse_recipe",
    "read_edition_row",
    "render_receipt",
    "unavailable_receipt",
]
