"""Red-first contract tests for the frozen-edition artifact_manifest v1."""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import uuid
from pathlib import Path
from typing import Any, cast

import pytest

from app.services import artifact_contract
from app.services.artifact_contract import (
    FONT_CSS_ASSET_ID,
    MANIFEST_VERSION,
    PLAN_SCHEMA_VERSION,
    RENDERER_VERSION,
    SUPPORTED_PLAN_SCHEMAS,
    ArtifactMissing,
    ManifestInvalid,
    ShippedAssets,
    json_digest,
    renderer_supported,
    sha256_digest,
    validate_manifest,
)
from app.services.artifact_manifest import build_artifact_manifest
from app.services.artifact_verify import (
    check_manifest,
    part_lookup,
    verify_inclusions,
    verify_pinned_assets,
    verify_plan_bytes,
    verify_publish_parts,
    verify_shipped_assets,
    verify_wire_bytes,
)
from app.services.jcs import CanonicalizationError, jcs_bytes
from app.services.reader_plan import wire_artifacts

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "edition_manifest"


def _independent_canonical(value: Any) -> bytes:
    if value is None:
        return b"null"
    if value is True:
        return b"true"
    if value is False:
        return b"false"
    if isinstance(value, int):
        return str(value).encode()
    if isinstance(value, str):
        escaped = json.dumps(value, ensure_ascii=False)
        return escaped.encode("utf-8")
    if isinstance(value, list):
        return b"[" + b",".join(_independent_canonical(item) for item in value) + b"]"
    if isinstance(value, dict):
        keys = sorted(value, key=lambda key: key.encode("utf-16-be"))
        parts = [
            _independent_canonical(key) + b":" + _independent_canonical(value[key]) for key in keys
        ]
        return b"{" + b",".join(parts) + b"}"
    raise TypeError(type(value))


def _asset_root(tmp_path: Path) -> tuple[ShippedAssets, dict[str, Any]]:
    fonts = tmp_path / "frontend/static/fonts/curated"
    licences = tmp_path / "frontend/static/fonts/licenses"
    css = tmp_path / FONT_CSS_ASSET_ID
    fonts.mkdir(parents=True, exist_ok=True)
    licences.mkdir(parents=True, exist_ok=True)
    css.parent.mkdir(parents=True, exist_ok=True)
    font_bytes = b"fixture-font-bytes"
    licence_bytes = b"Fixture OFL licence"
    css_bytes = b"@font-face { font-family: 'fixture'; }"
    (fonts / "fixture-400.woff2").write_bytes(font_bytes)
    (licences / "OFL-fixture.txt").write_bytes(licence_bytes)
    css.write_bytes(css_bytes)
    pins = {
        "assets": {
            FONT_CSS_ASSET_ID: {
                "digest": sha256_digest(css_bytes),
                "size": len(css_bytes),
            },
            "OFL-fixture.txt": {
                "digest": sha256_digest(licence_bytes),
                "size": len(licence_bytes),
            },
        }
    }
    (fonts / "shipped-assets-pins.json").write_text(json.dumps(pins))
    record = {
        "cut": "fixture-400",
        "file": "fixture-400.woff2",
        "typeface": "Fixture",
        "family": "text",
        "licence": "OFL-1.1",
        "sha256": hashlib.sha256(font_bytes).hexdigest(),
        "bytes": len(font_bytes),
    }
    return ShippedAssets(root=tmp_path), record


def _inputs(tmp_path: Path) -> dict[str, Any]:
    assets, font = _asset_root(tmp_path)
    edition_id = uuid.UUID("11111111-1111-1111-1111-111111111111")
    paper_id = uuid.UUID("22222222-2222-2222-2222-222222222222")
    version_id = uuid.UUID("33333333-3333-3333-3333-333333333333")
    item_id = uuid.UUID("44444444-4444-4444-4444-444444444444")
    source_id = uuid.UUID("55555555-5555-5555-5555-555555555555")
    plan = {
        "schema_version": "15",
        "edition_id": str(edition_id),
        "frame_id": "a4",
        "page_count": 1,
        "pages": [
            {
                "n": 1,
                "primitives": [
                    {
                        "type": "picture",
                        "url": "https://img.test/a.jpg?token=secret",
                        "clip": {"cutout_src": "https://img.test/a-cut.webp"},
                    }
                ],
            }
        ],
        "native_face": {
            "family": "Fixture Native",
            "woff2_b64": base64.b64encode(b"native-bytes").decode(),
            "base": 0,
            "glyphs": 1,
        },
    }
    reason = [{"kind": "limit", "code": "printed", "params": {"section": "read"}}]
    full_wire = wire_artifacts(plan)[0]
    return {
        "assets": assets,
        "kwargs": {
            "edition": {
                "id": edition_id,
                "paper_id": paper_id,
                "number": 1,
                "local_date": "2026-12-23",
                "composed_at": "2026-12-23T06:00:00Z",
                "trigger": "schedule",
                "scheduled_slot": "2026-12-23T06:00:00Z",
            },
            "style_snapshot": {"engine": "curated", "style": {"name": "magazine", "version": "1"}},
            "source_snapshot": {"items": ["one"]},
            "composition_version": "curated/14",
            "plan_schema_version": PLAN_SCHEMA_VERSION,
            "renderer_version": RENDERER_VERSION,
            "page_plans": {"a4": plan},
            "wire_artifacts": [
                {
                    "frame_id": "a4",
                    "page_n": 0,
                    "gzip": full_wire.gzip,
                    "etag": full_wire.etag,
                }
            ],
            "fonts": [font],
            "inclusions": [
                {
                    "item_version_id": version_id,
                    "item_id": item_id,
                    "source_id": source_id,
                    "group": "read",
                    "position": 0,
                    "reasons": reason,
                }
            ],
        },
    }


def _built(**kwargs: Any) -> dict[str, Any]:
    return cast(dict[str, Any], build_artifact_manifest(**kwargs))


def _manifest(tmp_path: Path, **overrides: Any) -> dict[str, Any]:
    data = _inputs(tmp_path)
    kwargs = {**data["kwargs"], **overrides}
    return _built(**kwargs, assets_root=data["assets"])


def test_manifest_jcs_vector_and_digest(tmp_path: Path) -> None:
    assert jcs_bytes({"a": 1.0}) == b'{"a":1}'
    assert json.dumps({"a": 1.0}, sort_keys=True, separators=(",", ":")) == '{"a":1.0}'
    assert jcs_bytes({"a": -0.0}) == b'{"a":0}'
    assert jcs_bytes({"a": 1e21}) == b'{"a":1e+21}'
    assert jcs_bytes({"a": 1e-7}) == b'{"a":1e-7}'
    assert jcs_bytes({"U0001f600": 1, "": 2}) == '{"U0001f600":1,"":2}'.encode()
    assert jcs_bytes({"b": 2, "a": 1}) == b'{"a":1,"b":2}'
    with pytest.raises(CanonicalizationError):
        jcs_bytes(float("nan"))
    with pytest.raises(CanonicalizationError):
        jcs_bytes(2**53)
    with pytest.raises(CanonicalizationError):
        jcs_bytes("\ud800")
    manifest = _manifest(tmp_path)
    body = {key: value for key, value in manifest.items() if key != "manifest_digest"}
    expected = "sha256:" + hashlib.sha256(_independent_canonical(body)).hexdigest()
    assert manifest["manifest_digest"] == expected
    assert manifest["manifest_version"] == MANIFEST_VERSION
    mutated = copy.deepcopy(manifest)
    mutated["edition"]["number"] = 2
    mutated["manifest_digest"] = (
        "sha256:"
        + hashlib.sha256(
            _independent_canonical({k: v for k, v in mutated.items() if k != "manifest_digest"})
        ).hexdigest()
    )
    assert mutated["manifest_digest"] != manifest["manifest_digest"]
    reordered = {key: manifest[key] for key in reversed(list(manifest))}
    assert validate_manifest(reordered) is not None
    annotated = copy.deepcopy(manifest)
    annotated["parts"][0]["annotations"]["org.example.extra"] = "ignored"
    annotated["manifest_digest"] = (
        "sha256:"
        + hashlib.sha256(
            _independent_canonical({k: v for k, v in annotated.items() if k != "manifest_digest"})
        ).hexdigest()
    )
    assert validate_manifest(annotated) is not None
    annotated["parts"][0]["annotations"]["org.example.extra"] = "changed"
    with pytest.raises(ManifestInvalid) as raised:
        validate_manifest(annotated)
    assert raised.value.failure == "manifest_digest_mismatch"


def test_manifest_rejects_float_unsafe_int_and_bad_digest(tmp_path: Path) -> None:
    manifest = _manifest(tmp_path)
    cases: list[dict[str, Any]] = []
    float_case = copy.deepcopy(manifest)
    float_case["contracts"]["plan_schema_version"] = 14.0
    cases.append(float_case)
    unsafe = copy.deepcopy(manifest)
    unsafe["edition"]["number"] = 2**53
    cases.append(unsafe)
    uppercase = copy.deepcopy(manifest)
    uppercase["manifest_digest"] = uppercase["manifest_digest"].upper()
    cases.append(uppercase)
    short = copy.deepcopy(manifest)
    short["parts"][0]["digest"] = "sha256:abc"
    cases.append(short)
    duplicate = copy.deepcopy(manifest)
    duplicate["parts"].append(copy.deepcopy(duplicate["parts"][0]))
    cases.append(duplicate)
    for root_key in (
        "edition",
        "contracts",
        "retention",
        "snapshots",
        "parts",
        "style_assets",
        "fonts",
        "assets",
        "inclusions",
    ):
        missing = copy.deepcopy(manifest)
        del missing[root_key]
        cases.append(missing)
    unsorted = copy.deepcopy(manifest)
    unsorted["parts"] = list(reversed(unsorted["parts"]))
    cases.append(unsorted)
    for case in cases:
        with pytest.raises(ManifestInvalid):
            validate_manifest(case)


def test_publish_fails_closed_on_missing_or_changed_shipped_asset(tmp_path: Path) -> None:
    data = _inputs(tmp_path)
    assets = data["assets"]
    manifest = _built(**data["kwargs"], assets_root=assets)
    css = assets.root / FONT_CSS_ASSET_ID
    fonts = assets.root / "frontend/static/fonts/curated"
    licences = assets.root / "frontend/static/fonts/licenses"
    font_path = fonts / "fixture-400.woff2"
    licence_path = licences / "OFL-fixture.txt"
    original = {path: path.read_bytes() for path in (css, font_path, licence_path)}
    for path in (css, font_path, licence_path):
        path.unlink()
        with pytest.raises(ArtifactMissing):
            _built(**data["kwargs"], assets_root=assets)
        path.write_bytes(original[path] + b"x")
        with pytest.raises(ArtifactMissing):
            _built(**data["kwargs"], assets_root=assets)
        path.write_bytes(original[path])
    restored = _built(**data["kwargs"], assets_root=assets)
    assert restored["manifest_digest"] == manifest["manifest_digest"]
    font_entry = next(row for row in restored["fonts"] if row["face"] == "fixture-400")
    assert font_entry["digest"] == sha256_digest(original[font_path])
    assert font_entry["size"] == len(original[font_path])
    css_entry = restored["style_assets"][0]
    assert css_entry["digest"] == sha256_digest(original[css])
    assert font_entry["licence"]["digest"] == sha256_digest(original[licence_path])


def test_manifest_parts_match_stored_plan_and_wire_exactly(tmp_path: Path) -> None:
    data = _inputs(tmp_path)
    manifest = _built(**data["kwargs"], assets_root=data["assets"])
    plan = data["kwargs"]["page_plans"]["a4"]
    wire = data["kwargs"]["wire_artifacts"][0]
    lookup = part_lookup(manifest)
    plan_part = lookup[("plan", "a4", -1)]
    wire_part = lookup[("wire", "a4", 0)]
    digest, size = json_digest(plan)
    assert plan_part["digest"] == digest and plan_part["size"] == size
    assert wire_part["digest"] == sha256_digest(wire["gzip"])
    assert wire_part["size"] == len(wire["gzip"])
    assert verify_plan_bytes(plan_part, plan) == []
    assert verify_wire_bytes(wire_part, wire["gzip"], wire["etag"]) == []
    assert (
        verify_publish_parts(
            manifest, data["kwargs"]["page_plans"], data["kwargs"]["wire_artifacts"]
        )
        == []
    )
    assert verify_publish_parts(
        manifest,
        data["kwargs"]["page_plans"],
        [
            *data["kwargs"]["wire_artifacts"],
            {"frame_id": "a4", "page_n": 1, "gzip": b"x", "etag": '"x"'},
        ],
    )
    assert verify_wire_bytes(wire_part, wire["gzip"] + b"x", wire["etag"])
    assert verify_wire_bytes(wire_part, wire["gzip"], '"wrong"')
    changed_plan = copy.deepcopy(plan)
    changed_plan["pages"][0]["n"] = 2
    assert verify_publish_parts(manifest, {"a4": changed_plan}, data["kwargs"]["wire_artifacts"])


def test_reference_only_assets_never_leak_and_permanent_fails_closed(tmp_path: Path) -> None:
    manifest = _manifest(tmp_path)
    assets = manifest["assets"]
    assert len(assets) == 2
    for row in assets:
        assert row["reference_only"] is True
        assert row["required"] is False
        assert row["digest"] is None and row["mediaType"] is None and row["size"] is None
        assert row["locator_sha256"].startswith("sha256:")
    signed = next(
        row for row in assets if row["origin"] == "https://img.test" and "source_url" not in row
    )
    assert signed["locator_sha256"] == sha256_digest(b"https://img.test/a.jpg?token=secret")
    assert all("token=secret" not in json.dumps(row) for row in assets)
    data = _inputs(tmp_path)
    with pytest.raises(ArtifactMissing):
        _built(**data["kwargs"], assets_root=data["assets"], retention_mode="permanent")
    no_pictures = _inputs(tmp_path)
    plan = no_pictures["kwargs"]["page_plans"]["a4"]
    plan["pages"][0]["primitives"] = []
    permanent = _built(
        **no_pictures["kwargs"], assets_root=no_pictures["assets"], retention_mode="permanent"
    )
    assert permanent["retention"]["mode"] == "permanent"
    assert verify_pinned_assets(permanent, None) == []
    pinned = copy.deepcopy(manifest)
    pinned["retention"]["mode"] = "permanent"
    pinned["assets"] = [
        {
            "role": "picture",
            "reference_only": False,
            "required": True,
            "locator_sha256": sha256_digest(b"https://img.test/pinned.webp"),
            "origin": "https://img.test",
            "mediaType": "image/webp",
            "digest": sha256_digest(b"pinned-bytes"),
            "size": len(b"pinned-bytes"),
            "annotations": {},
        }
    ]
    pinned["manifest_digest"] = (
        "sha256:"
        + hashlib.sha256(
            _independent_canonical({k: v for k, v in pinned.items() if k != "manifest_digest"})
        ).hexdigest()
    )
    validate_manifest(pinned)
    assert verify_pinned_assets(pinned, None)[0].code == "missing"
    assert verify_pinned_assets(pinned, lambda _digest: b"pinned-bytes") == []
    assert verify_pinned_assets(pinned, lambda _digest: b"wrong")[0].code == "digest_mismatch"


def test_stored_optional_picture_rows_are_valid_in_smart_clean(tmp_path: Path) -> None:
    manifest = _manifest(tmp_path)
    stored = copy.deepcopy(manifest)
    row = stored["assets"][0]
    body = b"edition-webp"
    row.update(
        {
            "reference_only": False,
            "required": False,
            "mediaType": "image/webp",
            "digest": sha256_digest(body),
            "size": len(body),
            "annotations": {"org.thedailytea.state": "ready"},
        }
    )
    stored["manifest_digest"] = (
        "sha256:"
        + hashlib.sha256(
            _independent_canonical({k: v for k, v in stored.items() if k != "manifest_digest"})
        ).hexdigest()
    )
    validate_manifest(stored)
    required = copy.deepcopy(stored)
    required["assets"][0]["required"] = True
    required["manifest_digest"] = (
        "sha256:"
        + hashlib.sha256(
            _independent_canonical({k: v for k, v in required.items() if k != "manifest_digest"})
        ).hexdigest()
    )
    with pytest.raises(ManifestInvalid):
        validate_manifest(required)


def test_font_byte_flip_and_manifest_tamper_fail_closed(tmp_path: Path) -> None:
    data = _inputs(tmp_path)
    assets = data["assets"]
    manifest = _built(**data["kwargs"], assets_root=assets)
    assert verify_shipped_assets(manifest, assets.root) == []
    font_path = assets.root / "frontend/static/fonts/curated/fixture-400.woff2"
    original = font_path.read_bytes()
    font_path.write_bytes(b"X" + original[1:])
    failures = verify_shipped_assets(manifest, assets.root)
    assert any(failure.kind == "font" and failure.code == "digest_mismatch" for failure in failures)
    font_path.write_bytes(original)
    assert verify_shipped_assets(manifest, assets.root) == []
    tampered = copy.deepcopy(manifest)
    tampered["edition"]["number"] = 99
    validated, failures = check_manifest(tampered)
    assert validated is None
    assert failures[0].code == "manifest_digest_mismatch"


def test_provenance_view_uses_exact_inclusions(tmp_path: Path) -> None:
    data = _inputs(tmp_path)
    manifest = _built(**data["kwargs"], assets_root=data["assets"])
    inclusion = manifest["inclusions"][0]
    reasons = data["kwargs"]["inclusions"][0]["reasons"]
    assert inclusion["reasons_digest"] == sha256_digest(jcs_bytes(reasons))
    stored = [
        {
            "item_version_id": inclusion["item_version_id"],
            "item_id": inclusion["item_id"],
            "source_id": inclusion["source_id"],
            "rundown_group": inclusion["group"],
            "position": inclusion["position"],
            "reasons": reasons,
        }
    ]
    assert verify_inclusions(manifest, stored) == []
    stored[0]["position"] = 5
    assert verify_inclusions(manifest, stored)[0].code == "mismatch"


def _fresh_manifest(tmp_path: Path) -> dict[str, Any]:
    data = _inputs(tmp_path)
    edition = {**data["kwargs"]["edition"], "id": str(uuid.uuid4())}
    return _built(**{**data["kwargs"], "edition": edition}, assets_root=data["assets"])


def test_manifest_validation_reuses_cached_proof_for_equal_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = _fresh_manifest(tmp_path)
    digest_calls = 0
    compute = artifact_contract.compute_manifest_digest

    def counting(value: Any) -> str:
        nonlocal digest_calls
        digest_calls += 1
        return compute(value)

    monkeypatch.setattr(artifact_contract, "compute_manifest_digest", counting)
    reordered = {key: manifest[key] for key in reversed(list(manifest))}
    assert validate_manifest(copy.deepcopy(reordered)) is not None
    assert digest_calls == 0
    assert validate_manifest(manifest) is manifest
    assert digest_calls == 0


def test_manifest_validation_cache_rejects_changed_or_retyped_manifest(
    tmp_path: Path,
) -> None:
    manifest = _fresh_manifest(tmp_path)
    valid = copy.deepcopy(manifest)
    assert validate_manifest(copy.deepcopy(manifest)) is not None
    for value in (2, True, 2.0):
        tampered = copy.deepcopy(manifest)
        tampered["edition"]["number"] = value
        with pytest.raises(ManifestInvalid) as raised:
            validate_manifest(tampered)
        assert raised.value.failure in {"manifest_digest_mismatch", "edition_invalid", "float"}
    mutated = copy.deepcopy(manifest)
    mutated["parts"][0]["annotations"]["org.example.extra"] = "cache-bypass"
    with pytest.raises(ManifestInvalid) as raised:
        validate_manifest(mutated)
    assert raised.value.failure == "manifest_digest_mismatch"
    manifest["edition"]["number"] = 3
    with pytest.raises(ManifestInvalid) as raised:
        validate_manifest(manifest)
    assert raised.value.failure == "manifest_digest_mismatch"
    assert validate_manifest(valid) is not None


def test_renderer_retirement_gate_keeps_stored_contracts_supported() -> None:
    fixture = json.loads((FIXTURES / "stored_contracts.json").read_text())
    for contract in fixture["contracts"]:
        assert renderer_supported(contract["renderer_version"], contract["plan_schema_version"]), (
            contract
        )
    assert renderer_supported(RENDERER_VERSION, PLAN_SCHEMA_VERSION)
    assert not renderer_supported("page-plan/11", 11)
    assert frozenset({14, 15, 16}) == SUPPORTED_PLAN_SCHEMAS
