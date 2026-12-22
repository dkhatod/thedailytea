"""The reader's first view of a measured picture: origin down, cache cold, picture still served.

The page-need pass already downloaded the original bytes to measure them; the first view must not
download them again or wait on the source host. Red on base: the route refetches the original.
"""

from __future__ import annotations

import io
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import httpx2 as httpx
import pytest
from PIL import Image
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.db import Database
from app.services import pictures
from app.services.picture_decode import measure_body
from tests.compose_fixtures import seed_item, seed_source
from tests.fixtures_app import app_client
from tests.support import make_user

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"
HELD = "https://example.test/first-view.jpg"


def png(width: int = 1000, height: int = 750) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (30, 90, 140)).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture()
async def client(
    database: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[httpx.AsyncClient]:
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    async with app_client(database) as c:
        yield c


async def auth(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> None:
    raw, digest = tokens.new_session_token()
    from datetime import UTC, datetime, timedelta

    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)


async def measured_item(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    item_id, _version = await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id="first-view",
        title="A story with a measured picture",
        url="https://example.test/story",
        published_at=None,
        payload={"image": {"url": HELD, "alt": "a ferry"}},
    )
    await session.commit()
    return item_id


async def test_origin_offline_after_measurement_serves_the_same_picture_with_zero_fetches(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    item_id = await measured_item(session, user)
    original = png()
    measure_body({"image": {"url": HELD}}, original, url=HELD)
    fetches = 0

    async def offline(url: str) -> bytes:
        nonlocal fetches
        fetches += 1
        raise pictures.PictureUnavailable("origin offline")

    monkeypatch.setattr(pictures, "_fetch", offline)
    await auth(client, session, user)

    for width, snapped in ((300, 480), (1200, 1440)):
        response = await client.get(
            f"/v1/items/{item_id}/picture", params={"url": HELD, "width": width}
        )
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "image/webp"
        assert "immutable" in response.headers["cache-control"]
        assert response.content == pictures.resize(original, snapped)
    assert fetches == 0, "the measured bytes are already held; the origin is not asked again"


async def test_a_stranger_still_gets_404_before_any_stored_original(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    item_id = await measured_item(session, owner)
    measure_body({"image": {"url": HELD}}, png(), url=HELD)
    fetches = 0

    async def offline(url: str) -> bytes:
        nonlocal fetches
        fetches += 1
        raise pictures.PictureUnavailable("origin offline")

    monkeypatch.setattr(pictures, "_fetch", offline)
    await auth(client, session, stranger)
    response = await client.get(f"/v1/items/{item_id}/picture", params={"url": HELD, "width": 480})
    assert response.status_code == 404
    assert fetches == 0


async def test_origin_down_with_no_measured_bytes_is_still_404(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    item_id = await measured_item(session, user)

    async def offline(url: str) -> bytes:
        raise pictures.PictureUnavailable("origin offline")

    monkeypatch.setattr(pictures, "_fetch", offline)
    await auth(client, session, user)
    response = await client.get(f"/v1/items/{item_id}/picture", params={"url": HELD, "width": 480})
    assert response.status_code == 404
