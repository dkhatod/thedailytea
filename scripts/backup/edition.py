"""Reopen a restored owned edition offline from its stored plan, wire and manifest."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Connection, text

from app.services import reader_plan
from app.services.artifact_contract import (
    ManifestInvalid as ManifestContractInvalid,
)
from app.services.artifact_contract import (
    json_digest,
    sha256_digest,
    validate_manifest,
)
from app.services.artifact_verify import check_edition_binding
from app.services.jcs import CanonicalizationError
from scripts.backup.assets import assets_by_basename
from scripts.backup.manifest import (
    CHECKSUM_RE,
    BackupAsset,
    EditionReopenFailed,
)


@dataclass(frozen=True)
class EditionReopen:
    edition_id: str
    frames: int
    pages: int
    wire_bytes: int
    projection_bytes: int
    primitives: int
    fonts_checked: int
    assets_checked: int


def _manifest_frames(manifest: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    try:
        validate_manifest(manifest)
    except ManifestContractInvalid as error:
        raise EditionReopenFailed("artifact manifest is invalid") from error
    raw_parts = manifest.get("parts")
    if not isinstance(raw_parts, list) or not raw_parts:
        raise EditionReopenFailed("artifact manifest has no parts")
    frames: dict[str, dict[str, Any]] = {}
    for part in raw_parts:
        if not isinstance(part, Mapping) or part.get("role") != "plan":
            continue
        frame_id = part.get("frame")
        digest = part.get("digest")
        size = part.get("size")
        if not isinstance(frame_id, str) or not frame_id:
            raise EditionReopenFailed("artifact manifest frame is invalid")
        if not isinstance(digest, str) or not digest.startswith("sha256:"):
            raise EditionReopenFailed("artifact manifest plan digest is invalid")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            raise EditionReopenFailed("artifact manifest plan size is invalid")
        frames[frame_id] = {"digest": digest, "size": size, "wire": {}}
    if not frames:
        raise EditionReopenFailed("artifact manifest has no plan parts")
    for part in raw_parts:
        if not isinstance(part, Mapping) or part.get("role") != "wire":
            continue
        frame_id = part.get("frame")
        if not isinstance(frame_id, str) or frame_id not in frames:
            raise EditionReopenFailed("artifact manifest wire has no plan frame")
        page_n = part.get("page_n")
        digest = part.get("digest")
        size = part.get("size")
        if not isinstance(page_n, int) or isinstance(page_n, bool) or page_n < 0:
            raise EditionReopenFailed("artifact manifest wire page_n is invalid")
        if not isinstance(digest, str) or not digest.startswith("sha256:"):
            raise EditionReopenFailed("artifact manifest wire digest is invalid")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            raise EditionReopenFailed("artifact manifest wire size is invalid")
        if page_n in frames[frame_id]["wire"]:
            raise EditionReopenFailed("artifact manifest repeats a wire page_n")
        frames[frame_id]["wire"][page_n] = {"digest": digest, "size": size}
    return frames


def _check_font_assets(manifest: Mapping[str, Any], assets: Mapping[str, BackupAsset]) -> int:
    raw_fonts = manifest.get("fonts")
    if raw_fonts is None:
        return 0
    if not isinstance(raw_fonts, list):
        raise EditionReopenFailed("artifact manifest fonts list is invalid")
    by_name = assets_by_basename(assets)
    checked = 0
    for row in raw_fonts:
        if not isinstance(row, Mapping):
            raise EditionReopenFailed("artifact manifest font entry is invalid")
        file_name = row.get("file")
        digest = row.get("digest")
        size = row.get("size")
        if not isinstance(file_name, str) or not file_name:
            continue
        if not isinstance(digest, str) or not digest.startswith("sha256:"):
            raise EditionReopenFailed("artifact manifest font digest is invalid")
        expected = digest.removeprefix("sha256:")
        if not CHECKSUM_RE.match(expected):
            raise EditionReopenFailed("artifact manifest font digest is invalid")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            raise EditionReopenFailed("artifact manifest font size is invalid")
        candidates = by_name.get(file_name, ())
        if not candidates:
            raise EditionReopenFailed(f"pinned font asset is missing: {file_name}")
        if not any(
            candidate.sha256 == expected and candidate.bytes == size for candidate in candidates
        ):
            raise EditionReopenFailed(f"pinned font asset checksum does not match: {file_name}")
        checked += 1
    return checked


def verify_edition_payload(
    *,
    manifest: Mapping[str, Any],
    plans: Mapping[str, Mapping[str, Any]],
    wires: Mapping[tuple[str, int], tuple[bytes, str]],
    assets: Mapping[str, BackupAsset],
    edition_id: str,
    paper_id: str,
) -> EditionReopen:
    frames = _manifest_frames(manifest)
    failures = check_edition_binding(manifest, edition_id=edition_id, paper_id=paper_id)
    if failures:
        raise EditionReopenFailed(
            f"artifact manifest edition binding does not match: {failures[0].code}"
        )
    if set(plans) != set(frames):
        raise EditionReopenFailed("stored plan frames do not match the artifact manifest")
    expected_wires: dict[tuple[str, int], reader_plan.PlanWire] = {}
    projection_bytes = 0
    pages_total = 0
    primitives_total = 0
    for frame_id, plan in plans.items():
        if not isinstance(plan, Mapping):
            raise EditionReopenFailed(f"stored plan is invalid for frame {frame_id}")
        try:
            plan_digest, plan_size = json_digest(plan)
        except CanonicalizationError as error:
            raise EditionReopenFailed(f"stored plan is invalid for frame {frame_id}") from error
        if plan_digest != frames[frame_id]["digest"] or plan_size != frames[frame_id]["size"]:
            raise EditionReopenFailed(f"stored plan digest does not match manifest for {frame_id}")
        projected = reader_plan.reader_plan(plan)
        pages = projected.get("pages", [])
        if not isinstance(pages, list):
            raise EditionReopenFailed(f"stored plan pages are invalid for frame {frame_id}")
        pages_total += len(pages)
        for page in pages:
            if not isinstance(page, Mapping):
                raise EditionReopenFailed(f"stored plan page is invalid for frame {frame_id}")
            primitives = page.get("primitives", [])
            if not isinstance(primitives, list):
                raise EditionReopenFailed(f"stored plan primitives are invalid for {frame_id}")
            primitives_total += len(primitives)
        built = reader_plan.wire_artifacts(plan)
        for page_n, wire in built.items():
            expected_wires[(frame_id, page_n)] = wire
            sliced = reader_plan.slice_plan(projected, None if page_n == 0 else page_n)
            if sliced is None:
                raise EditionReopenFailed(f"stored plan slice is missing for {frame_id}")
            projection_bytes += len(reader_plan.json_bytes(sliced))
        manifest_wire = frames[frame_id]["wire"]
        built_rows = {
            page_n: {
                "digest": sha256_digest(wire.gzip),
                "size": len(wire.gzip),
            }
            for page_n, wire in built.items()
        }
        if manifest_wire != built_rows:
            raise EditionReopenFailed(f"artifact manifest wire digests do not match for {frame_id}")
    if set(wires) != set(expected_wires):
        raise EditionReopenFailed("stored wire rows do not match the stored plans")
    wire_bytes = 0
    for key, expected in expected_wires.items():
        stored_gzip, stored_etag = wires[key]
        if stored_gzip != expected.gzip:
            raise EditionReopenFailed(f"stored wire bytes do not match plan for {key[0]}")
        if stored_etag != expected.etag:
            raise EditionReopenFailed(f"stored wire etag does not match plan for {key[0]}")
        wire_bytes += len(stored_gzip)
    fonts_checked = _check_font_assets(manifest, assets)
    return EditionReopen(
        edition_id="",
        frames=len(frames),
        pages=pages_total,
        wire_bytes=wire_bytes,
        projection_bytes=projection_bytes,
        primitives=primitives_total,
        fonts_checked=fonts_checked,
        assets_checked=len(assets),
    )


def load_edition_offline(
    connection: Connection,
    *,
    assets: Mapping[str, BackupAsset],
    edition_id: str | None = None,
) -> EditionReopen | None:
    has_editions = bool(
        connection.execute(text("SELECT to_regclass('public.editions') IS NOT NULL")).scalar_one()
    )
    if not has_editions:
        return None
    if edition_id is not None:
        edition_row = (
            connection.execute(
                text(
                    "SELECT id, user_id, paper_id, artifact_manifest FROM editions"
                    " WHERE id = CAST(:edition AS uuid)"
                ),
                {"edition": edition_id},
            )
            .mappings()
            .first()
        )
    else:
        edition_row = (
            connection.execute(
                text(
                    "SELECT id, user_id, paper_id, artifact_manifest FROM editions"
                    " ORDER BY composed_at DESC, id DESC LIMIT 1"
                )
            )
            .mappings()
            .first()
        )
    if edition_row is None:
        return None
    owner_id = edition_row["user_id"]
    chosen_id = str(edition_row["id"])
    manifest = edition_row["artifact_manifest"]
    if not isinstance(manifest, Mapping):
        raise EditionReopenFailed("restored edition artifact manifest is invalid")
    plan_rows = (
        connection.execute(
            text(
                "SELECT frame_id, page_plan FROM edition_page_plans"
                " WHERE edition_id = :edition AND user_id = :owner ORDER BY frame_id"
            ),
            {"edition": chosen_id, "owner": owner_id},
        )
        .mappings()
        .all()
    )
    wire_rows = (
        connection.execute(
            text(
                "SELECT frame_id, page_n, gzip, etag FROM edition_plan_wire"
                " WHERE edition_id = :edition AND user_id = :owner"
                " ORDER BY frame_id, page_n"
            ),
            {"edition": chosen_id, "owner": owner_id},
        )
        .mappings()
        .all()
    )
    plans: dict[str, Mapping[str, Any]] = {}
    for row in plan_rows:
        if not isinstance(row["page_plan"], Mapping):
            raise EditionReopenFailed("restored edition page plan is invalid")
        plans[str(row["frame_id"])] = row["page_plan"]
    wires: dict[tuple[str, int], tuple[bytes, str]] = {}
    for row in wire_rows:
        wires[(str(row["frame_id"]), int(row["page_n"]))] = (
            bytes(row["gzip"]),
            str(row["etag"]),
        )
    reopened = verify_edition_payload(
        manifest=manifest,
        plans=plans,
        wires=wires,
        assets=assets,
        edition_id=chosen_id,
        paper_id=str(edition_row["paper_id"]),
    )
    return EditionReopen(
        edition_id=chosen_id,
        frames=reopened.frames,
        pages=reopened.pages,
        wire_bytes=reopened.wire_bytes,
        projection_bytes=reopened.projection_bytes,
        primitives=reopened.primitives,
        fonts_checked=reopened.fonts_checked,
        assets_checked=reopened.assets_checked,
    )
