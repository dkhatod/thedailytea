"""Portable edition bundle export: owner route, typed failures and offline verify/reopen."""

from __future__ import annotations

import io
import json
import os
import sys
import uuid
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import artifact_contract
from app.services.jcs import jcs_bytes
from app.services.reader_plan import wire_artifacts
from tests.edition_manifest_fixtures import (
    ROOT,
    clone_edition,
    fixture_assets,
    insert_synthetic_edition,
    seed_paper,
    simple_plan,
)
from tests.support import make_user
from tests.test_edition_plan_api import auth

pytestmark = pytest.mark.slow

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402

SCRIPT = ROOT / "scripts" / "verify_edition_bundle.py"


async def _edition(
    session: AsyncSession,
) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID, dict[str, Any], dict[str, Any], dict[str, Any]]:
    owner = await make_user(session)
    paper_id = await seed_paper(session, user_id=owner)
    edition_id = uuid.uuid4()
    plan = simple_plan(edition_id, picture="https://user:pass@img.test/private.jpg?token=secret")
    title = plan["pages"][0]["primitives"][0]
    title["lines"] = [{"text": "Harbour note 1", "width_px": 80, "indent_px": 0}]
    plan["pages"][0]["primitives"].append(
        {
            "type": "rows",
            "role": "body",
            "x_px": 0,
            "y_px": 40,
            "w_px": 100,
            "h_px": 20,
            "lines": [{"text": "Second row of print", "width_px": 70, "indent_px": 0}],
        }
    )
    plan["pages"][0]["primitives"].append({"type": "shape", "role": "decor", "shape": []})
    phone = simple_plan(edition_id, frame_id="phone")
    phone["pages"][0]["primitives"][0]["lines"] = [
        {"text": "Phone note", "width_px": 60, "indent_px": 0}
    ]
    edition_id, manifest = await insert_synthetic_edition(
        session,
        user_id=owner,
        paper_id=paper_id,
        plan=plan,
        extra_plans={"phone": phone},
        edition_id=edition_id,
    )
    await session.commit()
    return owner, paper_id, edition_id, manifest, plan, phone


def _rewrite(data: bytes, change: Callable[[dict[str, bytes]], None]) -> bytes:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = {name: archive.read(name) for name in archive.namelist()}
    change(entries)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(entries):
            archive.writestr(name, entries[name])
    return out.getvalue()


def _run_verifier(path: Path) -> tuple[int, dict[str, Any]]:
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    ran = proc.run(
        [sys.executable, str(SCRIPT), str(path), "--json"],
        cwd=ROOT,
        env=env,
        timeout=60,
    )
    assert ran.stdout.strip(), ran.stderr
    return ran.code, json.loads(ran.stdout)


async def _problem(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == code
    assert response.json()["request_id"] == response.headers["x-request-id"]


async def test_owned_edition_exports_verifiable_offline_bundle(
    session: AsyncSession, client: httpx.AsyncClient, tmp_path: Path
) -> None:
    owner, _, edition_id, manifest, plan, phone = await _edition(session)
    await auth(client, session, owner)

    response = await client.get(f"/v1/editions/{edition_id}/bundle")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    assert "attachment" in response.headers["content-disposition"]
    assert ".zip" in response.headers["content-disposition"]
    assert "no-store" in response.headers["cache-control"]
    assert response.headers["x-content-type-options"] == "nosniff"
    again = await client.get(f"/v1/editions/{edition_id}/bundle")
    assert again.status_code == 200
    assert again.content == response.content

    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        names = set(archive.namelist())
        assert archive.testzip() is None
        expected_fonts = [row["file"] for row in manifest["fonts"] if row.get("face") != "native"]
        expected_licences = [
            row["licence"]["file"] for row in manifest["fonts"] if row.get("face") != "native"
        ]
        assert "manifest.json" in names
        assert "index.html" in names
        assert "plans/frame-a4.json" in names
        assert "plans/frame-phone.json" in names
        assert "wire/frame-a4/0.gz" in names
        assert "wire/frame-a4/1.gz" in names
        assert "wire/frame-phone/0.gz" in names
        assert "assets/curated-fonts.css" in names
        for font in expected_fonts:
            assert f"assets/fonts/{font}" in names
        for licence in expected_licences:
            assert f"assets/licenses/{licence}" in names
        assert archive.read("manifest.json") == jcs_bytes(manifest, reject_floats=True)
        assert json.loads(archive.read("manifest.json")) == manifest
        assert archive.read("plans/frame-a4.json") == jcs_bytes(plan)
        assert archive.read("plans/frame-phone.json") == jcs_bytes(phone)
        for frame, source in (("a4", plan), ("phone", phone)):
            for page_n, wire in wire_artifacts(source).items():
                assert archive.read(f"wire/frame-{frame}/{page_n}.gz") == wire.gzip
        html = archive.read("index.html").decode("utf-8")
        assert html.startswith("<!doctype html>")
        assert "Harbour note 1" in html
        assert "Second row of print" in html
        assert "Phone note" in html
        assert "user:pass@" not in html
        assert "token=secret" not in html
        assert manifest["manifest_digest"] in html
        assert "default-src 'none'" in html
        assert "data:font/woff2;base64," in html
        for forbidden in (
            "<script",
            "<link",
            "<img",
            "<iframe",
            "<object",
            "<embed",
            "@import",
            "url(http",
            'src="http',
            'href="http',
        ):
            assert forbidden not in html

    bundle_path = tmp_path / "edition.zip"
    bundle_path.write_bytes(response.content)
    code, report = _run_verifier(bundle_path)
    assert code == 0, report
    assert report["verified"] is True
    assert report["manifest_digest"] == manifest["manifest_digest"]
    assert report["edition_id"] == str(edition_id)
    assert report["frames"] == 2
    assert report["pages"] == 2
    assert report["primitives"] == 5
    assert report["parts"] == 6
    assert report["assets"] >= 10

    tampered_path = tmp_path / "tampered.zip"
    tampered_path.write_bytes(
        _rewrite(
            response.content,
            lambda entries: entries.__setitem__(
                "plans/frame-a4.json",
                entries["plans/frame-a4.json"].replace(b"Harbour note 1", b"Harbour note 2"),
            ),
        )
    )
    code, report = _run_verifier(tampered_path)
    assert code == 1
    assert any(failure["code"] == "part_digest_mismatch" for failure in report["failures"])

    unsafe_path = tmp_path / "unsafe.zip"
    unsafe_path.write_bytes(
        _rewrite(
            response.content,
            lambda entries: entries.__setitem__(
                "index.html",
                entries["index.html"].replace(b"</body>", b"<script>x</script></body>"),
            ),
        )
    )
    code, report = _run_verifier(unsafe_path)
    assert code == 1
    assert any(failure["code"] == "reading_copy_unsafe" for failure in report["failures"])

    stranger = await make_user(session)
    await auth(client, session, stranger)
    for target in (edition_id, uuid.uuid4()):
        await _problem(await client.get(f"/v1/editions/{target}/bundle"), 404, "not_found")


async def test_bundle_refuses_corrupt_owned_and_stays_404_for_foreign(
    session: AsyncSession, client: httpx.AsyncClient
) -> None:
    owner, paper_id, edition_id, _, _, _ = await _edition(session)
    stranger = await make_user(session)
    tampered, _ = await clone_edition(
        session,
        source_edition_id=edition_id,
        user_id=owner,
        paper_id=paper_id,
        number=61,
        invalid_digest=True,
        mutate_manifest=lambda manifest: manifest["edition"].__setitem__("number", 62),
    )
    await auth(client, session, owner)
    await _problem(
        await client.get(f"/v1/editions/{tampered}/bundle"), 503, "edition_manifest_invalid"
    )
    await session.execute(
        text(
            "DELETE FROM edition_plan_wire WHERE edition_id = :e AND user_id = :u"
            " AND frame_id = 'a4' AND page_n = 1"
        ),
        {"e": edition_id, "u": owner},
    )
    await session.commit()
    await _problem(
        await client.get(f"/v1/editions/{edition_id}/bundle"), 503, "edition_artifact_unavailable"
    )
    await auth(client, session, stranger)
    tampered_foreign = await client.get(f"/v1/editions/{tampered}/bundle")
    await _problem(tampered_foreign, 404, "not_found")
    assert tampered_foreign.json()["title"] == "Not Found"
    corrupt_foreign = await client.get(f"/v1/editions/{edition_id}/bundle")
    await _problem(corrupt_foreign, 404, "not_found")
    assert corrupt_foreign.json()["title"] == "Not Found"


async def test_bundle_refuses_corrupt_shipped_asset(
    session: AsyncSession, client: httpx.AsyncClient, tmp_path: Path, monkeypatch
) -> None:
    assets = fixture_assets(tmp_path)
    monkeypatch.setattr(artifact_contract, "SHIPPED_ASSETS", assets)
    owner = await make_user(session)
    paper_id = await seed_paper(session, user_id=owner)
    edition_id = uuid.uuid4()
    plan = simple_plan(edition_id)
    await insert_synthetic_edition(
        session,
        user_id=owner,
        paper_id=paper_id,
        plan=plan,
        edition_id=edition_id,
        assets_root=assets,
    )
    await session.commit()
    font_path = assets.root / "frontend/static/fonts/curated/newsreader-400-opsz16.woff2"
    original = font_path.read_bytes()
    font_path.write_bytes(bytes([original[0] ^ 0x01]) + original[1:])
    await auth(client, session, owner)
    await _problem(
        await client.get(f"/v1/editions/{edition_id}/bundle"), 503, "edition_artifact_unavailable"
    )
    font_path.write_bytes(original)
    response = await client.get(f"/v1/editions/{edition_id}/bundle")
    assert response.status_code == 200, response.text
