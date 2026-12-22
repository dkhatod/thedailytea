from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Mapping, Sequence

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.style import Style

PLAN_SCHEMA_VERSION = int(SCHEMA_VERSION)
RENDERER_VERSION = f"page-plan/{SCHEMA_VERSION}"
MANIFEST_VERSION = 1


def font_records(style: Style) -> tuple[dict[str, object], ...]:
    return tuple(
        {
            "cut": cut,
            "file": font.file,
            "family": font.family,
            "typeface": font.typeface,
            "licence": font.licence,
            "sha256": font.sha256,
        }
        for cut, font in sorted(style.fonts.items())
    )


def canonical_json(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _assets(plan: object) -> list[dict[str, object]]:
    found: set[str] = set()

    def walk(node: object) -> None:
        if isinstance(node, Mapping):
            if node.get("type") == "picture":
                for key in ("url", "src"):
                    value = node.get(key)
                    if isinstance(value, str) and value:
                        found.add(value)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(plan)
    return [
        {"kind": "picture", "url": url, "sha256": None, "reference_only": True}
        for url in sorted(found)
    ]


def _native_fonts(
    page_plans: Mapping[str, Mapping[str, object]],
) -> list[dict[str, object]]:
    fonts: list[dict[str, object]] = []
    for frame_id, plan in sorted(page_plans.items()):
        native = plan.get("native_face")
        if not isinstance(native, Mapping):
            continue
        encoded = native.get("woff2_b64")
        if not isinstance(encoded, str):
            continue
        try:
            data = base64.b64decode(encoded, validate=True)
        except ValueError:
            continue
        fonts.append(
            {
                "face": "native",
                "family": native.get("family"),
                "file": None,
                "sha256": sha256_hex(data),
                "frame_id": frame_id,
                "base": native.get("base"),
                "glyphs": native.get("glyphs"),
                "bytes": len(data),
            }
        )
    return fonts


def build_artifact_manifest(
    *,
    style_snapshot: Mapping[str, object],
    source_snapshot: Mapping[str, object],
    composition_version: str,
    plan_schema_version: int,
    renderer_version: str,
    page_plans: Mapping[str, Mapping[str, object]],
    wire_artifacts: Sequence[Mapping[str, object]],
    fonts: Sequence[Mapping[str, object]] = (),
) -> dict[str, object]:
    wire_by_frame: dict[str, list[dict[str, object]]] = {}
    for artifact in wire_artifacts:
        frame_id = str(artifact["frame_id"])
        gzip = artifact["gzip"]
        if not isinstance(gzip, (bytes, bytearray)):
            raise TypeError("wire artifact gzip must be bytes")
        page_n = artifact["page_n"]
        if not isinstance(page_n, int):
            raise TypeError("wire artifact page_n must be an int")
        wire_by_frame.setdefault(frame_id, []).append(
            {
                "page_n": page_n,
                "gzip_sha256": sha256_hex(bytes(gzip)),
                "etag": str(artifact["etag"]),
            }
        )
    frames: list[dict[str, object]] = []
    assets: list[dict[str, object]] = []
    for frame_id, plan in sorted(page_plans.items()):
        frames.append(
            {
                "frame_id": frame_id,
                "plan_sha256": sha256_hex(canonical_json(plan)),
                "wire": sorted(
                    wire_by_frame.get(frame_id, []),
                    key=lambda w: w["page_n"] if isinstance(w["page_n"], int) else 0,
                ),
            }
        )
        assets.extend(_assets(plan))
    seen_assets: dict[tuple[str, str], dict[str, object]] = {}
    for asset in assets:
        key = (str(asset["kind"]), str(asset["url"]))
        seen_assets.setdefault(key, asset)
    font_rows = [
        {
            "face": str(font.get("cut", "")),
            "family": font.get("typeface") or font.get("family") or "",
            "file": font.get("file") or "",
            "sha256": font.get("sha256") or "",
            "licence": font.get("licence") or "",
        }
        for font in fonts
    ]
    font_rows.extend(_native_fonts(page_plans))
    font_rows.sort(
        key=lambda row: (
            str(row.get("face")),
            str(row.get("frame_id") or ""),
            str(row.get("sha256")),
        )
    )
    return {
        "manifest_version": MANIFEST_VERSION,
        "renderer_version": renderer_version,
        "plan_schema_version": plan_schema_version,
        "composition_version": composition_version,
        "style_snapshot_sha256": sha256_hex(canonical_json(style_snapshot)),
        "source_snapshot_sha256": sha256_hex(canonical_json(source_snapshot)),
        "frames": frames,
        "fonts": font_rows,
        "assets": [seen_assets[key] for key in sorted(seen_assets)],
    }
