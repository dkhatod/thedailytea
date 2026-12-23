"""Build the frozen edition's artifact_manifest v1 from stored-shape objects.

Every hash is computed here over exact bytes: RFC 8785 JCS for plans and stored
snapshots, SHA-256 for gzip wire slices, pinned shipped font/CSS/licence files
and embedded native faces. Picture locators stay reference-only unless custody
is `permanent`, which fails closed while no pinned-byte store exists.
"""

from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from app.curated.contracts.style import Style
from app.services.artifact_contract import (
    FONT_CSS_ASSET_ID,
    FONT_CSS_MEDIA_TYPE,
    FONT_MEDIA_TYPE,
    LICENCE_MEDIA_TYPE,
    MANIFEST_VERSION,
    RETENTION_MODES,
    RETENTION_POLICY_VERSION,
    ArtifactMissing,
    ManifestInvalid,
    ShippedAssets,
    compute_manifest_digest,
    json_digest,
    part_descriptor,
    sha256_digest,
    shipped_assets,
    validate_manifest,
)
from app.services.artifact_contract import (
    PLAN_SCHEMA_VERSION as PLAN_SCHEMA_VERSION,
)
from app.services.artifact_contract import (
    RENDERER_VERSION as RENDERER_VERSION,
)
from app.services.jcs import CanonicalizationError, jcs_bytes

CREDENTIAL_QUERY_KEYS = frozenset(
    {
        "key",
        "apikey",
        "api_key",
        "sig",
        "auth",
        "authorization",
        "expires",
        "password",
        "passwd",
        "client_secret",
        "x-amz-signature",
        "x-amz-credential",
        "x-amz-security-token",
        "x-goog-signature",
        "x-goog-credential",
    }
)
CREDENTIAL_MARKERS = (
    "token",
    "secret",
    "signature",
    "credential",
    "password",
    "passwd",
)


def font_records(style: Style) -> tuple[dict[str, object], ...]:
    return tuple(
        {
            "cut": cut,
            "file": font.file,
            "family": font.family,
            "typeface": font.typeface,
            "licence": font.licence,
            "sha256": font.sha256,
            "bytes": font.bytes,
        }
        for cut, font in sorted(style.fonts.items())
    )


def _iso_utc(value: object) -> str:
    if isinstance(value, datetime):
        normalized = value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
        return normalized.isoformat().replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str) and value:
        return value
    raise ManifestInvalid("edition_invalid", {"field": "composed_at"})


def _read_bytes(path: Path, asset: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise ArtifactMissing("missing_file", {"asset": asset}) from error


def _load_pins(assets: ShippedAssets) -> Mapping[str, object]:
    try:
        document = json.loads(assets.pins.read_text())
    except (OSError, ValueError) as error:
        raise ArtifactMissing("missing_pin_record", {"asset": "shipped_assets_pins"}) from error
    pins = document.get("assets") if isinstance(document, Mapping) else None
    if not isinstance(pins, Mapping):
        raise ArtifactMissing("missing_pin_record", {"asset": "shipped_assets_pins"})
    return pins


def _pinned_bytes(path: Path, asset: str, pins: Mapping[str, object]) -> bytes:
    body = _read_bytes(path, asset)
    expected = pins.get(asset)
    if not isinstance(expected, Mapping):
        raise ArtifactMissing("missing_pin", {"asset": asset})
    if expected.get("digest") != sha256_digest(body) or expected.get("size") != len(body):
        raise ArtifactMissing("pinned_asset_mismatch", {"asset": asset})
    return body


def _font_css_descriptor(assets: ShippedAssets, pins: Mapping[str, object]) -> dict[str, object]:
    body = _pinned_bytes(assets.font_css, FONT_CSS_ASSET_ID, pins)
    return {
        "role": "font_css",
        "mediaType": FONT_CSS_MEDIA_TYPE,
        "digest": sha256_digest(body),
        "size": len(body),
        "annotations": {"org.thedailytea.asset": FONT_CSS_ASSET_ID},
    }


def _licence_path(assets: ShippedAssets, typeface: str) -> tuple[Path, str]:
    slug = typeface.lower()
    candidates = [
        f"OFL-{slug}.txt",
        f"OFL-{slug.replace(' ', '')}.txt",
        f"OFL-{slug.replace(' ', '-')}.txt",
    ]
    for directory in assets.licence_dirs:
        for name in candidates:
            path = directory / name
            if path.is_file():
                return path, name
    raise ArtifactMissing("missing_licence", {"asset": typeface})


def _style_font_rows(
    fonts: Sequence[Mapping[str, object]], assets: ShippedAssets, pins: Mapping[str, object]
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for font in fonts:
        face = str(font.get("cut") or font.get("face") or "")
        file_name = str(font.get("file") or "")
        typeface = str(font.get("typeface") or font.get("family") or "")
        spdx = str(font.get("licence") or "")
        if not face or not file_name or not typeface or not spdx:
            raise ManifestInvalid("font_record_invalid", {"asset": face or file_name})
        if Path(file_name).name != file_name:
            raise ManifestInvalid("font_record_invalid", {"asset": face})
        body = _read_bytes(assets.fonts_dir / file_name, file_name)
        digest = sha256_digest(body)
        declared_sha = str(font.get("sha256") or "")
        if not declared_sha or hashlib.sha256(body).hexdigest() != declared_sha:
            raise ArtifactMissing("font_digest_mismatch", {"asset": file_name})
        declared_bytes = font.get("bytes")
        if isinstance(declared_bytes, int) and declared_bytes > 0 and declared_bytes != len(body):
            raise ArtifactMissing("font_size_mismatch", {"asset": file_name})
        licence_path, licence_file = _licence_path(assets, typeface)
        licence_body = _pinned_bytes(licence_path, licence_file, pins)
        licence = {
            "spdx": spdx,
            "file": licence_file,
            "mediaType": LICENCE_MEDIA_TYPE,
            "digest": sha256_digest(licence_body),
            "size": len(licence_body),
        }
        rows.append(
            {
                "face": face,
                "family": typeface,
                "file": file_name,
                "mediaType": FONT_MEDIA_TYPE,
                "digest": digest,
                "size": len(body),
                "licence": licence,
            }
        )
    return rows


def _native_font_rows(
    page_plans: Mapping[str, Mapping[str, object]],
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for frame_id, plan in sorted(page_plans.items()):
        native = plan.get("native_face")
        if not isinstance(native, Mapping):
            continue
        encoded = native.get("woff2_b64")
        if not isinstance(encoded, str):
            raise ManifestInvalid("native_face_invalid", {"frame": frame_id})
        try:
            data = base64.b64decode(encoded, validate=True)
        except ValueError as error:
            raise ManifestInvalid("native_face_invalid", {"frame": frame_id}) from error
        rows.append(
            {
                "face": "native",
                "frame": frame_id,
                "family": native.get("family") or "native",
                "mediaType": FONT_MEDIA_TYPE,
                "digest": sha256_digest(data),
                "size": len(data),
                "base": native.get("base"),
                "glyphs": native.get("glyphs"),
            }
        )
    return rows


def _locator_origin(locator: str) -> tuple[str, str | None]:
    parsed = urlsplit(locator)
    try:
        port = parsed.port
    except ValueError:
        return "", None
    authority = ""
    if parsed.hostname:
        authority = parsed.hostname if port is None else f"{parsed.hostname}:{port}"
    origin = f"{parsed.scheme}://{authority}" if parsed.scheme and authority else ""
    if parsed.username is not None or parsed.password is not None:
        return origin, None
    for key, _value in parse_qsl(parsed.query, keep_blank_values=True):
        lowered = key.lower()
        if lowered in CREDENTIAL_QUERY_KEYS or any(
            marker in lowered for marker in CREDENTIAL_MARKERS
        ):
            return origin, None
    return origin, locator


def _picture_locators(plan: object) -> set[str]:
    found: set[str] = set()

    def add(value: object) -> None:
        if isinstance(value, str) and value:
            found.add(value)

    def walk(node: object) -> None:
        if isinstance(node, Mapping):
            if node.get("type") == "picture":
                add(node.get("url"))
                add(node.get("src"))
                srcset = node.get("srcset")
                if isinstance(srcset, str):
                    for candidate in srcset.split(","):
                        add(candidate.strip().split(" ")[0] if candidate.strip() else "")
                clip = node.get("clip")
                if isinstance(clip, Mapping):
                    add(clip.get("cutout_src"))
                for key in ("cutout_src", "rendition_src"):
                    add(node.get(key))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(plan)
    return found


def _asset_rows(page_plans: Mapping[str, Mapping[str, object]]) -> list[dict[str, object]]:
    locators: set[str] = set()
    for plan in page_plans.values():
        locators.update(_picture_locators(plan))
    rows: list[dict[str, object]] = []
    for locator in sorted(locators):
        origin, safe_url = _locator_origin(locator)
        row: dict[str, object] = {
            "role": "picture",
            "reference_only": True,
            "required": False,
            "locator_sha256": sha256_digest(locator.encode("utf-8")),
            "origin": origin,
            "mediaType": None,
            "digest": None,
            "size": None,
            "annotations": {},
        }
        if safe_url is not None:
            row["source_url"] = safe_url
        rows.append(row)
    rows.sort(key=lambda row: str(row["locator_sha256"]))
    return rows


def _int_value(value: object) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ManifestInvalid("inclusions_invalid", {"field": "position"})
    return value


def _inclusion_row(row: Mapping[str, object]) -> dict[str, object]:
    reasons = row.get("reasons")
    if not isinstance(reasons, list):
        raise ManifestInvalid("inclusions_invalid", {"field": "reasons"})
    try:
        reasons_digest = sha256_digest(jcs_bytes(reasons))
    except CanonicalizationError as error:
        raise ManifestInvalid("inclusions_invalid", {"field": "reasons"}) from error
    return {
        "item_version_id": str(row["item_version_id"]),
        "item_id": str(row["item_id"]),
        "source_id": str(row["source_id"]),
        "group": str(row.get("group") or row.get("rundown_group") or ""),
        "position": _int_value(row.get("position")),
        "reasons_digest": reasons_digest,
    }


def _inclusions(
    item_rows: Sequence[Mapping[str, object]],
    inclusions: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    source = inclusions if inclusions else item_rows
    rows = [_inclusion_row(row) for row in source]
    rows.sort(key=lambda row: (row["group"], row["position"], row["item_version_id"]))
    return rows


def _wire_descriptor(artifact: Mapping[str, object]) -> dict[str, object]:
    frame_id = str(artifact["frame_id"])
    page_n = artifact.get("page_n")
    if not isinstance(page_n, int) or isinstance(page_n, bool):
        raise ManifestInvalid("wire_invalid", {"field": "page_n"})
    gzip = artifact.get("gzip")
    if not isinstance(gzip, (bytes, bytearray)):
        raise ManifestInvalid("wire_invalid", {"field": "gzip"})
    payload = bytes(gzip)
    return part_descriptor(
        role="wire",
        frame=frame_id,
        page_n=page_n,
        digest=sha256_digest(payload),
        size=len(payload),
    )


def _plan_descriptor(frame_id: str, plan: Mapping[str, object]) -> dict[str, object]:
    try:
        digest, size = json_digest(plan)
    except CanonicalizationError as error:
        raise ManifestInvalid("plan_unserializable", {"frame": frame_id}) from error
    return part_descriptor(
        role="plan",
        frame=frame_id,
        digest=digest,
        size=size,
    )


def edition_identity(
    *,
    edition_id: object,
    paper_id: object,
    number: int,
    local_date: object,
    composed_at: object,
    trigger: str,
    scheduled_slot: object | None,
) -> dict[str, object]:
    composed_at_text = _iso_utc(composed_at)
    if not isinstance(number, int) or isinstance(number, bool):
        raise ManifestInvalid("edition_invalid", {"field": "number"})
    return {
        "id": str(edition_id),
        "paper_id": str(paper_id),
        "number": number,
        "local_date": _iso_utc(local_date),
        "composed_at": composed_at_text,
        "trigger": trigger,
        "scheduled_slot": _iso_utc(scheduled_slot) if scheduled_slot is not None else None,
    }


def build_artifact_manifest(
    *,
    edition: Mapping[str, object],
    style_snapshot: Mapping[str, object],
    source_snapshot: Mapping[str, object],
    composition_version: str,
    plan_schema_version: int,
    renderer_version: str,
    page_plans: Mapping[str, Mapping[str, object]],
    wire_artifacts: Sequence[Mapping[str, object]],
    fonts: Sequence[Mapping[str, object]] = (),
    item_rows: Sequence[Mapping[str, object]] = (),
    inclusions: Sequence[Mapping[str, object]] = (),
    retention: Mapping[str, object] | None = None,
    retention_mode: str = "smart_clean",
    assets_root: ShippedAssets | None = None,
) -> dict[str, object]:
    """Build a strict v1 manifest and its digest; fail closed on missing shipped bytes."""
    assets = assets_root or shipped_assets()
    pins = _load_pins(assets)
    composed_at_text = _iso_utc(edition["composed_at"])
    edition_block = edition_identity(
        edition_id=edition["id"],
        paper_id=edition["paper_id"],
        number=_int_value(edition.get("number")),
        local_date=edition["local_date"],
        composed_at=edition["composed_at"],
        trigger=str(edition["trigger"]),
        scheduled_slot=edition.get("scheduled_slot"),
    )
    if retention is None:
        retention_block: dict[str, object] = {
            "mode": retention_mode,
            "policy_version": RETENTION_POLICY_VERSION,
            "decided_at": composed_at_text,
        }
    else:
        retention_block = dict(retention)
    if retention_block.get("mode") not in RETENTION_MODES:
        raise ManifestInvalid("retention_invalid", {"field": "mode"})
    parts: list[dict[str, object]] = []
    for frame_id, plan in sorted(page_plans.items()):
        parts.append(_plan_descriptor(frame_id, plan))
    for artifact in wire_artifacts:
        parts.append(_wire_descriptor(artifact))
    parts.sort(
        key=lambda part: (
            str(part["role"]),
            str(part["frame"]),
            int(part["page_n"]) if "page_n" in part else -1,
        )
    )
    font_rows = _style_font_rows(fonts, assets, pins)
    font_rows.extend(_native_font_rows(page_plans))
    font_rows.sort(
        key=lambda row: (
            str(row["face"]),
            str(row.get("frame") or ""),
            str(row.get("file") or ""),
            str(row["digest"]),
        )
    )
    asset_rows = _asset_rows(page_plans)
    if retention_block.get("mode") == "permanent" and asset_rows:
        raise ArtifactMissing("permanent_pin_unavailable", {})
    try:
        layout_digest = sha256_digest(jcs_bytes(style_snapshot))
        sources_digest = sha256_digest(jcs_bytes(source_snapshot))
    except CanonicalizationError as error:
        raise ManifestInvalid("snapshot_unserializable", {}) from error
    manifest: dict[str, object] = {
        "manifest_version": MANIFEST_VERSION,
        "edition": edition_block,
        "contracts": {
            "plan_schema_version": plan_schema_version,
            "composition_version": composition_version,
            "renderer_version": renderer_version,
        },
        "retention": retention_block,
        "snapshots": {
            "frozen_layout_sha256": layout_digest,
            "frozen_sources_sha256": sources_digest,
        },
        "parts": parts,
        "style_assets": [_font_css_descriptor(assets, pins)],
        "fonts": font_rows,
        "assets": asset_rows,
        "inclusions": _inclusions(item_rows, inclusions),
    }
    manifest["manifest_digest"] = compute_manifest_digest(manifest)
    validate_manifest(manifest)
    return manifest
