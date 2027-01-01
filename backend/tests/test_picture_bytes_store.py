"""The disposable original-bytes store: ceiling, env, verification and the off-loop resize."""

from __future__ import annotations

import asyncio
import threading
import time
from pathlib import Path
from uuid import UUID

import pytest

from app.services import pictures
from app.services.picture_bytes_store import (
    DEFAULT_MAX_BYTES,
    PictureBytesStore,
    max_bytes_from_env,
    remember_facts,
    remember_origin,
    stored_origin,
)
from app.services.picture_cache import Cache

URL = "https://example.test/a/very/long?path=1&token=secret"
PNG = b"\x89PNG\r\n\x1a\n" + b"payload" * 20


def test_store_reads_back_the_same_bytes_and_never_names_a_file_after_the_url(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    remember_origin(URL, PNG)
    assert stored_origin(URL) == PNG
    names = [p.name for p in (tmp_path / "picture-bytes").iterdir()]
    assert names and all(len(n.split(".")[0]) == 64 for n in names)
    assert all("example" not in n and "token" not in n and "?" not in n for n in names)
    assert stored_origin("https://example.test/other.jpg") is None


def test_a_corrupt_bin_or_sidecar_is_a_miss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    store = PictureBytesStore.at()
    remember_origin(URL, PNG)
    bin_path = store.path(URL)
    sidecar = store.digest_path(URL)
    bin_path.write_bytes(PNG + b"x")
    assert stored_origin(URL) is None
    remember_origin(URL, PNG)
    sidecar.write_text("not-the-digest")
    assert stored_origin(URL) is None
    remember_origin(URL, PNG)
    assert stored_origin(URL) == PNG


async def test_a_corrupt_stored_original_is_refetched_and_repaired(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    remember_origin(URL, PNG)
    store = PictureBytesStore.at()
    store.path(URL).write_bytes(PNG + b"corrupt")
    monkeypatch.setattr(pictures, "resize", lambda body, width: body[:12] + str(width).encode())
    calls = 0

    async def fetch(url: str) -> bytes:
        nonlocal calls
        calls += 1
        return PNG

    monkeypatch.setattr(pictures, "_fetch", fetch)
    scope = FakeScope()
    cache = Cache.at(tmp_path / "cache")
    first = await pictures.served(cache=cache, scope=scope, item_id=UUID_ZERO, url=URL, width=480)
    assert calls == 1 and first == PNG[:12] + b"480"
    assert stored_origin(URL) == PNG
    second = await pictures.served(cache=cache, scope=scope, item_id=UUID_ZERO, url=URL, width=960)
    assert calls == 1 and second == PNG[:12] + b"960"


async def test_same_url_changed_measured_bytes_serve_a_new_rendition_and_cache_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    first = b"first-origin-bytes"
    second = b"second-origin-bytes"
    remember_facts({"capacity": {"px_w": 10}}, URL, first)
    monkeypatch.setattr(pictures, "resize", lambda body, width: body + str(width).encode())
    calls = 0

    async def fetch(url: str) -> bytes:
        nonlocal calls
        calls += 1
        raise AssertionError("a known content digest must not refetch the origin")

    monkeypatch.setattr(pictures, "_fetch", fetch)
    cache = Cache.at(tmp_path / "cache")
    scope = FakeScope()
    one = await pictures.served(cache=cache, scope=scope, item_id=UUID_ZERO, url=URL, width=480)
    remember_facts({"capacity": {"px_w": 20}}, URL, second)
    two = await pictures.served(cache=cache, scope=scope, item_id=UUID_ZERO, url=URL, width=480)
    assert one == first + b"480"
    assert two == second + b"480"
    assert one != two
    assert calls == 0
    assert len(list(cache.entries())) == 2


def test_ceiling_is_configurable_evicts_after_write_and_reads_clean_disk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    monkeypatch.setenv("PICTURE_BYTES_MAX_BYTES", "250")
    remember_origin("https://example.test/old", b"a" * 100)
    import os

    store = PictureBytesStore.at(max_bytes=250)
    old = store.path("https://example.test/old")
    os.utime(old, (1_000, 1_000))
    remember_origin("https://example.test/new", b"b" * 100)
    assert store.size() <= 250
    assert stored_origin("https://example.test/new") == b"b" * 100
    assert stored_origin("https://example.test/old") is None
    assert store.size() <= 250
    assert not [p for p in store.root.iterdir() if p.name.startswith(".")]


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("", DEFAULT_MAX_BYTES),
        ("abc", DEFAULT_MAX_BYTES),
        ("0", DEFAULT_MAX_BYTES),
        ("-1", DEFAULT_MAX_BYTES),
        ("123", 123),
    ],
)
def test_env_cap_defaults_and_invalid_values(
    monkeypatch: pytest.MonkeyPatch, raw: str, expected: int
) -> None:
    if raw:
        monkeypatch.setenv("PICTURE_BYTES_MAX_BYTES", raw)
    else:
        monkeypatch.delenv("PICTURE_BYTES_MAX_BYTES", raising=False)
    assert max_bytes_from_env() == expected


async def test_stored_read_verify_and_resize_run_off_the_event_loop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    remember_origin(URL, PNG)
    main_thread = threading.get_ident()
    threads: list[int] = []
    original_read = PictureBytesStore.read

    def slow_read(self: PictureBytesStore, address: str) -> bytes | None:
        threads.append(threading.get_ident())
        time.sleep(0.15)
        return original_read(self, address)

    def slow_resize(body: bytes, width: int) -> bytes:
        threads.append(threading.get_ident())
        time.sleep(0.15)
        return body[:8]

    monkeypatch.setattr(PictureBytesStore, "read", slow_read)
    monkeypatch.setattr(pictures, "resize", slow_resize)
    ticks = 0
    done = False

    async def heartbeat() -> None:
        nonlocal ticks
        while not done:
            ticks += 1
            await asyncio.sleep(0.02)

    task = asyncio.create_task(
        pictures.served(
            cache=Cache.at(tmp_path / "cache"),
            scope=FakeScope(),
            item_id=UUID_ZERO,
            url=URL,
            width=480,
        )
    )
    beat = asyncio.create_task(heartbeat())
    result = await task
    done = True
    await beat
    assert result == PNG[:8]
    assert len(threads) == 2 and main_thread not in threads
    assert ticks >= 5, f"event loop stalled while the picture was read and resized ({ticks} ticks)"


def test_facts_land_first_and_a_store_failure_never_breaks_measurement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services.picture_facts_store import PictureFactsStore

    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    facts = {"capacity": {"px_w": 10}}

    def refuse_write(self: PictureBytesStore, address: str, body: bytes) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(PictureBytesStore, "write", refuse_write)
    remember_facts(facts, URL, PNG)
    assert PictureFactsStore.at().read(URL) is not None
    assert stored_origin(URL) is None

    monkeypatch.undo()
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    other = URL + "&other"

    def refuse_facts(
        self: PictureFactsStore, address: str, payload: dict, **kwargs: object
    ) -> None:
        raise OSError("read only")

    monkeypatch.setattr(PictureFactsStore, "write", refuse_facts)
    remember_facts(facts, other, PNG)
    assert stored_origin(other) is None


class FakeScope:
    async def holds(self, *, item_id: object, url: str) -> bool:
        return True


UUID_ZERO = UUID(int=0)
