"""Independent verification of a stored artifact_manifest v1 and its bytes.

Never imports the manifest builder: it starts from the stored JSONB document,
the stored plan/wire rows and the shipped files, recomputes every digest and
reports typed failure classes with safe ids only.
"""

from __future__ import annotations

import base64
import gzip
import json
import zlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from app.services import reader_plan
from app.services.artifact_contract import (
    FONT_CSS_ASSET_ID,
    ArtifactUnavailable,
    ManifestInvalid,
    RendererUnsupported,
    ensure_renderer_supported,
    sha256_digest,
    validate_manifest,
)
from app.services.jcs import CanonicalizationError, jcs_bytes


@dataclass(frozen=True)
class Failure:
    kind: str
    code: str
    frame: str | None = None
    page_n: int | None = None
    asset: str | None = None

    def as_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {"kind": self.kind, "code": self.code}
        if self.frame is not None:
            payload["frame"] = self.frame
        if self.page_n is not None:
            payload["page_n"] = self.page_n
        if self.asset is not None:
            payload["asset"] = self.asset
        return payload


def check_manifest(manifest: object) -> tuple[Mapping[str, object] | None, list[Failure]]:
    try:
        validated = validate_manifest(manifest)
    except ManifestInvalid as error:
        return None, [Failure("manifest", error.failure)]
    return validated, []


def check_contracts(
    manifest: Mapping[str, object],
    *,
    renderer_version: object,
    plan_schema_version: object,
) -> list[Failure]:
    contracts = manifest.get("contracts")
    if not isinstance(contracts, Mapping):
        return [Failure("manifest", "contracts_invalid")]
    manifest_renderer = contracts.get("renderer_version")
    manifest_schema = contracts.get("plan_schema_version")
    try:
        ensure_renderer_supported(renderer_version, plan_schema_version)
    except RendererUnsupported:
        return [Failure("renderer", "renderer_unavailable")]
    if manifest_renderer != renderer_version or manifest_schema != plan_schema_version:
        return [Failure("manifest", "contracts_mismatch")]
    try:
        ensure_renderer_supported(manifest_renderer, manifest_schema)
    except RendererUnsupported:
        return [Failure("renderer", "renderer_unavailable")]
    return []


def part_lookup(manifest: Mapping[str, object]) -> dict[tuple[str, str, int], Mapping[str, object]]:
    found: dict[tuple[str, str, int], Mapping[str, object]] = {}
    parts = manifest.get("parts")
    if not isinstance(parts, list):
        return found
    for part in parts:
        if not isinstance(part, Mapping):
            continue
        role = str(part.get("role"))
        frame = str(part.get("frame"))
        page_n = part.get("page_n")
        found[(role, frame, page_n if isinstance(page_n, int) else -1)] = part
    return found


def verify_plan_bytes(part: Mapping[str, object], plan: Mapping[str, object]) -> list[Failure]:
    frame = str(part.get("frame"))
    try:
        encoded = jcs_bytes(plan)
    except CanonicalizationError:
        return [Failure("part", "plan_unserializable", frame=frame)]
    digest = sha256_digest(encoded)
    failures: list[Failure] = []
    if part.get("digest") != digest:
        failures.append(Failure("part", "digest_mismatch", frame=frame))
    if part.get("size") != len(encoded):
        failures.append(Failure("part", "size_mismatch", frame=frame))
    return failures


def verify_wire_bytes(part: Mapping[str, object], payload: bytes, etag: object) -> list[Failure]:
    frame = str(part.get("frame"))
    page_n = part.get("page_n")
    page_text = page_n if isinstance(page_n, int) else None
    digest = sha256_digest(payload)
    failures: list[Failure] = []
    if part.get("digest") != digest:
        failures.append(Failure("part", "digest_mismatch", frame=frame, page_n=page_text))
    if part.get("size") != len(payload):
        failures.append(Failure("part", "size_mismatch", frame=frame, page_n=page_text))
    expected_etag = '"' + digest.removeprefix("sha256:") + '"'
    if etag != expected_etag:
        failures.append(Failure("part", "etag_mismatch", frame=frame, page_n=page_text))
    return failures


def verify_shipped_assets(manifest: Mapping[str, object], root: Path) -> list[Failure]:
    failures: list[Failure] = []
    fonts_dir = root / "frontend" / "static" / "fonts" / "curated"
    licence_dirs = (fonts_dir, root / "frontend" / "static" / "fonts" / "licenses")
    css_path = root / FONT_CSS_ASSET_ID
    assets = manifest.get("style_assets")
    if isinstance(assets, list):
        for asset in assets:
            if not isinstance(asset, Mapping):
                continue
            role = str(asset.get("role"))
            if role == "font_css":
                body = _safe_read(css_path)
                if body is None:
                    failures.append(Failure("style_asset", "missing", asset="font_css"))
                else:
                    failures.extend(_compare_bytes(asset, body, "style_asset", "font_css"))
    fonts = manifest.get("fonts")
    if isinstance(fonts, list):
        for font in fonts:
            if not isinstance(font, Mapping):
                continue
            if font.get("face") == "native":
                continue
            file_name = str(font.get("file"))
            body = _safe_read(fonts_dir / Path(file_name).name)
            if body is None:
                failures.append(Failure("font", "missing", asset=file_name))
            else:
                failures.extend(_compare_bytes(font, body, "font", file_name))
            licence = font.get("licence")
            if isinstance(licence, Mapping):
                licence_file = str(licence.get("file"))
                licence_body = None
                for directory in licence_dirs:
                    licence_body = _safe_read(directory / Path(licence_file).name)
                    if licence_body is not None:
                        break
                if licence_body is None:
                    failures.append(Failure("licence", "missing", asset=licence_file))
                else:
                    failures.extend(_compare_bytes(licence, licence_body, "licence", licence_file))
    return failures


def _safe_read(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None


def _compare_bytes(
    descriptor: Mapping[str, object], body: bytes, kind: str, asset: str
) -> list[Failure]:
    failures: list[Failure] = []
    if descriptor.get("digest") != sha256_digest(body):
        failures.append(Failure(kind, "digest_mismatch", asset=asset))
    if descriptor.get("size") != len(body):
        failures.append(Failure(kind, "size_mismatch", asset=asset))
    return failures


def verify_native_fonts(
    manifest: Mapping[str, object], page_plans: Mapping[str, Mapping[str, object]]
) -> list[Failure]:
    failures: list[Failure] = []
    fonts = manifest.get("fonts")
    if not isinstance(fonts, list):
        return failures
    for font in fonts:
        if not isinstance(font, Mapping) or font.get("face") != "native":
            continue
        frame = str(font.get("frame"))
        plan = page_plans.get(frame)
        native = plan.get("native_face") if isinstance(plan, Mapping) else None
        encoded = native.get("woff2_b64") if isinstance(native, Mapping) else None
        if not isinstance(encoded, str):
            failures.append(Failure("font", "missing", frame=frame, asset="native"))
            continue
        try:
            body = base64.b64decode(encoded, validate=True)
        except ValueError:
            failures.append(Failure("font", "digest_mismatch", frame=frame, asset="native"))
            continue
        failures.extend(_compare_bytes(font, body, "font", f"native:{frame}"))
    return failures


def verify_pinned_assets(
    manifest: Mapping[str, object],
    resolver: Callable[[str], bytes | None] | None = None,
) -> list[Failure]:
    retention = manifest.get("retention")
    mode = retention.get("mode") if isinstance(retention, Mapping) else None
    if mode != "permanent":
        return []
    failures: list[Failure] = []
    assets = manifest.get("assets")
    if not isinstance(assets, list):
        return failures
    for asset in assets:
        if not isinstance(asset, Mapping) or asset.get("required") is not True:
            continue
        digest = str(asset.get("digest"))
        locator = str(asset.get("locator_sha256"))
        if resolver is None:
            failures.append(Failure("pinned_asset", "missing", asset=locator))
            continue
        try:
            body = resolver(digest)
        except Exception:
            body = None
        if body is None:
            failures.append(Failure("pinned_asset", "missing", asset=locator))
            continue
        if asset.get("digest") != sha256_digest(body):
            failures.append(Failure("pinned_asset", "digest_mismatch", asset=locator))
        if asset.get("size") != len(body):
            failures.append(Failure("pinned_asset", "size_mismatch", asset=locator))
    return failures


def inclusion_row(row: Mapping[str, object]) -> dict[str, object]:
    reasons = row.get("reasons")
    position = row.get("position")
    if not isinstance(position, int) or isinstance(position, bool):
        raise ArtifactUnavailable("inclusion_invalid", {})
    try:
        reasons_digest = sha256_digest(jcs_bytes(reasons))
    except CanonicalizationError as error:
        raise ArtifactUnavailable("inclusion_unserializable", {}) from error
    return {
        "item_version_id": str(row.get("item_version_id")),
        "item_id": str(row.get("item_id")),
        "source_id": str(row.get("source_id")),
        "group": str(row.get("group") or row.get("rundown_group") or ""),
        "position": position,
        "reasons_digest": reasons_digest,
    }


def verify_wire_plan_correspondence(
    plan_map: Mapping[str, Mapping[str, object]],
    wire_rows: Sequence[Mapping[str, object]],
) -> list[Failure]:
    failures: list[Failure] = []
    slicers: dict[str, reader_plan.PlanSlicer] = {}
    expected_bytes: dict[tuple[str, int], bytes | None] = {}
    for artifact in wire_rows:
        frame = str(artifact.get("frame_id"))
        raw_page = artifact.get("page_n")
        if not isinstance(raw_page, int) or isinstance(raw_page, bool):
            failures.append(Failure("part", "wire_invalid", frame=frame))
            continue
        page_n = raw_page
        plan = plan_map.get(frame)
        payload = artifact.get("gzip")
        if plan is None or not isinstance(payload, (bytes, bytearray)):
            failures.append(Failure("part", "wire_invalid", frame=frame, page_n=page_n))
            continue
        try:
            raw = gzip.decompress(bytes(payload))
        except (OSError, EOFError, ValueError, TypeError, zlib.error):
            failures.append(Failure("part", "wire_invalid", frame=frame, page_n=page_n))
            continue
        if frame not in slicers:
            slicers[frame] = reader_plan.plan_slicer(reader_plan.reader_plan(plan))
        key = (frame, page_n)
        if key not in expected_bytes:
            expected = slicers[frame].slice(None if page_n == 0 else page_n)
            expected_bytes[key] = None if expected is None else reader_plan.json_bytes(expected)
        want = expected_bytes[key]
        if want is not None and raw == want:
            continue
        try:
            decoded = json.loads(raw)
        except (OSError, EOFError, ValueError, TypeError, zlib.error):
            failures.append(Failure("part", "wire_invalid", frame=frame, page_n=page_n))
            continue
        if (
            not isinstance(decoded, Mapping)
            or want is None
            or reader_plan.json_bytes(decoded) != want
        ):
            failures.append(Failure("part", "wire_mismatch", frame=frame, page_n=page_n))
    return failures


def verify_publish_parts(
    manifest: Mapping[str, object],
    plan_map: Mapping[str, Mapping[str, object]],
    wire_rows: Sequence[Mapping[str, object]],
) -> list[Failure]:
    failures: list[Failure] = []
    lookup = part_lookup(manifest)
    expected: set[tuple[str, str, int]] = {("plan", frame, -1) for frame in plan_map}
    for artifact in wire_rows:
        frame = str(artifact.get("frame_id"))
        page_n = artifact.get("page_n")
        if not isinstance(page_n, int) or isinstance(page_n, bool):
            failures.append(Failure("part", "wire_invalid", frame=frame))
            continue
        expected.add(("wire", frame, page_n))
        part = lookup.get(("wire", frame, page_n))
        if part is None:
            failures.append(Failure("part", "missing_descriptor", frame=frame, page_n=page_n))
            continue
        gzip = artifact.get("gzip")
        if not isinstance(gzip, (bytes, bytearray)):
            failures.append(Failure("part", "wire_invalid", frame=frame, page_n=page_n))
            continue
        failures.extend(verify_wire_bytes(part, bytes(gzip), artifact.get("etag")))
    for frame, plan in plan_map.items():
        part = lookup.get(("plan", frame, -1))
        if part is None:
            failures.append(Failure("part", "missing_descriptor", frame=frame))
            continue
        failures.extend(verify_plan_bytes(part, plan))
    extra = set(lookup) - expected
    for _role, frame, page_n in sorted(extra):
        failures.append(
            Failure(
                "part",
                "extra_descriptor",
                frame=frame,
                page_n=page_n if page_n >= 0 else None,
            )
        )
    failures.extend(verify_wire_plan_correspondence(plan_map, wire_rows))
    return failures


def check_edition_binding(
    manifest: Mapping[str, object], *, edition_id: object, paper_id: object
) -> list[Failure]:
    edition = manifest.get("edition")
    if not isinstance(edition, Mapping):
        return [Failure("manifest", "edition_invalid")]
    failures: list[Failure] = []
    if str(edition.get("id")) != str(edition_id):
        failures.append(Failure("manifest", "edition_mismatch"))
    if str(edition.get("paper_id")) != str(paper_id):
        failures.append(Failure("manifest", "paper_mismatch"))
    return failures


def verify_inclusions(
    manifest: Mapping[str, object], stored_rows: Sequence[Mapping[str, object]]
) -> list[Failure]:
    derived = [inclusion_row(row) for row in stored_rows]
    derived.sort(key=lambda row: (row["group"], row["position"], row["item_version_id"]))
    if manifest.get("inclusions") != derived:
        return [Failure("inclusions", "mismatch")]
    return []
