"""The picture route: what it refuses, what it guards and what it never proves twice.

Red-first: every case here runs the route through its HTTP contract. Cached pictures, digest
revalidation and byte-change coverage live in `test_picture_cache_api_db.py`.
"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.db import Database
from app.repositories.pictures import PictureScopeRepo
from tests.compose_fixtures import seed_item, seed_source
from tests.fixtures_app import app_client
from tests.support import make_user

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"
HELD = "https://example.test/held.jpg"
OTHER = "https://example.test/somebody-elses.jpg"


@pytest.fixture()
async def client(
    database: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[httpx.AsyncClient]:
    # Local, not `api`: it needs `tmp_path` for a per-test picture cache.
    # One cache per test, so a stored picture can never leak between cases.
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


async def item_with_picture(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    """One stored item whose payload holds `HELD` as its picture."""
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    item_id, _version = await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id="with-picture",
        title="A story with a picture",
        url="https://example.test/story",
        published_at=None,
        payload={"image": {"url": HELD, "alt": "a ferry"}},
    )
    await session.commit()
    return item_id


async def test_an_avif_original_is_resized_not_refused(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The Verge serves `.avif`; Pillow 13 decodes it, so the pipeline must not 404 on the format.

    This is the red-first answer to "why do the .avif pictures fall back to a label": not the
    content type, not the guard, not the decoder. The case stubs only the network (a real AVIF
    encode from Pillow) so a refusal here would name the resize, and nothing else.
    """
    import io

    from PIL import Image

    from app.services import pictures as picture_service

    async def avif(url: str) -> bytes:
        image = Image.new("RGB", (1000, 642), (30, 90, 140))
        out = io.BytesIO()
        image.save(out, format="AVIF", quality=60)
        return out.getvalue()

    monkeypatch.setattr(picture_service, "_fetch", avif)
    user = await make_user(session)
    source_id = await seed_source(session, user_id=user, alias="alpha")
    avif_url = "https://example.test/photo.avif?w=300"
    item_id, _version = await seed_item(
        session,
        user_id=user,
        source_id=source_id,
        external_id="avif",
        title="A story with an AVIF picture",
        url="https://example.test/avif",
        published_at=None,
        payload={"image": {"url": avif_url}},
    )
    await session.commit()
    await auth(client, session, user)

    response = await client.get(
        f"/v1/items/{item_id}/picture", params={"url": avif_url, "width": 480}
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "image/webp"
    assert response.headers["cache-control"] == "private, no-cache"
    assert response.headers["etag"] == f'"{hashlib.sha256(response.content).hexdigest()}"'
    from io import BytesIO

    with Image.open(BytesIO(response.content)) as image:
        assert (image.width, image.format) == (480, "WEBP")


async def test_a_url_the_item_does_not_hold_is_a_404(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A url is not a capability, even for the reader's own item."""
    user = await make_user(session)
    item_id = await item_with_picture(session, user)
    await auth(client, session, user)
    response = await client.get(f"/v1/items/{item_id}/picture", params={"url": OTHER, "width": 960})
    assert response.status_code == 404


async def test_a_refused_destination_is_a_404_not_a_500(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The fetch layer's guard, wired: a private address the item holds is still not fetched."""
    user = await make_user(session)
    source_id = await seed_source(session, user_id=user, alias="alpha")
    private = "http://127.0.0.1:9/secret.png"
    item_id, _version = await seed_item(
        session,
        user_id=user,
        source_id=source_id,
        external_id="private",
        title="A story holding a private address",
        url="https://example.test/private",
        published_at=None,
        payload={"image": {"url": private}},
    )
    await session.commit()
    await auth(client, session, user)
    response = await client.get(
        f"/v1/items/{item_id}/picture", params={"url": private, "width": 480}
    )
    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


async def test_an_unknown_item_is_a_404(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await make_user(session)
    await auth(client, session, user)
    response = await client.get(
        f"/v1/items/{uuid.uuid4()}/picture", params={"url": HELD, "width": 480}
    )
    assert response.status_code == 404


async def test_the_route_needs_a_session(client: httpx.AsyncClient) -> None:
    response = await client.get(
        f"/v1/items/{uuid.uuid4()}/picture", params={"url": HELD, "width": 480}
    )
    assert response.status_code == 401


async def test_the_scope_read_answers_for_one_reader_only(session: AsyncSession) -> None:
    """The repository under the route: the item's own url, and nobody else's."""
    owner = await make_user(session)
    stranger = await make_user(session)
    item_id = await item_with_picture(session, owner)
    assert await PictureScopeRepo(session, user_id=owner).holds(item_id=item_id, url=HELD)
    assert not await PictureScopeRepo(session, user_id=owner).holds(item_id=item_id, url=OTHER)
    assert not await PictureScopeRepo(session, user_id=stranger).holds(item_id=item_id, url=HELD)
