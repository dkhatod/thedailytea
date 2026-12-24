"""The picture route serves digest-keyed renditions with validators and scope-first refusals."""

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
from app.services import pictures
from app.services.picture_bytes_store import remember_facts
from app.services.picture_cache import Cache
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
    source = f"source:{url}".encode()
    remember_facts({}, url, source)
    digest = hashlib.sha256(source).hexdigest()
    cache = Cache.at(Path(__import__("os").environ["PICTURE_CACHE_DIR"]))
    cache.write(url, pictures.snap_width(width), body, digest)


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
    assert small.headers["cache-control"] == "private, no-cache"
    assert "immutable" not in small.headers["cache-control"]
    assert small.headers["etag"] == f'"{hashlib.sha256(small.content).hexdigest()}"'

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


async def test_same_url_changed_bytes_serve_a_new_rendition_and_etag(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    import io

    from PIL import Image

    from app.services import pictures as picture_service

    def png(colour: tuple[int, int, int]) -> bytes:
        out = io.BytesIO()
        Image.new("RGB", (800, 500), colour).save(out, format="PNG")
        return out.getvalue()

    user = await make_user(session)
    item_id = await item_with_picture(session, user)
    await auth(client, session, user)
    remember_facts({}, HELD, png((200, 30, 30)))

    async def offline(url: str) -> bytes:
        raise AssertionError("a known content digest must not refetch the origin")

    monkeypatch.setattr(picture_service, "_fetch", offline)
    first = await client.get(f"/v1/items/{item_id}/picture", params={"url": HELD, "width": 480})
    assert first.status_code == 200, first.text
    remember_facts({"capacity": {"px_w": 800}}, HELD, png((30, 30, 200)))
    second = await client.get(f"/v1/items/{item_id}/picture", params={"url": HELD, "width": 480})
    assert second.status_code == 200, second.text
    assert second.content != first.content
    assert second.headers["etag"] != first.headers["etag"]
    cache = Cache.at(Path(__import__("os").environ["PICTURE_CACHE_DIR"]))
    assert len(list(cache.entries())) == 2
    assert "immutable" not in second.headers["cache-control"]


async def test_if_none_match_revalidates_and_refuses_another_reader(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    item_id = await item_with_picture(session, owner)
    await auth(client, session, owner)
    cached(HELD, 480, b"resized-480")
    first = await client.get(f"/v1/items/{item_id}/picture", params={"url": HELD, "width": 480})
    assert first.status_code == 200
    etag = first.headers["etag"]
    again = await client.get(
        f"/v1/items/{item_id}/picture",
        params={"url": HELD, "width": 480},
        headers={"If-None-Match": etag},
    )
    assert again.status_code == 304
    assert again.content == b""
    assert again.headers["etag"] == etag
    assert again.headers["cache-control"] == "private, no-cache"
    stale = await client.get(
        f"/v1/items/{item_id}/picture",
        params={"url": HELD, "width": 480},
        headers={"If-None-Match": '"stale"'},
    )
    assert stale.status_code == 200
    assert stale.content == b"resized-480"
    await auth(client, session, stranger)
    refused = await client.get(
        f"/v1/items/{item_id}/picture",
        params={"url": HELD, "width": 480},
        headers={"If-None-Match": etag},
    )
    assert refused.status_code == 404
