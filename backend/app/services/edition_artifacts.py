"""Opening and verifying a stored edition's frozen artifacts.

Ownership comes first in one scoped query. A strict v1 manifest is bound to its
stored edition row and checked against stored JSONB, wire bytes and shipped
files; owned failures are typed 503, never a silent recompose or a 404.
"""

from __future__ import annotations

import json
import uuid
import zlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import NoReturn, cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.repositories.page_plans import EditionPagePlanRepo
from app.repositories.plan_wire import EditionPlanWireRepo
from app.services.artifact_contract import (
    RendererUnsupported,
    ShippedAssets,
    ensure_renderer_supported,
    shipped_assets,
)
from app.services.artifact_verify import (
    Failure,
    check_contracts,
    check_edition_binding,
    check_manifest,
    part_lookup,
    verify_inclusions,
    verify_native_fonts,
    verify_pinned_assets,
    verify_plan_bytes,
    verify_shipped_assets,
    verify_wire_bytes,
    verify_wire_plan_correspondence,
)
from app.services.reader_plan import (
    etag_for,
    json_bytes,
    plan_envelope_bytes,
    reader_plan,
    slice_plan,
)
from app.services.receipt_fingerprint import (
    content_digest_of,
    inclusions_content_digest,
    plans_content_digest,
    wires_content_digest,
)

_ROW_QUERY = text(
    "SELECT id, paper_id, renderer_version, plan_schema_version, artifact_manifest, page_count"
    " FROM editions WHERE id = :id AND user_id = :u"
)

MAX_IDENTITY_BYTES = 64 * 1024 * 1024


def _inflate_wire(payload: bytes) -> bytes | None:
    decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        body = decompressor.decompress(payload, MAX_IDENTITY_BYTES + 1)
        if len(body) > MAX_IDENTITY_BYTES or decompressor.unconsumed_tail:
            return None
        if not decompressor.eof or decompressor.unused_data:
            return None
        tail = decompressor.flush()
    except zlib.error:
        return None
    if len(body) + len(tail) > MAX_IDENTITY_BYTES:
        return None
    return body + tail


class EditionManifestInvalid(AppError):
    code = "edition_manifest_invalid"
    http_status = 503


class EditionArtifactUnavailable(AppError):
    code = "edition_artifact_unavailable"
    http_status = 503


class EditionRendererUnavailable(AppError):
    code = "edition_renderer_unavailable"
    http_status = 503


@dataclass(frozen=True)
class OpenedEdition:
    edition_id: uuid.UUID
    user_id: uuid.UUID
    renderer_version: str
    plan_schema_version: int
    manifest: Mapping[str, object]


def _row_int(value: object) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise EditionManifestInvalid()
    return value


async def _read_row(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID
) -> Mapping[str, object] | None:
    result = await session.execute(_ROW_QUERY, {"id": edition_id, "u": user_id})
    row = result.mappings().one_or_none()
    return dict(row) if row is not None else None


def _raise_failure(failure: Failure) -> NoReturn:
    if failure.kind == "renderer":
        raise EditionRendererUnavailable()
    if failure.kind == "manifest":
        raise EditionManifestInvalid()
    raise EditionArtifactUnavailable()


async def open_edition(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
    assets_root: ShippedAssets | None = None,
    pinned_resolver: Callable[[str], bytes | None] | None = None,
    row: Mapping[str, object] | None = None,
) -> OpenedEdition | None:
    if row is None:
        loaded = await _read_row(session, user_id=user_id, edition_id=edition_id)
        if loaded is None:
            return None
        row = loaded
    renderer = str(row["renderer_version"])
    schema = _row_int(row["plan_schema_version"])
    try:
        ensure_renderer_supported(renderer, schema)
    except RendererUnsupported as error:
        raise EditionRendererUnavailable() from error
    validated, failures = check_manifest(row["artifact_manifest"])
    if validated is None:
        _raise_failure(failures[0])
    failures = check_contracts(validated, renderer_version=renderer, plan_schema_version=schema)
    if failures:
        _raise_failure(failures[0])
    failures = check_edition_binding(validated, edition_id=row["id"], paper_id=row["paper_id"])
    if failures:
        _raise_failure(failures[0])
    assets = assets_root or shipped_assets()
    failures = verify_shipped_assets(validated, assets.root)
    if failures:
        _raise_failure(failures[0])
    failures = verify_pinned_assets(validated, pinned_resolver)
    if failures:
        _raise_failure(failures[0])
    return OpenedEdition(
        edition_id=edition_id,
        user_id=user_id,
        renderer_version=renderer,
        plan_schema_version=schema,
        manifest=validated,
    )


async def verified_plan(
    session: AsyncSession, opened: OpenedEdition, frame_id: str
) -> dict[str, object] | None:
    plan = await EditionPagePlanRepo(session, user_id=opened.user_id).read(
        edition_id=opened.edition_id, frame_id=frame_id
    )
    lookup = part_lookup(opened.manifest)
    part = lookup.get(("plan", frame_id, -1))
    if plan is None:
        if part is not None:
            raise EditionArtifactUnavailable()
        return None
    if part is None:
        raise EditionManifestInvalid()
    failures = verify_plan_bytes(part, plan)
    if failures:
        raise EditionArtifactUnavailable()
    return plan


async def verified_plan_slice(
    session: AsyncSession,
    opened: OpenedEdition,
    *,
    frame_id: str,
    page: int | None,
) -> tuple[dict[str, object], bytes, str] | None:
    plan = await verified_plan(session, opened, frame_id)
    if plan is None:
        return None
    sliced = slice_plan(reader_plan(plan), page)
    if sliced is None:
        return None
    body = json_bytes(sliced)
    return sliced, body, etag_for(body)


async def _read_bound_wire(
    session: AsyncSession,
    opened: OpenedEdition,
    *,
    frame_id: str,
    page_n: int,
) -> tuple[bytes, str] | None:
    stored = await EditionPlanWireRepo(session, user_id=opened.user_id).read_wire(
        edition_id=opened.edition_id, frame_id=frame_id, page_n=page_n
    )
    part = part_lookup(opened.manifest).get(("wire", frame_id, page_n))
    if stored is None:
        if part is not None:
            raise EditionArtifactUnavailable()
        return None
    if part is None:
        raise EditionManifestInvalid()
    failures = verify_wire_bytes(part, stored[0], stored[1])
    if failures:
        raise EditionArtifactUnavailable()
    return stored


async def verified_wire(
    session: AsyncSession,
    opened: OpenedEdition,
    *,
    frame_id: str,
    page_n: int,
) -> tuple[bytes, str] | None:
    """The stored precompressed slice once its manifest descriptor proves it."""
    return await _read_bound_wire(session, opened, frame_id=frame_id, page_n=page_n)


async def verified_identity_plan(
    session: AsyncSession,
    opened: OpenedEdition,
    *,
    frame_id: str,
    page: int | None,
) -> tuple[bytes, str] | None:
    """The canonical page-plan slice, inflated from its manifest-bound wire row."""
    page_n = 0 if page is None else page
    stored = await _read_bound_wire(session, opened, frame_id=frame_id, page_n=page_n)
    if stored is None:
        legacy = await verified_plan_slice(session, opened, frame_id=frame_id, page=page)
        return None if legacy is None else (legacy[1], legacy[2])
    body = _inflate_wire(stored[0])
    if body is None:
        raise EditionArtifactUnavailable()
    return body, etag_for(body)


async def verified_plan_envelope(
    session: AsyncSession,
    opened: OpenedEdition,
    *,
    edition_id: uuid.UUID,
    frame_id: str,
    page: int | None,
) -> tuple[bytes, str] | None:
    """The canonical `/plan` envelope spliced around canonical page-plan bytes."""
    identity = await verified_identity_plan(session, opened, frame_id=frame_id, page=page)
    if identity is None:
        return None
    try:
        body = plan_envelope_bytes(str(edition_id), frame_id, identity[0])
    except ValueError as error:
        raise EditionArtifactUnavailable() from error
    return body, etag_for(body)


async def verify_edition_artifacts(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
    assets_root: ShippedAssets | None = None,
    pinned_resolver: Callable[[str], bytes | None] | None = None,
    row: Mapping[str, object] | None = None,
    fingerprint_sink: dict[str, str] | None = None,
) -> dict[str, object] | None:
    if row is None:
        loaded = await _read_row(session, user_id=user_id, edition_id=edition_id)
        if loaded is None:
            return None
        row = loaded
    renderer = str(row["renderer_version"])
    schema = _row_int(row["plan_schema_version"])
    report: dict[str, object] = {
        "edition_id": str(edition_id),
        "status": "failed",
        "verified": False,
        "manifest_digest": None,
        "retention_mode": None,
        "counts": {},
        "failures": [],
    }
    validated, failures = check_manifest(row["artifact_manifest"])
    if validated is None:
        report["failures"] = [failure.as_dict() for failure in failures]
        return report
    report["manifest_digest"] = validated.get("manifest_digest")
    retention = validated.get("retention")
    if isinstance(retention, Mapping):
        report["retention_mode"] = retention.get("mode")
    all_failures: list[Failure] = []
    all_failures.extend(
        check_contracts(validated, renderer_version=renderer, plan_schema_version=schema)
    )
    all_failures.extend(
        check_edition_binding(validated, edition_id=row["id"], paper_id=row["paper_id"])
    )
    parts = validated.get("parts")
    part_list = (
        [part for part in parts if isinstance(part, Mapping)] if isinstance(parts, list) else []
    )
    lookup = part_lookup(validated)
    plan_fingerprint_rows: list[tuple[str, str]] = []
    if fingerprint_sink is None:
        plans_rows = await session.execute(
            text(
                "SELECT frame_id, page_plan FROM edition_page_plans"
                " WHERE edition_id = :e AND user_id = :u"
            ),
            {"e": edition_id, "u": user_id},
        )
        plans = {
            str(r["frame_id"]): r["page_plan"]
            for r in plans_rows.mappings()
            if isinstance(r["page_plan"], Mapping)
        }
    else:
        plans_rows = await session.execute(
            text(
                "SELECT frame_id, page_plan::text AS page_plan_text FROM edition_page_plans"
                " WHERE edition_id = :e AND user_id = :u"
            ),
            {"e": edition_id, "u": user_id},
        )
        plans = {}
        for plan_row in plans_rows.mappings():
            frame = str(plan_row["frame_id"])
            raw_plan = str(plan_row["page_plan_text"])
            plan_fingerprint_rows.append((frame, raw_plan))
            parsed = json.loads(raw_plan)
            if isinstance(parsed, Mapping):
                plans[frame] = parsed
    wire_rows = await session.execute(
        text(
            "SELECT frame_id, page_n, gzip, etag FROM edition_plan_wire"
            " WHERE edition_id = :e AND user_id = :u"
        ),
        {"e": edition_id, "u": user_id},
    )
    stored_wires = [dict(r) for r in wire_rows.mappings()]
    wires = {
        (str(r["frame_id"]), int(r["page_n"])): (bytes(r["gzip"]), str(r["etag"]))
        for r in stored_wires
    }
    wire_fingerprint_rows: list[tuple[str, int, bytes, str]] = []
    if fingerprint_sink is not None:
        wire_fingerprint_rows = [
            (str(r["frame_id"]), int(r["page_n"]), bytes(r["gzip"]), str(r["etag"]))
            for r in stored_wires
        ]
    for part in part_list:
        role = part.get("role")
        frame = str(part.get("frame"))
        if role == "plan":
            plan = plans.get(frame)
            if plan is None:
                all_failures.append(Failure("part", "missing", frame=frame))
            else:
                all_failures.extend(verify_plan_bytes(part, plan))
        elif role == "wire":
            page_n = part.get("page_n")
            key = (frame, int(page_n)) if isinstance(page_n, int) else (frame, -1)
            wire = wires.get(key)
            if wire is None:
                all_failures.append(
                    Failure("part", "missing", frame=frame, page_n=key[1] if key[1] >= 0 else None)
                )
            else:
                all_failures.extend(verify_wire_bytes(part, wire[0], wire[1]))
    for frame in plans:
        if ("plan", frame, -1) not in lookup:
            all_failures.append(Failure("part", "extra_plan", frame=frame))
    for frame, page_n in wires:
        if ("wire", frame, page_n) not in lookup:
            all_failures.append(Failure("part", "extra_wire", frame=frame, page_n=page_n))
    all_failures.extend(
        verify_wire_plan_correspondence(plans, cast("Sequence[Mapping[str, object]]", stored_wires))
    )
    assets = assets_root or shipped_assets()
    all_failures.extend(verify_shipped_assets(validated, assets.root))
    all_failures.extend(verify_native_fonts(validated, plans))
    all_failures.extend(verify_pinned_assets(validated, pinned_resolver))
    inclusion_fingerprint_rows: list[tuple[str, str, str, str, int, str]] = []
    if fingerprint_sink is None:
        inclusion_rows = await session.execute(
            text(
                "SELECT ei.item_version_id, v.item_id, i.source_id, ei.rundown_group,"
                " ei.position, ei.reasons FROM edition_items ei"
                " JOIN item_versions v ON v.id = ei.item_version_id AND v.user_id = ei.user_id"
                " JOIN items i ON i.id = v.item_id AND i.user_id = v.user_id"
                " WHERE ei.edition_id = :e AND ei.user_id = :u"
            ),
            {"e": edition_id, "u": user_id},
        )
        stored_inclusions: list[Mapping[str, object]] = [dict(r) for r in inclusion_rows.mappings()]
    else:
        inclusion_rows = await session.execute(
            text(
                "SELECT ei.item_version_id, v.item_id, i.source_id, ei.rundown_group,"
                " ei.position, ei.reasons::text AS reasons_text FROM edition_items ei"
                " JOIN item_versions v ON v.id = ei.item_version_id AND v.user_id = ei.user_id"
                " JOIN items i ON i.id = v.item_id AND i.user_id = v.user_id"
                " WHERE ei.edition_id = :e AND ei.user_id = :u"
            ),
            {"e": edition_id, "u": user_id},
        )
        stored_inclusions = []
        for inclusion_row in inclusion_rows.mappings():
            reasons_text = str(inclusion_row["reasons_text"])
            stored_inclusions.append(
                {
                    "item_version_id": str(inclusion_row["item_version_id"]),
                    "item_id": str(inclusion_row["item_id"]),
                    "source_id": str(inclusion_row["source_id"]),
                    "rundown_group": str(inclusion_row["rundown_group"]),
                    "position": int(inclusion_row["position"]),
                    "reasons": json.loads(reasons_text),
                }
            )
            inclusion_fingerprint_rows.append(
                (
                    str(inclusion_row["item_version_id"]),
                    str(inclusion_row["item_id"]),
                    str(inclusion_row["source_id"]),
                    str(inclusion_row["rundown_group"]),
                    int(inclusion_row["position"]),
                    reasons_text,
                )
            )
    all_failures.extend(verify_inclusions(validated, stored_inclusions))
    if fingerprint_sink is not None:
        fingerprint_sink["content_digest"] = content_digest_of(
            plans_content_digest(plan_fingerprint_rows),
            wires_content_digest(wire_fingerprint_rows),
            inclusions_content_digest(inclusion_fingerprint_rows),
        )
    fonts = validated.get("fonts")
    style_assets = validated.get("style_assets")
    asset_rows = validated.get("assets")
    inclusions = validated.get("inclusions")
    asset_list = (
        [a for a in asset_rows if isinstance(a, Mapping)] if isinstance(asset_rows, list) else []
    )
    report["counts"] = {
        "parts": len(part_list),
        "plans": sum(1 for p in part_list if p.get("role") == "plan"),
        "wires": sum(1 for p in part_list if p.get("role") == "wire"),
        "fonts": len(fonts) if isinstance(fonts, list) else 0,
        "style_assets": len(style_assets) if isinstance(style_assets, list) else 0,
        "assets_total": len(asset_list),
        "assets_pinned": sum(1 for a in asset_list if a.get("required") is True),
        "assets_reference_only": sum(1 for a in asset_list if a.get("reference_only") is True),
        "inclusions": len(inclusions) if isinstance(inclusions, list) else 0,
    }
    report["failures"] = [failure.as_dict() for failure in all_failures]
    report["verified"] = not all_failures
    report["status"] = "verified" if not all_failures else "failed"
    return report


async def provenance_view(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID
) -> dict[str, object] | None:
    row = await _read_row(session, user_id=user_id, edition_id=edition_id)
    if row is None:
        return None
    manifest = row["artifact_manifest"]
    validated, failures = check_manifest(manifest)
    if validated is None:
        raise EditionManifestInvalid()
    failures = check_contracts(
        validated,
        renderer_version=row["renderer_version"],
        plan_schema_version=row["plan_schema_version"],
    )
    failures.extend(
        check_edition_binding(validated, edition_id=row["id"], paper_id=row["paper_id"])
    )
    if failures:
        _raise_failure(failures[0])
    inclusions_raw = validated.get("inclusions")
    inclusions = (
        [i for i in inclusions_raw if isinstance(i, Mapping)]
        if isinstance(inclusions_raw, list)
        else []
    )
    version_ids = [uuid.UUID(str(item["item_version_id"])) for item in inclusions]
    source_ids = sorted({uuid.UUID(str(item["source_id"])) for item in inclusions})
    versions: dict[str, Mapping[str, object]] = {}
    runs: set[int] = set()
    if version_ids:
        result = await session.execute(
            text(
                "SELECT v.id, v.item_id, v.source_run_id, i.source_id"
                " FROM item_versions v JOIN items i"
                " ON i.id = v.item_id AND i.user_id = v.user_id"
                " WHERE v.user_id = :u AND v.id = ANY(CAST(:ids AS uuid[]))"
            ),
            {"u": user_id, "ids": version_ids},
        )
        for r in result.mappings():
            versions[str(r["id"])] = dict(r)
            if r["source_run_id"] is not None:
                runs.add(int(r["source_run_id"]))
    known_sources: set[str] = set()
    if source_ids:
        result = await session.execute(
            text("SELECT id FROM sources WHERE user_id = :u AND id = ANY(CAST(:ids AS uuid[]))"),
            {"u": user_id, "ids": source_ids},
        )
        known_sources = {str(r[0]) for r in result.all()}
    known_runs: set[int] = set()
    if runs:
        result = await session.execute(
            text(
                "SELECT id FROM source_runs WHERE user_id = :u AND id = ANY(CAST(:ids AS bigint[]))"
            ),
            {"u": user_id, "ids": sorted(runs)},
        )
        known_runs = {int(r[0]) for r in result.all()}
    items: list[dict[str, object]] = []
    for item in inclusions:
        version_id = str(item["item_version_id"])
        item_id = str(item["item_id"])
        source_id = str(item["source_id"])
        version = versions.get(version_id)
        version_known = version is not None and str(version["item_id"]) == item_id
        source_known = source_id in known_sources
        raw_run = version["source_run_id"] if version else None
        run_id = raw_run if isinstance(raw_run, int) and not isinstance(raw_run, bool) else None
        run_known = run_id is not None and run_id in known_runs
        unknown = []
        if not version_known:
            unknown.append("item_version")
            unknown.append("item")
        if not source_known:
            unknown.append("source")
        if not run_known:
            unknown.append("source_run")
        items.append(
            {
                **{
                    key: item[key]
                    for key in (
                        "item_version_id",
                        "item_id",
                        "source_id",
                        "group",
                        "position",
                        "reasons_digest",
                    )
                },
                "links": {
                    "item_version": version_known,
                    "item": version_known,
                    "source": source_known,
                    "source_run": run_known,
                },
                "wasAttributedTo": source_id if source_known else "unknown",
                "wasGeneratedBy": str(run_id) if run_known else "unknown",
                "unknown": unknown,
            }
        )
    return {
        "edition_id": str(edition_id),
        "manifest_digest": validated.get("manifest_digest"),
        "items": items,
    }
