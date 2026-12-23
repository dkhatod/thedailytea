from __future__ import annotations

import base64
from collections.abc import Mapping, Sequence

import pytest

from app.services.artifact_manifest import (
    MANIFEST_VERSION,
    PLAN_SCHEMA_VERSION,
    RENDERER_VERSION,
    build_artifact_manifest,
    canonical_json,
    sha256_hex,
)


def _manifest(
    *,
    style_snapshot: Mapping[str, object] | None = None,
    source_snapshot: Mapping[str, object] | None = None,
    page_plans: Mapping[str, Mapping[str, object]] | None = None,
    wire_artifacts: Sequence[Mapping[str, object]] | None = None,
    fonts: Sequence[Mapping[str, object]] | None = None,
) -> dict[str, object]:
    return build_artifact_manifest(
        style_snapshot=style_snapshot if style_snapshot is not None else {},
        source_snapshot=source_snapshot if source_snapshot is not None else {},
        composition_version="curated/13",
        plan_schema_version=PLAN_SCHEMA_VERSION,
        renderer_version=RENDERER_VERSION,
        page_plans=page_plans or {},
        wire_artifacts=wire_artifacts or (),
        fonts=fonts or (),
    )


def test_manifest_digests_are_canonical_and_change_with_snapshot_values() -> None:
    style: dict[str, object] = {
        "fonts": {"serif": {"file": "a"}},
        "colours": {"ink": "#111"},
    }
    source: dict[str, object] = {"items": [{"id": "1", "title": "First"}]}
    first = _manifest(style_snapshot=style, source_snapshot=source)
    second = _manifest(
        style_snapshot={"colours": {"ink": "#111"}, "fonts": {"serif": {"file": "a"}}},
        source_snapshot={"items": [{"title": "First", "id": "1"}]},
    )
    assert canonical_json(first) == canonical_json(second)
    assert first["manifest_version"] == MANIFEST_VERSION
    assert first["style_snapshot_sha256"] == sha256_hex(canonical_json(style))
    assert first["source_snapshot_sha256"] == sha256_hex(canonical_json(source))
    changed_style = _manifest(
        style_snapshot={"colours": {"ink": "#222"}, "fonts": {"serif": {"file": "a"}}},
        source_snapshot=source,
    )
    assert changed_style["style_snapshot_sha256"] != first["style_snapshot_sha256"]
    assert changed_style["source_snapshot_sha256"] == first["source_snapshot_sha256"]
    changed_source = _manifest(
        style_snapshot=style,
        source_snapshot={"items": [{"id": "1", "title": "Second"}]},
    )
    assert changed_source["source_snapshot_sha256"] != first["source_snapshot_sha256"]
    assert changed_source["style_snapshot_sha256"] == first["style_snapshot_sha256"]


def test_manifest_records_frames_wire_fonts_and_reference_only_assets() -> None:
    native_bytes = b"woff2-native-face"
    plans: dict[str, dict[str, object]] = {
        "phone": {
            "pages": [{"primitives": [{"type": "picture", "src": "https://img.test/phone.jpg"}]}],
            "native_face": {
                "family": "News",
                "woff2_b64": base64.b64encode(native_bytes).decode(),
                "base": 0,
                "glyphs": 3,
            },
        },
        "a4": {
            "pages": [
                {
                    "primitives": [
                        {"type": "picture", "url": "https://img.test/a.jpg"},
                        {"type": "picture", "src": "https://img.test/dup.jpg"},
                        {"type": "text", "text": "not a picture"},
                    ]
                },
                {"primitives": [{"type": "picture", "url": "https://img.test/a.jpg"}]},
            ]
        },
    }
    wire: list[dict[str, object]] = [
        {"frame_id": "a4", "page_n": 1, "gzip": b"page-1", "etag": '"p1"'},
        {"frame_id": "a4", "page_n": 0, "gzip": b"page-0", "etag": '"p0"'},
    ]
    fonts: list[dict[str, object]] = [
        {
            "cut": "display",
            "file": "display.woff2",
            "family": "Display",
            "licence": "OFL",
            "sha256": "def",
        },
        {
            "cut": "body",
            "file": "body.woff2",
            "typeface": "Source Serif",
            "licence": "OFL",
            "sha256": "abc",
        },
    ]
    manifest = _manifest(
        style_snapshot={"engine": "curated"},
        source_snapshot={"items": ["one"]},
        page_plans=plans,
        wire_artifacts=wire,
        fonts=fonts,
    )
    assert manifest["renderer_version"] == RENDERER_VERSION
    assert manifest["plan_schema_version"] == PLAN_SCHEMA_VERSION
    assert manifest["composition_version"] == "curated/13"
    assert manifest["frames"] == [
        {
            "frame_id": "a4",
            "plan_sha256": sha256_hex(canonical_json(plans["a4"])),
            "wire": [
                {"page_n": 0, "gzip_sha256": sha256_hex(b"page-0"), "etag": '"p0"'},
                {"page_n": 1, "gzip_sha256": sha256_hex(b"page-1"), "etag": '"p1"'},
            ],
        },
        {
            "frame_id": "phone",
            "plan_sha256": sha256_hex(canonical_json(plans["phone"])),
            "wire": [],
        },
    ]
    assert manifest["assets"] == [
        {
            "kind": "picture",
            "url": "https://img.test/a.jpg",
            "sha256": None,
            "reference_only": True,
        },
        {
            "kind": "picture",
            "url": "https://img.test/dup.jpg",
            "sha256": None,
            "reference_only": True,
        },
        {
            "kind": "picture",
            "url": "https://img.test/phone.jpg",
            "sha256": None,
            "reference_only": True,
        },
    ]
    assert manifest["fonts"] == [
        {
            "face": "body",
            "family": "Source Serif",
            "file": "body.woff2",
            "sha256": "abc",
            "licence": "OFL",
        },
        {
            "face": "display",
            "family": "Display",
            "file": "display.woff2",
            "sha256": "def",
            "licence": "OFL",
        },
        {
            "face": "native",
            "family": "News",
            "file": None,
            "sha256": sha256_hex(native_bytes),
            "frame_id": "phone",
            "base": 0,
            "glyphs": 3,
            "bytes": len(native_bytes),
        },
    ]


def test_manifest_rejects_wire_artifacts_without_bytes_or_integer_page() -> None:
    with pytest.raises(TypeError):
        _manifest(
            wire_artifacts=[{"frame_id": "a4", "page_n": 0, "gzip": "not-bytes", "etag": '"p0"'}]
        )
    with pytest.raises(TypeError):
        _manifest(
            wire_artifacts=[{"frame_id": "a4", "page_n": "0", "gzip": b"page-0", "etag": '"p0"'}]
        )
