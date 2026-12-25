"""Edition-bound picture renditions: storage, scope, append-only and publish path."""

from __future__ import annotations

import hashlib
import io
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, cast

import httpx
import pytest
from PIL import Image
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.repositories.edition_pictures import EditionPictureRepo
from app.services import edition_pictures, picture_sources, pictures
from app.services.picture_bytes_store import remember_facts
from tests.compose_fixtures import seed_profile
from tests.manifest_rows import insert_edition_row
from tests.support import make_user

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"
NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)
URL = "https://example.test/edition-picture.jpg"


def _digest(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def _png(colour: tuple[int, int, int] = (30, 90, 160)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (1200, 750), colour).save(out, format="PNG")
    return out.getvalue()


async def auth(api: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> None:
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    api.cookies.set(COOKIE, raw)


async def _edition(session: AsyncSession, *, user_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    paper_id = await seed_profile(session, user_id=user_id)
    edition_id = uuid.uuid4()
    await insert_edition_row(session, edition_id=edition_id, paper_id=paper_id, user_id=user_id)
    return edition_id, paper_id


def _row(edition_id: uuid.UUID, body: bytes, *, digest: str | None = None) -> dict[str, Any]:
    return {
        "edition_id": edition_id,
        "digest": digest or _digest(body),
        "source_digest": "a" * 64,
        "input_digest": "a" * 64,
        "transform": "rendition-v1",
        "source_transform": None,
        "source_url": URL,
        "credit": "Photo: Ana Ruiz",
        "media_type": "image/webp",
        "width_px": 480,
        "height_px": 300,
        "bytes": body,
    }


@pytest.fixture(autouse=True)
def _isolated_stores(tmp_path, monkeypatch):
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    return tmp_path


async def test_the_edition_picture_route_serves_stored_bytes_without_the_source(
    api: httpx.AsyncClient, session: AsyncSession, monkeypatch
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    edition_id, _ = await _edition(session, user_id=owner)
    body = b"stored-webp-bytes"
    digest = _digest(body)
    repo = EditionPictureRepo(session, user_id=owner)
    await repo.add(edition_id=edition_id, rows=[_row(edition_id, body)])
    await session.commit()

    async def forbidden_fetch(url: str) -> bytes:
        raise AssertionError("a stored edition picture never refetches the source")

    def forbidden_origin(address: str, **kwargs: object) -> bytes | None:
        raise AssertionError("a stored edition picture never reads the disposable origin store")

    monkeypatch.setattr(picture_sources, "_fetch", forbidden_fetch)
    monkeypatch.setattr(pictures, "_fetch", forbidden_fetch)
    monkeypatch.setattr(pictures, "_stored_origin", forbidden_origin)

    await auth(api, session, owner)
    response = await api.get(f"/v1/editions/{edition_id}/pictures/{digest}.webp")
    assert response.status_code == 200, response.text
    assert response.content == body
    assert response.headers["content-type"] == "image/webp"
    assert response.headers["cache-control"] == edition_pictures.RENDITION_CACHE_CONTROL
    etag = response.headers["etag"]
    assert etag == f'"{digest}"'

    cached = await api.get(
        f"/v1/editions/{edition_id}/pictures/{digest}.webp",
        headers={"if-none-match": etag},
    )
    assert cached.status_code == 304
    assert cached.content == b""

    wrong = await api.get(f"/v1/editions/{edition_id}/pictures/{'b' * 64}.webp")
    assert wrong.status_code == 404
    absent = await api.get(f"/v1/editions/{edition_id}/pictures/{'c' * 64}.webp")
    assert absent.status_code == 404

    await auth(api, session, stranger)
    foreign = await api.get(f"/v1/editions/{edition_id}/pictures/{digest}.webp")
    assert foreign.status_code == 404


async def test_a_corrupt_or_missing_row_fails_closed_without_a_refetch(
    api: httpx.AsyncClient, session: AsyncSession, monkeypatch
) -> None:
    owner = await make_user(session)
    edition_id, _ = await _edition(session, user_id=owner)
    corrupt_digest = "d" * 64
    repo = EditionPictureRepo(session, user_id=owner)
    await repo.add(
        edition_id=edition_id,
        rows=[_row(edition_id, b"not-the-digest", digest=corrupt_digest)],
    )
    await session.commit()

    async def forbidden_fetch(url: str) -> bytes:
        raise AssertionError("a missing or corrupt edition picture never refetches")

    monkeypatch.setattr(picture_sources, "_fetch", forbidden_fetch)
    monkeypatch.setattr(pictures, "_fetch", forbidden_fetch)
    await auth(api, session, owner)

    corrupt = await api.get(f"/v1/editions/{edition_id}/pictures/{corrupt_digest}.webp")
    assert corrupt.status_code == 404

    await session.execute(
        text("DELETE FROM edition_pictures WHERE edition_id = :e AND digest = :d"),
        {"e": edition_id, "d": corrupt_digest},
    )
    await session.commit()
    missing = await api.get(f"/v1/editions/{edition_id}/pictures/{corrupt_digest}.webp")
    assert missing.status_code == 404


async def test_the_edition_picture_table_is_append_only_and_user_scoped(
    session: AsyncSession,
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    edition_id, _ = await _edition(session, user_id=owner)
    body = b"stored-webp-bytes"
    repo = EditionPictureRepo(session, user_id=owner)
    await repo.add(edition_id=edition_id, rows=[_row(edition_id, body)])
    assert await repo.read(edition_id=edition_id, digest=_digest(body)) is not None
    other = EditionPictureRepo(session, user_id=stranger)
    assert await other.read(edition_id=edition_id, digest=_digest(body)) is None
    with pytest.raises(DBAPIError):
        async with session.begin_nested():
            await session.execute(
                text("UPDATE edition_pictures SET credit = 'changed' WHERE edition_id = :e"),
                {"e": edition_id},
            )


async def test_publish_stores_a_readable_rendition_with_the_edition(
    api: httpx.AsyncClient, session: AsyncSession, monkeypatch
) -> None:
    import gzip
    import json

    from app.curated.contracts.common import SCHEMA_VERSION
    from app.curated.styles import load_style
    from app.repositories.edition_writes import EditionWriteRepo
    from app.repositories.page_plans import EditionPagePlanRepo
    from app.services.artifact_contract import PLAN_SCHEMA_VERSION, RENDERER_VERSION
    from app.services.artifact_manifest import build_artifact_manifest, font_records
    from app.services.composed import Composed
    from app.services.composer_record import CURRENT_VERSION
    from app.services.edition_publish import write_edition
    from app.services.reader_plan import wire_artifacts

    owner = await make_user(session)
    paper_id = await seed_profile(session, user_id=owner)
    original = _png()
    remember_facts({"capacity": {"px_w": 1200, "px_h": 750}}, URL, original)
    edition_id = uuid.uuid4()
    base_plan: dict[str, object] = {
        "schema_version": str(SCHEMA_VERSION),
        "edition_id": str(edition_id),
        "frame_id": "a4",
        "pages": [
            {
                "n": 1,
                "role": "contents",
                "primitives": [
                    {
                        "type": "picture",
                        "role": "picture",
                        "x_px": 0,
                        "y_px": 0,
                        "w_px": 200,
                        "h_px": 125,
                        "src": URL,
                        "alt": "A photograph",
                        "credit": "Photo: Ana Ruiz",
                        "picture_item_id": "i1",
                        "picture_scale": {
                            "basis": "unstated",
                            "fit": "cover",
                            "role": "detail",
                            "reasons": [],
                        },
                    }
                ],
            }
        ],
    }
    enriched, picture_rows = await edition_pictures.bind_plans(
        edition_id=edition_id, page_plans={"a4": base_plan}
    )
    assert len(picture_rows) == 1
    wire_rows = tuple(
        {
            "frame_id": frame_id,
            "page_n": page_n,
            "gzip": artifact.gzip,
            "etag": artifact.etag,
        }
        for frame_id, plan in enriched.items()
        for page_n, artifact in wire_artifacts(plan).items()
    )
    manifest = build_artifact_manifest(
        edition={
            "id": edition_id,
            "paper_id": paper_id,
            "number": 1,
            "local_date": NOW.date(),
            "composed_at": NOW,
            "trigger": "manual",
            "scheduled_slot": None,
        },
        style_snapshot={},
        source_snapshot={},
        composition_version=CURRENT_VERSION,
        plan_schema_version=PLAN_SCHEMA_VERSION,
        renderer_version=RENDERER_VERSION,
        page_plans=enriched,
        wire_artifacts=wire_rows,
        fonts=font_records(load_style()),
        item_rows=(),
        inclusions=(),
        picture_assets=edition_pictures.manifest_assets(enriched, picture_rows),
    )
    manifest_assets = cast("list[dict[str, Any]]", manifest["assets"])
    stored_assets = [row for row in manifest_assets if row.get("reference_only") is False]
    assert len(stored_assets) == 1
    assert stored_assets[0]["annotations"]["org.thedailytea.credit"] == "Photo: Ana Ruiz"
    composed = Composed(
        edition_id=edition_id,
        profile_id=paper_id,
        user_id=owner,
        number=1,
        local_date=NOW.date(),
        composed_at=NOW,
        trigger="manual",
        frozen_layout={},
        frozen_sources={},
        composer_version=CURRENT_VERSION,
        item_rows=[],
        cut_rows=[],
        window_cuts=0,
        seen_cuts=0,
        page_count=1,
        ceiling_cuts=0,
        geometry={},
        type_spec={},
        composer_plan={
            "editorial": {"schema_version": SCHEMA_VERSION},
            "critic": {},
            "left_out": [],
        },
        page_plans=enriched,
        wire_rows=wire_rows,
        artifact_manifest=manifest,
        picture_rows=picture_rows,
    )
    await write_edition(
        EditionWriteRepo(session),
        composed,
        page_plans=EditionPagePlanRepo(session, user_id=owner),
    )
    await session.commit()

    rows = (
        (
            await session.execute(
                text(
                    "SELECT digest, source_digest, input_digest, transform, source_transform,"
                    " source_url, credit, media_type, width_px, height_px, bytes"
                    " FROM edition_pictures WHERE edition_id = :e AND user_id = :u"
                ),
                {"e": edition_id, "u": owner},
            )
        )
        .mappings()
        .all()
    )
    assert len(rows) == 1
    row: dict[str, Any] = dict(rows[0])
    stored = cast("bytes", row.pop("bytes"))
    assert row["digest"] == _digest(stored)
    assert row["source_digest"] == _digest(original)
    assert row["input_digest"] == row["source_digest"]
    assert row["transform"] == "rendition-v1"
    assert row["source_transform"] is None
    assert row["source_url"] == URL
    assert row["credit"] == "Photo: Ana Ruiz"
    assert row["media_type"] == "image/webp"
    assert row["width_px"] > 0 and row["height_px"] > 0
    with Image.open(io.BytesIO(stored)) as image:
        assert image.format == "WEBP"
        assert image.size == (row["width_px"], row["height_px"])
    from app.services.account_export import export_account

    exported = await export_account(session, user_id=owner)
    assert exported["packet"]["edition_pictures"][0]["digest"] == row["digest"]
    assert exported["packet"]["edition_pictures"][0]["bytes_base64"]

    plan = cast(
        "dict[str, Any]",
        await session.scalar(
            text(
                "SELECT page_plan FROM edition_page_plans"
                " WHERE edition_id = :e AND user_id = :u AND frame_id = 'a4'"
            ),
            {"e": edition_id, "u": owner},
        ),
    )
    picture = plan["pages"][0]["primitives"][0]
    assert picture["src"] == URL
    assert picture["credit"] == "Photo: Ana Ruiz"
    stated = picture["picture_rendition"]
    assert stated["state"] == "stored"
    assert stated["digest"] == row["digest"]
    assert stated["source_digest"] == row["source_digest"]
    assert stated["transform"] == "rendition-v1"
    assert stated["stored_px"] == [row["width_px"], row["height_px"]]

    wire = await session.scalar(
        text(
            "SELECT gzip FROM edition_plan_wire"
            " WHERE edition_id = :e AND user_id = :u AND frame_id = 'a4' AND page_n = 0"
        ),
        {"e": edition_id, "u": owner},
    )
    assert isinstance(wire, (bytes, bytearray))
    projected = json.loads(gzip.decompress(bytes(wire)))
    wire_picture = projected["pages"][0]["primitives"][0]
    assert wire_picture["picture_rendition"]["digest"] == row["digest"]
    assert wire_picture["picture_rendition"]["state"] == "stored"

    bundle = await api.get(f"/v1/editions/{edition_id}/bundle")
    assert bundle.status_code == 401 or bundle.status_code == 404
    await auth(api, session, owner)
    bundle = await api.get(f"/v1/editions/{edition_id}/bundle")
    assert bundle.status_code == 200, bundle.text
    import zipfile

    archive = zipfile.ZipFile(io.BytesIO(bundle.content))
    assert archive.read(f"assets/pictures/{row['digest']}.webp") == stored
    assert f"assets/pictures/{row['digest']}.webp" in archive.read("index.html").decode()

    async def forbidden_fetch(url: str) -> bytes:
        raise AssertionError("reading the published edition never refetches the source")

    monkeypatch.setattr(picture_sources, "_fetch", forbidden_fetch)
    monkeypatch.setattr(pictures, "_fetch", forbidden_fetch)
    response = await api.get(f"/v1/editions/{edition_id}/pictures/{row['digest']}.webp")
    assert response.status_code == 200, response.text
    assert response.content == stored
