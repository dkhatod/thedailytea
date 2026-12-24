"""The resized-picture cache: content-digest keys, atomic files and a byte ceiling."""

from __future__ import annotations

import os

from app.services.picture_cache import FORMAT, Cache, cache_key

DIGEST_A = "a" * 64
DIGEST_B = "b" * 64


def test_the_cache_names_a_file_by_its_url_width_and_source_digest(tmp_path: object) -> None:
    url = "https://example.test/a/very/long/path/with?query=1&and=2"
    name = cache_key(url, 960, DIGEST_A)
    assert name.endswith(f"-960.{FORMAT}")
    assert "/" not in name and "?" not in name, "a url never becomes a path segment"
    assert cache_key(url, 960, DIGEST_A) == name
    assert DIGEST_A[:32] in name
    assert cache_key(url, 960, DIGEST_B) != name
    assert cache_key(url, 480, DIGEST_A) != name
    assert cache_key(url + "x", 960, DIGEST_A) != name


def test_a_stored_picture_reads_back_and_a_missing_one_is_none(tmp_path: object) -> None:
    cache = Cache.at(str(tmp_path), max_bytes=1024)
    assert cache.read("https://example.test/a.webp", 480, DIGEST_A) is None
    cache.write("https://example.test/a.webp", 480, b"body", DIGEST_A)
    assert cache.read("https://example.test/a.webp", 480, DIGEST_A) == b"body"
    assert cache.read("https://example.test/a.webp", 480, DIGEST_B) is None
    assert [path.name for path, _size, _at in cache.entries()] == [
        cache_key("https://example.test/a.webp", 480, DIGEST_A)
    ]


def test_the_cache_evicts_the_oldest_until_it_is_under_its_ceiling(tmp_path: object) -> None:
    """A disposable cache with a cap: the oldest files go, and the newest stay readable."""
    cache = Cache.at(str(tmp_path), max_bytes=10)
    cache.write("https://example.test/old", 480, b"012345", DIGEST_A)
    os.utime(cache.path("https://example.test/old", 480, DIGEST_A), (1_000_000, 1_000_000))
    cache.write("https://example.test/new", 480, b"012345", DIGEST_B)
    assert cache.size() == 12
    assert cache.evict() == 1
    assert cache.size() == 6
    assert cache.read("https://example.test/new", 480, DIGEST_B) == b"012345"
    assert cache.read("https://example.test/old", 480, DIGEST_A) is None
