"""Serving derived plates honestly: only on request, only with matching identity.

F2's negative control: a stored enlargement never becomes the original for a request that did not
name it, and a changed source at the same URL never serves the old plate. F3's positive control:
the plan's transform and artifact digest serve the enlarged plate the decoded facts describe.
"""

from __future__ import annotations

import hashlib
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

import pytest

from app.services import pictures
from app.services.derived_pictures import Store
from app.services.picture_bytes_store import remember_facts
from app.services.picture_cache import Cache

URL = "https://example.test/a/picture.jpg"
UUID_ZERO = UUID(int=0)


class FakeScope:
    async def holds(self, *, item_id: object, url: str) -> bool:
        return True


def _digest(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    monkeypatch.setattr(pictures, "resize", lambda body, _width: body)
    return tmp_path


async def _served(tmp_path, **kwargs):
    return await pictures.served(
        cache=Cache.at(tmp_path / "pictures"),
        scope=FakeScope(),
        item_id=UUID_ZERO,
        url=URL,
        width=480,
        **kwargs,
    )


async def test_a_request_that_names_no_derived_plate_gets_the_original_bytes(
    tmp_path, monkeypatch
) -> None:
    original = b"original source bytes"
    enlarged = b"enlarged plate bytes"
    remember_facts({"capacity": {"px_w": 10}}, URL, original)
    plate = Store.at().store(
        _digest(original),
        "enlarge-v3",
        enlarged,
        fact={"model": "realesr-general-x4v3", "sharpness": 0.4},
    )
    assert plate.artifact_digest == _digest(enlarged)

    async def fail(url: str) -> bytes:
        raise AssertionError("the stored origin already holds the bytes")

    monkeypatch.setattr(pictures, "_fetch", fail)
    body = await _served(tmp_path)
    assert body == original, "an unrequested derived plate must never become the original"
    cache = Cache.at(tmp_path / "pictures")
    cached = cache.read(URL, 480, _digest(original))
    assert cached == original


async def test_a_requested_plate_serves_the_enlarged_bytes_only_for_its_own_identity(
    tmp_path,
) -> None:
    original = b"original source bytes"
    enlarged = b"enlarged plate bytes"
    remember_facts({"capacity": {"px_w": 10}}, URL, original)
    plate = Store.at().store(
        _digest(original),
        "enlarge-v3",
        enlarged,
        fact={"model": "realesr-general-x4v3", "sharpness": 0.4},
    )
    body = await _served(tmp_path, transform="enlarge-v3", artifact_digest=plate.artifact_digest)
    assert body == enlarged
    cached = Cache.at(tmp_path / "pictures").read(URL, 480, plate.artifact_digest)
    assert cached == enlarged, "the derived rendition caches under the artifact digest"
    with pytest.raises(pictures.PictureUnavailable):
        await _served(tmp_path, transform="enlarge-v3", artifact_digest="c" * 64)
    with pytest.raises(pictures.PictureUnavailable):
        await _served(tmp_path, transform="unknown", artifact_digest=plate.artifact_digest)
    with pytest.raises(pictures.PictureUnavailable):
        await _served(tmp_path, artifact_digest=plate.artifact_digest)
    with pytest.raises(pictures.PictureUnavailable):
        await _served(tmp_path, transform="enlarge-v3")


async def test_the_picture_route_forwards_the_derived_identity(monkeypatch) -> None:
    from app.api.v1.pictures import get_picture

    seen: dict[str, object] = {}

    async def fake_served_for(_session, **kwargs):
        seen.update(kwargs)
        return b"webp"

    monkeypatch.setattr("app.api.v1.pictures.pictures.served_for", fake_served_for)
    response = await get_picture(
        UUID(int=0),
        url=URL,
        width=480,
        transform="enlarge-v3",
        artifact="a" * 64,
        if_none_match=None,
        session=cast(Any, object()),
        user=cast(Any, SimpleNamespace(id=UUID(int=1))),
    )
    assert response.body == b"webp"
    assert seen["transform"] == "enlarge-v3"
    assert seen["artifact_digest"] == "a" * 64


async def test_a_changed_source_never_serves_the_stale_plate(tmp_path) -> None:
    old = b"old source bytes"
    new = b"new source bytes"
    remember_facts({"capacity": {"px_w": 10}}, URL, old)
    plate = Store.at().store(
        _digest(old),
        "enlarge-v3",
        b"old enlarged plate",
        fact={"model": "realesr-general-x4v3", "sharpness": 0.4},
    )
    remember_facts({"capacity": {"px_w": 20}}, URL, new)
    assert await _served(tmp_path) == new, "the changed source serves its new original"
    with pytest.raises(pictures.PictureUnavailable):
        await _served(tmp_path, transform="enlarge-v3", artifact_digest=plate.artifact_digest)
