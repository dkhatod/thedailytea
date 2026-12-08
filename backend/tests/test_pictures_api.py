"""The picture route: what it serves, what it refuses, and what it never fetches twice.

Red-first, and every case here runs without Pillow: a cached picture is served from the disk, and
a picture that must be resized is a case for `test_pictures.py` (the one file that needs the
decoder). What these prove is the contract around it — scoping, snapping, the cache, the guard.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.db import Database
from app.main import create_app
from app.repositories.pictures import PictureScopeRepo
from app.services import pictures
from tests.compose_fixtures import seed_item, seed_source
from tests.support import app_settings, make_user, sweep_users

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"
HELD = "https://example.test/held.jpg"
OTHER = "https://example.test/somebody-elses.jpg"


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    db = Database(app_settings())
    try:
        yield db
    finally:
        await db.dispose()


# Shared by the three slow DB modules: the compose and job modules sit at their
# recorded line budgets, and a fourth test file is outside this change's scope.
async def sweep_user_rows(session: AsyncSession, ids: list[uuid.UUID]) -> None:
    """Delete durable rows first, then the shared FK-ordered sweep."""
    if not ids:
        return
    for table in ("edition_cuts", "edition_items"):
        await session.execute(text(f"DELETE FROM {table} WHERE user_id = ANY(:ids)"), {"ids": ids})  # noqa: S608
    for statement in (
        "DELETE FROM editions WHERE user_id = ANY(:ids)",
        "DELETE FROM jobs WHERE user_id = ANY(:ids)",
    ):
        await session.execute(text(statement), {"ids": ids})
    await sweep_users(session, ids)
    await session.commit()


@pytest.fixture(autouse=True)
async def _no_committed_row_leaks(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> AsyncIterator[None]:
    """Track `make_user` in the case's own module; sweep only those ids."""
    ids: list[uuid.UUID] = []
    original = request.module.make_user

    async def tracked(*args: object, **kwargs: object) -> uuid.UUID:
        uid = await original(*args, **kwargs)
        ids.append(uid)
        return uid

    monkeypatch.setattr(request.module, "make_user", tracked)
    yield
    await sweep_user_rows(session, ids)


@pytest.fixture()
async def client(
    database: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[httpx.AsyncClient]:
    # One cache per test, so a stored picture can never leak between cases.
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    app = create_app(app_settings())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await app.state.engine.dispose()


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


def cached(url: str, width: int, body: bytes) -> None:
    """Put one picture in the cache the route reads, so the case costs no fetch and no decode."""
    cache = pictures.Cache.at(Path(__import__("os").environ["PICTURE_CACHE_DIR"]))
    cache.write(url, pictures.snap_width(width), body)


async def test_a_cached_picture_is_served_at_the_snapped_width(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    item_id = await item_with_picture(session, user)
    await auth(client, session, user)
    cached(HELD, 300, b"resized-480")
    cached(HELD, 5000, b"resized-1440")

    small = await client.get(f"/v1/items/{item_id}/picture", params={"url": HELD, "width": 300})
    assert small.status_code == 200, small.text
    assert small.content == b"resized-480", "300 snaps up to 480"
    assert small.headers["content-type"] == "image/webp"
    assert "immutable" in small.headers["cache-control"]

    big = await client.get(f"/v1/items/{item_id}/picture", params={"url": HELD, "width": 5000})
    assert big.content == b"resized-1440", "anything past the set snaps to the largest"


async def test_a_resized_body_figure_is_served_only_for_its_owner(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The reader's resized body picture is a picture of this item, not another user's."""
    original = (
        "https://substackcdn.com/image/fetch/$s_!PEEO!,w_1456,c_limit,f_auto,"
        "q_auto:good,fl_progressive:steep/https%3A%2F%2Fexample.test%2Ffigure.png"
    )
    resized = original.replace(",w_1456,", ",w_430,")
    owner = await make_user(session)
    stranger = await make_user(session)
    source_id = await seed_source(session, user_id=owner, alias="body-figure")
    item_id, _version = await seed_item(
        session,
        user_id=owner,
        source_id=source_id,
        external_id="body-figure",
        title="A story with a body figure",
        url="https://example.test/story",
        published_at=None,
        payload={"body": [{"kind": "image", "url": original}]},
    )
    await session.commit()
    cached(resized, 612, b"body-figure")
    await auth(client, session, owner)
    response = await client.get(
        f"/v1/items/{item_id}/picture", params={"url": resized, "width": 612}
    )
    assert response.status_code == 200
    assert response.content == b"body-figure"

    await auth(client, session, stranger)
    response = await client.get(
        f"/v1/items/{item_id}/picture", params={"url": resized, "width": 612}
    )
    assert response.status_code == 404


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
    from io import BytesIO

    with Image.open(BytesIO(response.content)) as image:
        assert (image.width, image.format) == (480, "WEBP")


async def test_a_picture_url_that_names_another_item_is_refused(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The scope is item-exact: a url held by a *different* item of the same reader is a 404.

    Measured on the dev edition: a furniture picture's primitive named the neighbouring item, so
    its url was not in that item's payload and the reader drew a label. Narrow on purpose — the
    fix belongs on the flow side (the primitive names the item whose picture it prints), not in a
    wider scope that would let one item's id fetch another item's pictures.
    """
    user = await make_user(session)
    item_id = await item_with_picture(session, user)
    source_id = await session.scalar(
        text("SELECT source_id FROM items WHERE id = :i"), {"i": item_id}
    )
    neighbour, _version = await seed_item(
        session,
        user_id=user,
        source_id=source_id,
        external_id="neighbour",
        title="A neighbouring story",
        url="https://example.test/neighbour",
        published_at=None,
        payload={"image": {"url": OTHER}},
    )
    await session.commit()
    await auth(client, session, user)
    cached(OTHER, 480, b"resized-480")
    response = await client.get(f"/v1/items/{item_id}/picture", params={"url": OTHER, "width": 480})
    assert response.status_code == 404, "the neighbour holds it, this item does not"
    assert neighbour is not None


async def test_another_readers_item_has_no_picture(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Scoping: the same item id under another reader is the same 404 as an unknown one."""
    owner = await make_user(session)
    stranger = await make_user(session)
    item_id = await item_with_picture(session, owner)
    await auth(client, session, stranger)
    cached(HELD, 480, b"resized-480")
    response = await client.get(f"/v1/items/{item_id}/picture", params={"url": HELD, "width": 480})
    assert response.status_code == 404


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
