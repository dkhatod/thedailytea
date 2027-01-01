"""Contract tests for the independent edition bundle verifier CLI."""

from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import os
import sys
import uuid
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from app.services.artifact_contract import (
    PLAN_MEDIA_TYPE,
    PLAN_SCHEMA_VERSION,
    RENDERER_VERSION,
    WIRE_MEDIA_TYPE,
    compute_manifest_digest,
    json_digest,
)
from app.services.jcs import jcs_bytes
from app.services.reader_plan import json_bytes, wire_artifacts

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402

SCRIPT = ROOT / "scripts" / "verify_edition_bundle.py"


def _digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _build_bundle() -> bytes:
    edition_id = uuid.uuid4()
    paper_id = uuid.uuid4()
    native_bytes = b"native-face-bytes-for-bundle"
    plan = {
        "schema_version": str(PLAN_SCHEMA_VERSION),
        "edition_id": str(edition_id),
        "frame_id": "a4",
        "palette": {"ink": "#111111", "stock": "#ffffff"},
        "reading_order": [{"page_n": 1, "index": 0}],
        "native_face": {
            "woff2_b64": base64.b64encode(native_bytes).decode("ascii"),
            "family": "curated-native-test",
            "base": "test",
            "glyphs": [],
        },
        "pages": [
            {
                "n": 1,
                "role": "contents",
                "primitives": [
                    {
                        "type": "text",
                        "role": "title",
                        "x_px": 0,
                        "y_px": 0,
                        "w_px": 120,
                        "h_px": 24,
                        "size_px": 83.0,
                        "lines": [{"text": "Harbour tide — 潮"}],
                    }
                ],
            }
        ],
    }
    wires = wire_artifacts(plan)
    css = b"@font-face { font-family: 'curated-body'; src: url('/fonts/curated/test.woff2'); }"
    font = b"woff2-body-bytes"
    licence = b"OFL test licence text"
    plan_digest, plan_size = json_digest(plan)
    parts = [
        {
            "mediaType": PLAN_MEDIA_TYPE,
            "digest": plan_digest,
            "size": plan_size,
            "role": "plan",
            "frame": "a4",
            "annotations": {"org.thedailytea.frame": "a4"},
        }
    ]
    for page_n in sorted(wires):
        body = wires[page_n].gzip
        parts.append(
            {
                "mediaType": WIRE_MEDIA_TYPE,
                "digest": _digest(body),
                "size": len(body),
                "role": "wire",
                "frame": "a4",
                "page_n": page_n,
                "annotations": {
                    "org.thedailytea.frame": "a4",
                    "org.thedailytea.page_n": str(page_n),
                },
            }
        )
    manifest: dict[str, object] = {
        "manifest_version": 1,
        "edition": {
            "id": str(edition_id),
            "paper_id": str(paper_id),
            "number": 7,
            "local_date": "2026-12-24",
            "composed_at": "2026-12-24T06:00:00Z",
            "trigger": "manual",
            "scheduled_slot": None,
        },
        "contracts": {
            "plan_schema_version": PLAN_SCHEMA_VERSION,
            "composition_version": "curated/14",
            "renderer_version": RENDERER_VERSION,
        },
        "retention": {
            "mode": "smart_clean",
            "policy_version": 1,
            "decided_at": "2026-12-24T06:00:00Z",
        },
        "snapshots": {
            "frozen_layout_sha256": "sha256:" + "0" * 64,
            "frozen_sources_sha256": "sha256:" + "1" * 64,
        },
        "parts": parts,
        "style_assets": [
            {
                "role": "font_css",
                "mediaType": "text/css; charset=utf-8",
                "digest": _digest(css),
                "size": len(css),
                "annotations": {"org.thedailytea.asset": "curated-fonts.css"},
            }
        ],
        "fonts": [
            {
                "face": "body",
                "family": "Test Serif",
                "file": "test.woff2",
                "mediaType": "font/woff2",
                "digest": _digest(font),
                "size": len(font),
                "licence": {
                    "spdx": "OFL-1.1",
                    "file": "OFL-test.txt",
                    "mediaType": "text/plain; charset=utf-8",
                    "digest": _digest(licence),
                    "size": len(licence),
                },
            },
            {
                "face": "native",
                "frame": "a4",
                "family": "curated-native-test",
                "mediaType": "font/woff2",
                "digest": _digest(native_bytes),
                "size": len(native_bytes),
            },
        ],
        "assets": [],
        "inclusions": [],
    }
    manifest["manifest_digest"] = compute_manifest_digest(manifest)
    html = (
        '<!doctype html><html><head><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" '
        "content=\"default-src 'none'; style-src 'unsafe-inline'; font-src data:\">"
        "<style>@font-face{font-family:'curated-body';src:url(data:font/woff2;base64,"
        + base64.b64encode(font).decode("ascii")
        + ")}</style></head><body><p>Harbour tide — 潮</p></body></html>"
    ).encode("utf-8")
    entries = {
        "manifest.json": jcs_bytes(manifest, reject_floats=True),
        "index.html": html,
        "plans/frame-a4.json": jcs_bytes(plan),
        "wire/frame-a4/0.gz": wires[0].gzip,
        "wire/frame-a4/1.gz": wires[1].gzip,
        "assets/curated-fonts.css": css,
        "assets/fonts/test.woff2": font,
        "assets/licenses/OFL-test.txt": licence,
    }
    return _zip(entries)


PICTURE_BYTES = b"RIFF\x00\x00\x00\x00WEBPstored-rendition"
PICTURE_HEX = hashlib.sha256(PICTURE_BYTES).hexdigest()


def _build_picture_bundle(
    *,
    declared: bool = True,
    include_entry: bool = True,
    stored_bytes: bytes | None = None,
    img_tag: str | None = None,
) -> bytes:
    body = PICTURE_BYTES if stored_bytes is None else stored_bytes
    tag = (
        img_tag
        if img_tag is not None
        else f'<img src="assets/pictures/{PICTURE_HEX}.webp" alt="A photograph" loading="lazy">'
    )

    def change(entries: dict[str, bytes]) -> None:
        manifest = json.loads(entries["manifest.json"])
        if declared:
            manifest["assets"].append(
                {
                    "role": "picture",
                    "reference_only": False,
                    "required": False,
                    "locator_sha256": hashlib.sha256(b"https://img.test/photo.jpg").hexdigest(),
                    "origin": "https://img.test",
                    "mediaType": "image/webp",
                    "digest": _digest(PICTURE_BYTES),
                    "size": len(PICTURE_BYTES),
                    "annotations": {"org.thedailytea.state": "ready"},
                }
            )
        manifest["manifest_digest"] = compute_manifest_digest(manifest)
        entries["manifest.json"] = jcs_bytes(manifest, reject_floats=True)
        if include_entry:
            entries[f"assets/pictures/{PICTURE_HEX}.webp"] = body
        html = entries["index.html"]
        html = html.replace(b"font-src data:", b"font-src data:; img-src 'self'", 1)
        entries["index.html"] = html.replace(b"</body>", tag.encode("utf-8") + b"</body>")

    return _rewrite(_build_bundle(), change)


def _zip(entries: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(entries):
            archive.writestr(name, entries[name])
    return out.getvalue()


def _rewrite(data: bytes, change: Callable[[dict[str, bytes]], None]) -> bytes:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = {name: archive.read(name) for name in archive.namelist()}
    change(entries)
    return _zip(entries)


def _run(path: Path) -> tuple[int, dict[str, Any]]:
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    ran = proc.run(
        [sys.executable, str(SCRIPT), str(path), "--json"],
        cwd=ROOT,
        env=env,
        timeout=30,
    )
    assert ran.stdout.strip(), ran.stderr
    return ran.code, json.loads(ran.stdout)


def test_independent_verifier_accepts_untampered_bundle(tmp_path: Path) -> None:
    path = tmp_path / "edition.zip"
    path.write_bytes(_build_bundle())
    code, report = _run(path)
    assert code == 0, report
    assert report["verified"] is True
    assert report["failures"] == []
    assert report["edition_id"]
    assert report["frames"] == 1
    assert report["pages"] == 1
    assert report["primitives"] == 1
    assert report["parts"] == 3
    assert report["assets"] == 3
    assert report["manifest_digest"].startswith("sha256:")


def test_independent_verifier_rejects_tampered_plan(tmp_path: Path) -> None:
    tampered = _rewrite(
        _build_bundle(),
        lambda entries: entries.__setitem__(
            "plans/frame-a4.json",
            entries["plans/frame-a4.json"].replace(b"Harbour tide", b"Harbour tied"),
        ),
    )
    path = tmp_path / "plan.zip"
    path.write_bytes(tampered)
    code, report = _run(path)
    assert code == 1
    assert report["verified"] is False
    assert any(failure["code"] == "part_digest_mismatch" for failure in report["failures"])


def test_independent_verifier_rejects_tampered_manifest_digest(tmp_path: Path) -> None:
    def change(entries: dict[str, bytes]) -> None:
        manifest = json.loads(entries["manifest.json"])
        manifest["edition"]["number"] = 8
        entries["manifest.json"] = json.dumps(manifest, separators=(",", ":")).encode()

    path = tmp_path / "manifest.zip"
    path.write_bytes(_rewrite(_build_bundle(), change))
    code, report = _run(path)
    assert code == 1
    assert any(failure["code"] == "manifest_digest_mismatch" for failure in report["failures"])


def test_independent_verifier_rejects_tampered_asset(tmp_path: Path) -> None:
    def change(entries: dict[str, bytes]) -> None:
        entries["assets/fonts/test.woff2"] = b"x" + entries["assets/fonts/test.woff2"][1:]

    path = tmp_path / "asset.zip"
    path.write_bytes(_rewrite(_build_bundle(), change))
    code, report = _run(path)
    assert code == 1
    assert any(failure["code"] == "asset_digest_mismatch" for failure in report["failures"])


def test_independent_verifier_rejects_unsafe_reading_copy(tmp_path: Path) -> None:
    def change(entries: dict[str, bytes]) -> None:
        entries["index.html"] = entries["index.html"].replace(
            b"</body>", b"<script>alert(1)</script></body>"
        )

    path = tmp_path / "html.zip"
    path.write_bytes(_rewrite(_build_bundle(), change))
    code, report = _run(path)
    assert code == 1
    assert any(failure["code"] == "reading_copy_unsafe" for failure in report["failures"])


def test_independent_verifier_rejects_missing_and_extra_entries(tmp_path: Path) -> None:
    missing = _rewrite(_build_bundle(), lambda entries: entries.__delitem__("wire/frame-a4/1.gz"))
    missing_path = tmp_path / "missing.zip"
    missing_path.write_bytes(missing)
    code, report = _run(missing_path)
    assert code == 1
    assert any(failure["code"] == "missing_entry" for failure in report["failures"])

    extra = _rewrite(_build_bundle(), lambda entries: entries.__setitem__("notes.txt", b"extra"))
    extra_path = tmp_path / "extra.zip"
    extra_path.write_bytes(extra)
    code, report = _run(extra_path)
    assert code == 1
    assert any(failure["code"] == "unexpected_entry" for failure in report["failures"])


def test_independent_verifier_rejects_bad_wire_projection(tmp_path: Path) -> None:
    def change(entries: dict[str, bytes]) -> None:
        body = gzip.decompress(entries["wire/frame-a4/1.gz"])
        document = json.loads(body)
        document["pages"] = []
        broken = json_bytes(document)
        entries["wire/frame-a4/1.gz"] = gzip.compress(broken, compresslevel=9, mtime=0)

    path = tmp_path / "wire.zip"
    path.write_bytes(_rewrite(_build_bundle(), change))
    code, report = _run(path)
    assert code == 1
    codes = {failure["code"] for failure in report["failures"]}
    assert "part_digest_mismatch" in codes or "wire_invalid" in codes


def test_independent_verifier_accepts_a_valid_stored_picture_bundle(tmp_path: Path) -> None:
    path = tmp_path / "picture.zip"
    path.write_bytes(_build_picture_bundle())
    code, report = _run(path)
    assert code == 0, report
    assert report["verified"] is True
    assert report["failures"] == []
    assert report["assets"] == 4


def test_independent_verifier_rejects_tampered_stored_picture_bytes(tmp_path: Path) -> None:
    tampered = PICTURE_BYTES[:8] + bytes([PICTURE_BYTES[8] ^ 0xFF]) + PICTURE_BYTES[9:]
    path = tmp_path / "picture-tampered.zip"
    path.write_bytes(_build_picture_bundle(stored_bytes=tampered))
    code, report = _run(path)
    assert code == 1
    assert report["verified"] is False
    assert any(
        failure["code"] == "asset_digest_mismatch"
        and failure.get("entry") == f"assets/pictures/{PICTURE_HEX}.webp"
        for failure in report["failures"]
    )


def test_independent_verifier_rejects_an_external_picture_url(tmp_path: Path) -> None:
    path = tmp_path / "picture-external.zip"
    path.write_bytes(
        _build_picture_bundle(img_tag='<img src="https://img.test/photo.webp" alt="A">')
    )
    code, report = _run(path)
    assert code == 1
    assert report["verified"] is False
    assert any(failure["code"] == "reading_copy_unsafe" for failure in report["failures"])


def test_independent_verifier_rejects_undeclared_and_missing_local_pictures(
    tmp_path: Path,
) -> None:
    undeclared_hex = "a" * 64
    undeclared = _build_picture_bundle(
        declared=False,
        include_entry=False,
        img_tag=f'<img src="assets/pictures/{undeclared_hex}.webp" alt="A">',
    )
    undeclared_path = tmp_path / "picture-undeclared.zip"
    undeclared_path.write_bytes(undeclared)
    code, report = _run(undeclared_path)
    assert code == 1
    assert report["verified"] is False
    codes = {failure["code"] for failure in report["failures"]}
    assert "reading_copy_unsafe" in codes

    missing = _build_picture_bundle(include_entry=False)
    missing_path = tmp_path / "picture-missing.zip"
    missing_path.write_bytes(missing)
    code, report = _run(missing_path)
    assert code == 1
    assert report["verified"] is False
    codes = {failure["code"] for failure in report["failures"]}
    assert "missing_entry" in codes
    assert "reading_copy_unsafe" in codes


@pytest.mark.parametrize(
    "img_tag",
    [
        f'<img data-src="assets/pictures/{PICTURE_HEX}.webp" alt="A">',
        f'<img srcset="assets/pictures/{PICTURE_HEX}.webp" alt="A">',
        f'<img src="assets/pictures/{PICTURE_HEX}.webp" srcset="https://img.test/photo.webp">',
        f'<img src=assets/pictures/{PICTURE_HEX}.webp alt="A">',
        f'<img SRC="assets/pictures/{PICTURE_HEX}.webp" data-src="https://img.test/x.webp">',
        '<img alt="A">',
    ],
)
def test_independent_verifier_rejects_obfuscated_picture_attributes(
    tmp_path: Path, img_tag: str
) -> None:
    path = tmp_path / "picture-obfuscated.zip"
    path.write_bytes(_build_picture_bundle(img_tag=img_tag))
    code, report = _run(path)
    assert code == 1
    assert report["verified"] is False
    assert any(failure["code"] == "reading_copy_unsafe" for failure in report["failures"])
