"""Frozen source-picture bytes: a bound digest refuses changed or missing custody honestly."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from app.services import pictures
from app.services.picture_bytes_store import remember_facts
from app.services.picture_cache import Cache
from tests.test_pictures import png

URL = "https://example.test/held.jpg"


def _digest(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


class Scope:
    def __init__(self, holds: bool = True) -> None:
        self.holds_value = holds
        self.asked: list[str] = []

    async def holds(self, *, item_id: uuid.UUID, url: str) -> bool:
        self.asked.append(url)
        return self.holds_value


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))


async def _serve(*, cache: Cache, scope: Scope, expected: str | None):
    return await pictures.served(
        cache=cache,
        scope=scope,
        item_id=uuid.uuid4(),
        url=URL,
        width=480,
        expected_digest=expected,
    )


@pytest.mark.asyncio()
async def test_a_bound_digest_serves_matching_bytes_and_refuses_changed_bytes_at_the_same_url(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = png(800, 500)
    first = Cache.at(tmp_path / "pictures")
    scope = Scope()

    async def original_fetch(url: str) -> bytes:
        assert url == URL
        return original

    monkeypatch.setattr(pictures, "_fetch", original_fetch)
    served = await _serve(cache=first, scope=scope, expected=_digest(original))
    assert served[:4] == b"RIFF" and served[8:12] == b"WEBP"

    changed = Cache.at(tmp_path / "changed")
    second_scope = Scope()
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived-changed"))

    async def changed_fetch(url: str) -> bytes:
        assert url == URL
        return png(801, 501)

    monkeypatch.setattr(pictures, "_fetch", changed_fetch)
    with pytest.raises(pictures.PictureUnavailable):
        await _serve(cache=changed, scope=second_scope, expected=_digest(original))
    assert not list(changed.root.iterdir()), "changed bytes are never cached under the old binding"
    assert len(second_scope.asked) == 1


@pytest.mark.asyncio()
async def test_cold_restore_without_cache_or_origin_serves_the_bound_source_or_refuses_a_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = png(900, 600)
    changed = png(901, 601)
    digest = _digest(original)

    async def available(url: str) -> bytes:
        return original

    monkeypatch.setattr(pictures, "_fetch", available)
    restored = Cache.at(tmp_path / "restored")
    assert await _serve(cache=restored, scope=Scope(), expected=digest)

    async def different(url: str) -> bytes:
        return changed

    monkeypatch.setattr(pictures, "_fetch", different)
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived-cold"))
    cold = Cache.at(tmp_path / "cold")
    with pytest.raises(pictures.PictureUnavailable):
        await _serve(cache=cold, scope=Scope(), expected=digest)
    assert not list(cold.root.iterdir())


@pytest.mark.asyncio()
async def test_an_unversioned_request_keeps_the_legacy_rendition_behaviour(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = png(800, 500)
    changed = png(801, 501)

    async def first(url: str) -> bytes:
        return original

    monkeypatch.setattr(pictures, "_fetch", first)
    old = Cache.at(tmp_path / "old")
    assert await _serve(cache=old, scope=Scope(), expected=None)

    async def second(url: str) -> bytes:
        return changed

    monkeypatch.setattr(pictures, "_fetch", second)
    fresh = Cache.at(tmp_path / "fresh")
    served = await _serve(cache=fresh, scope=Scope(), expected=None)
    assert served == pictures.resize(changed, 480)


@pytest.mark.asyncio()
async def test_a_foreign_scope_is_refused_before_any_fetch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = png(400, 300)

    async def never(url: str) -> bytes:
        raise AssertionError("a foreign item must not reach the source")

    monkeypatch.setattr(pictures, "_fetch", never)
    with pytest.raises(LookupError):
        await _serve(
            cache=Cache.at(tmp_path / "foreign"), scope=Scope(False), expected=_digest(original)
        )


@pytest.mark.asyncio()
async def test_a_warm_stored_origin_matching_the_binding_serves_without_a_fetch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = png(700, 400)
    remember_facts({}, URL, original)

    async def never(url: str) -> bytes:
        raise AssertionError("the stored matching original is already held")

    monkeypatch.setattr(pictures, "_fetch", never)
    served = await _serve(
        cache=Cache.at(tmp_path / "warm"), scope=Scope(), expected=_digest(original)
    )
    assert served == pictures.resize(original, 480)


@pytest.mark.asyncio()
async def test_the_picture_route_forwards_the_optional_digest_binding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.api.v1.pictures import get_picture

    captured: dict[str, object] = {}

    async def fake(
        session,
        *,
        user_id,
        item_id,
        url,
        width,
        transform=None,
        artifact_digest=None,
        expected_digest=None,
        cache=None,
    ):
        captured.update(
            user_id=user_id,
            item_id=item_id,
            url=url,
            width=width,
            transform=transform,
            artifact_digest=artifact_digest,
            expected_digest=expected_digest,
        )
        return b"body"

    monkeypatch.setattr(pictures, "served_for", fake)
    user = SimpleNamespace(id=uuid.uuid4())
    item_id = uuid.uuid4()
    digest = "d" * 64
    response = await get_picture(
        item_id=item_id,
        url=URL,
        width=480,
        digest=digest,
        if_none_match=None,
        session=cast(Any, object()),
        user=cast(Any, user),
    )
    assert response.status_code == 200
    assert captured == {
        "user_id": user.id,
        "item_id": item_id,
        "url": URL,
        "width": 480,
        "transform": None,
        "artifact_digest": None,
        "expected_digest": digest,
    }
