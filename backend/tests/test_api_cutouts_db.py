"""The cut-out route's failure matrix, against the real app and a disposable database (ADR-0125).

Every row here is a capability question, and every refusal is the same 404 an unknown item gets:

1. the owner gets the plate, as `image/webp`, privately cached for a year;
2. **another reader** gets 404 for the same item and the same digest;
3. an item the reader owns whose stored picture is a **different** url gets 404 — a digest is not
   transportable between items;
4. a malformed name, a traversal and an external url get 404 **before** the store is read;
5. a plate whose sidecar carries no provenance gets 404 (an old plate is not an authority);
6. a sidecar that does not recompute to the plate's own name gets 404 — a tampered record cannot
   widen what is served;
7. a plate whose file is gone gets 404, never a 500.

`pytest.mark.slow`: needs `TEST_DATABASE_URL`. The plates live in a tmp store
(`DERIVED_PICTURE_DIR`), so nothing here touches the owner's derived cache.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

import httpx2 as httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import matte
from app.db import Database
from app.services.cutout_store import CutoutStore
from tests.compose_fixtures import seed_item
from tests.feeds import sign_up

pytestmark = pytest.mark.slow

COVER = "https://s4.anilist.co/file/anilistcdn/media/anime/cover/medium/bx195516-MJpUZlOberqH.jpg"
OTHER = "https://s4.anilist.co/file/anilistcdn/media/anime/cover/medium/bx7-other.jpg"
BODY = b"the bytes of one cover"


@pytest.fixture(autouse=True)
def _store(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> CutoutStore:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    return CutoutStore.at()


def _payload(url: str = COVER) -> dict[str, Any]:
    """One stored article payload with its lead picture, as an ingest plugin writes it."""
    return {
        "url": "https://anilist.co/anime/195516",
        "image": {"alt": "Cover", "url": url, "width": 460, "height": 652},
        "body": [{"kind": "paragraph", "text": "A paragraph that mentions no picture."}],
    }


def _provenanced(digest: str, *, sources: tuple[str, ...] = (COVER,), content: str | None = None):
    """A sidecar as the measurement writes it: the offer and the record a route re-derives."""
    return {
        "cutout": {
            "url": f"/cutouts/{digest}.webp",
            "model": "isnet-anime",
            "kind": "general",
            "px_w": 460,
            "px_h": 652,
            "holds_px": 460,
        },
        "holds_px": 460,
        "px": [460, 652],
        "ramp_px": 2.0,
        "provenance": {
            "model": "isnet-anime",
            "facts_version": matte.FACTS_VERSION,
            "content_digest": content or matte.content_digest(BODY),
            "sources": list(sources),
        },
    }


async def _owner(database: Database, api: httpx.AsyncClient, users: list[str]) -> uuid.UUID:
    await sign_up(api, users)
    profile = (await api.get("/v1/profiles/default")).json()["id"]
    async with database.session_factory() as session:
        return (
            await session.execute(
                text("SELECT user_id FROM profiles WHERE id = :p"), {"p": profile}
            )
        ).scalar_one()


async def _source(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    row = await session.execute(
        text(
            "INSERT INTO sources (user_id, plugin_id, name, config, enabled, config_hash, tags)"
            " VALUES (:u, 'test', 'AniList', '{}'::jsonb, true, 'cutouts-1', '{}') RETURNING id"
        ),
        {"u": user_id},
    )
    await session.flush()
    return row.scalar_one()


async def _item(session: AsyncSession, user_id: uuid.UUID, url: str = COVER) -> uuid.UUID:
    source_id = await _source(session, user_id)
    item_id, _version = await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id=f"anilist-{uuid.uuid4().hex[:8]}",
        title="The Apothecary Diaries Season 3",
        url="https://anilist.co/anime/195516",
        published_at=None,
        payload=_payload(url),
    )
    return item_id


def _key() -> str:
    return matte.digest("isnet-anime", BODY)


async def test_the_owner_gets_the_plate(
    api: httpx.AsyncClient, database: Database, users: list[str], _store: CutoutStore
) -> None:
    """The owner's own item, the plate it holds: 200, webp, privately immutable."""
    owner = await _owner(database, api, users)
    async with database.session_factory() as session:
        item_id = await _item(session, owner)
        await session.commit()
    _store.write(_key(), BODY, _provenanced(_key()))

    response = await api.get(
        f"/v1/items/{item_id}/cutout", params={"url": f"/cutouts/{_key()}.webp"}
    )

    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "image/webp"
    assert response.headers["cache-control"] == "private, max-age=31536000, immutable"
    assert response.content == BODY


async def test_another_reader_gets_404(
    api: httpx.AsyncClient, database: Database, users: list[str], _store: CutoutStore
) -> None:
    """The same item and digest, another session: the same 404 an unknown item gets."""
    owner = await _owner(database, api, users)
    async with database.session_factory() as session:
        item_id = await _item(session, owner)
        await session.commit()
    _store.write(_key(), BODY, _provenanced(_key()))
    await api.post("/v1/logout")
    await sign_up(api, users)

    response = await api.get(
        f"/v1/items/{item_id}/cutout", params={"url": f"/cutouts/{_key()}.webp"}
    )

    assert response.status_code == 404


async def test_an_item_with_a_different_picture_gets_404(
    api: httpx.AsyncClient, database: Database, users: list[str], _store: CutoutStore
) -> None:
    """The plate's record names a source this item does not store: not transportable."""
    owner = await _owner(database, api, users)
    async with database.session_factory() as session:
        item_id = await _item(session, owner, url=OTHER)
        await session.commit()
    _store.write(_key(), BODY, _provenanced(_key()))

    response = await api.get(
        f"/v1/items/{item_id}/cutout", params={"url": f"/cutouts/{_key()}.webp"}
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "name",
    [
        f"/cutouts/{'0' * 64}.webp",
        "../../etc/passwd",
        "not-a-digest.webp",
        f"/cutouts/{'a' * 64}.png",
        "https://evil.test/cover.webp",
    ],
)
async def test_a_name_that_is_not_a_plate_gets_404(
    api: httpx.AsyncClient, database: Database, users: list[str], _store: CutoutStore, name: str
) -> None:
    """A traversal, a foreign digest, another format and an external url are all refused."""
    owner = await _owner(database, api, users)
    async with database.session_factory() as session:
        item_id = await _item(session, owner)
        await session.commit()
    _store.write(_key(), BODY, _provenanced(_key()))

    response = await api.get(f"/v1/items/{item_id}/cutout", params={"url": name})

    assert response.status_code == 404


async def test_only_the_documents_reference_shape_is_accepted(
    api: httpx.AsyncClient, database: Database, users: list[str], _store: CutoutStore
) -> None:
    """A VALID plate, record and item, and a reference that is not `/cutouts/<digest>.webp`.

    The store holds the plate, the sidecar recomputes to its name, and the item stores the source,
    so the only thing that can refuse each of these is the reference's SHAPE. `digest_of` used to
    keep the leaf after the last slash, which let an external host, a traversal and a foreign
    prefix carry a real authorised digest through: a boundary the store must not have.
    """
    owner = await _owner(database, api, users)
    async with database.session_factory() as session:
        item_id = await _item(session, owner)
        await session.commit()
    _store.write(_key(), BODY, _provenanced(_key()))
    good = f"/cutouts/{_key()}.webp"

    ok = await api.get(f"/v1/items/{item_id}/cutout", params={"url": good})
    assert ok.status_code == 200, ok.text

    for name in (
        f"https://evil.test/{_key()}.webp",
        f"../../{_key()}.webp",
        f"/wrong/{_key()}.webp",
        f"/cutouts/../{_key()}.webp",
    ):
        refused = await api.get(f"/v1/items/{item_id}/cutout", params={"url": name})
        assert refused.status_code == 404, f"{name} -> {refused.status_code}"


async def test_the_documents_reference_and_a_bare_leaf_are_the_two_shapes() -> None:
    """The helper's contract is stated: `/cutouts/<d>.webp`, or the store's bare `<d>.webp`."""
    from app.services.cutouts import CutoutUnavailable, digest_of

    digest = "d" * 64
    assert digest_of(f"/cutouts/{digest}.webp") == digest
    assert digest_of(f"{digest}.webp") == digest, "the store's own leaf, kept explicitly"
    for bad in (
        f"https://evil.test/{digest}.webp",
        f"../../{digest}.webp",
        f"/wrong/{digest}.webp",
        f"/cutouts/../{digest}.webp",
        f"//cutouts/{digest}.webp",
        f"/cutouts/{digest}.webp?x=1",
        f"/cutouts/{digest}.json",
    ):
        with pytest.raises(CutoutUnavailable):
            digest_of(bad)


async def test_a_plate_with_no_provenance_gets_404(
    api: httpx.AsyncClient, database: Database, users: list[str], _store: CutoutStore
) -> None:
    """A plate measured before ADR-0125 has no record: not served until a pass backfills it."""
    owner = await _owner(database, api, users)
    async with database.session_factory() as session:
        item_id = await _item(session, owner)
        await session.commit()
    fact = _provenanced(_key())
    fact.pop("provenance")
    _store.write(_key(), BODY, fact)

    response = await api.get(
        f"/v1/items/{item_id}/cutout", params={"url": f"/cutouts/{_key()}.webp"}
    )

    assert response.status_code == 404


async def test_a_record_that_does_not_recompute_gets_404(
    api: httpx.AsyncClient, database: Database, users: list[str], _store: CutoutStore
) -> None:
    """A tampered record (another content hash) cannot widen what is served."""
    owner = await _owner(database, api, users)
    async with database.session_factory() as session:
        item_id = await _item(session, owner)
        await session.commit()
    _store.write(
        _key(),
        BODY,
        _provenanced(_key(), content=matte.content_digest(b"a different picture")),
    )

    response = await api.get(
        f"/v1/items/{item_id}/cutout", params={"url": f"/cutouts/{_key()}.webp"}
    )

    assert response.status_code == 404


async def test_a_missing_plate_file_gets_404(
    api: httpx.AsyncClient, database: Database, users: list[str], _store: CutoutStore
) -> None:
    """A sidecar with no plate is an interrupted write, not a 500."""
    owner = await _owner(database, api, users)
    async with database.session_factory() as session:
        item_id = await _item(session, owner)
        await session.commit()
    _store.path(_key()).write_bytes(BODY)
    _store.write_sidecar(_key(), _provenanced(_key()))
    _store.path(_key()).unlink()

    response = await api.get(
        f"/v1/items/{item_id}/cutout", params={"url": f"/cutouts/{_key()}.webp"}
    )

    assert response.status_code == 404


def test_the_payload_paths_are_exact_and_named() -> None:
    """The extractor reads three named picture paths, never a url found in prose."""
    from app.services.cutouts import picture_urls

    payloads = [
        {
            "image": {"url": COVER},
            "image_extra_large": {"url": OTHER},
            "pictures": [{"url": "https://example.test/body.jpg"}, {"alt": "no url"}],
            "body": [{"kind": "paragraph", "text": f"{COVER} is mentioned, not stored"}],
            "summary": COVER,
        }
    ]
    assert picture_urls(payloads) == {
        COVER,
        OTHER,
        "https://example.test/body.jpg",
    }
    assert picture_urls([{"body": [{"text": COVER}]}]) == frozenset(), "prose is not a picture"


def test_the_reference_is_a_plate_name_or_nothing() -> None:
    """The stated reference's shape is narrow: one leaf, a sha256 hex stem, the webp suffix."""
    from app.services.cutouts import CutoutUnavailable, digest_of

    digest = "b" * 64
    assert digest_of(f"/cutouts/{digest}.webp") == digest
    assert digest_of(f"{digest}.webp") == digest
    for bad in ["/cutouts/../x.webp", f"/cutouts/{digest}.png", digest, "", f"/cutouts/{digest}"]:
        with pytest.raises(CutoutUnavailable):
            digest_of(bad)


def test_the_plate_json_is_not_served() -> None:
    """A sidecar is not an image: the reference must name the stored format."""
    from app.services.cutouts import CutoutUnavailable, digest_of

    with pytest.raises(CutoutUnavailable):
        digest_of(f"/cutouts/{'c' * 64}.json")


def _unused(value: object) -> str:
    """Keep `json` imported for the payload literals above (readability over cleverness)."""
    return json.dumps(value)
