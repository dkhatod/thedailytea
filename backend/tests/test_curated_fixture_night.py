"""The fixture night's stand-ins: one picture per address the paper draws, named for the shooter.

The helper exists so a picture-led page can be drawn without a corpus night's warm cache
(`night.render`). These tests check the contract the shooter relies on — the file's name, its
shape, and that every picture the plan draws has one — not how real art prints: the pictures are
synthetic stand-ins, never print evidence.
"""

from __future__ import annotations

import hashlib
import struct
import zlib
from pathlib import Path
from typing import Any

from app.curated.probes import review
from tests.curated_fixture import night

#: The editions' own bundles, composed once: every call composes all eight, so a test that
#: composed again would pay the fixture's whole cost to read the same plan.
BUNDLES = review.build_fixture_bundles()


def _chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    """A PNG's chunks, in file order, after the signature."""
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    found: list[tuple[bytes, bytes]] = []
    at = 8
    while at < len(data):
        (length,) = struct.unpack(">I", data[at : at + 4])
        kind = data[at + 4 : at + 8]
        found.append((kind, data[at + 8 : at + 8 + length]))
        at += 12 + length
    return found


def test_the_same_address_draws_the_same_stand_in_twice() -> None:
    """Determinism is the point: two runs, two tips, one byte-for-byte comparable picture."""
    url = night.addresses(BUNDLES[night.NIGHT])[0]

    assert night.stand_in(url) == night.stand_in(url)


def test_two_addresses_draw_different_stand_ins() -> None:
    """A stand-in is drawn from its own address, so a page's pictures are not one placeholder."""
    first, second = night.addresses(BUNDLES[night.NIGHT])[:2]

    assert night.stand_in(first) != night.stand_in(second)


def test_a_stand_in_is_a_whole_png_of_one_stated_shape() -> None:
    """The reader must decode it, so the file is a real PNG: 8-bit RGB, one IDAT, every row."""
    url = night.addresses(BUNDLES[night.NIGHT])[0]
    chunks = _chunks(night.stand_in(url))
    kinds = [kind for kind, _ in chunks]

    assert kinds[0] == b"IHDR"
    assert kinds[-1] == b"IEND"
    assert kinds.count(b"IDAT") == 1
    width, height, depth, colour, _compression, _filter, _interlace = struct.unpack(
        ">IIBBBBB", chunks[0][1]
    )
    assert (width, height) in (night.LANDSCAPE, night.PORTRAIT)
    assert (depth, colour) == (8, 2)
    raw = zlib.decompress(chunks[1][1])
    assert len(raw) == height * (1 + width * 3)
    assert all(raw[at] == 0 for at in range(0, len(raw), 1 + width * 3))


def test_the_cache_name_is_the_address_sha256_the_shooter_looks_for() -> None:
    """`pictures.mjs` finds a file whose name starts `<sha256(url)>.`; the helper must match."""
    url = "https://example.test/a-picture.jpg"

    name = night.cache_name(url)

    assert name == f"{hashlib.sha256(url.encode()).hexdigest()}.png"
    assert name.startswith(hashlib.sha256(url.encode()).hexdigest() + ".")


def test_materialise_writes_one_stand_in_per_address_into_the_temp_cache(
    tmp_path: Path,
) -> None:
    """The shooter serves from a directory: one file, the right bytes, no extra picture."""
    pictures = night.addresses(BUNDLES[night.NIGHT])

    written = night.materialise(tmp_path, pictures)

    assert [one.name for one in written] == [night.cache_name(url) for url in pictures]
    assert all(one.is_file() for one in written)
    assert {one.name for one in written} == {night.cache_name(url) for url in pictures}
    assert (tmp_path / night.cache_name(pictures[0])).read_bytes() == night.stand_in(pictures[0])


def test_every_picture_the_night_draws_has_a_file_the_shooter_can_read(tmp_path: Path) -> None:
    """The boundary that matters: a drawn address the cache lacks prints a broken picture."""
    drawn = night.addresses(BUNDLES[night.NIGHT])

    assert drawn
    night.materialise(tmp_path, drawn)

    assert all((tmp_path / night.cache_name(url)).is_file() for url in drawn)


def test_a_picture_the_edition_already_holds_is_no_address_to_fetch() -> None:
    """An edition with no usable photograph prints a `data:` URI; it must not ask for a file."""
    nopix: dict[str, Any] = BUNDLES["days-nopix"]
    primitives = [
        primitive
        for frame in nopix["frames"]
        if frame.get("plan")
        for page in frame["plan"]["pages"]
        for primitive in page.get("primitives", [])
        if primitive.get("type") == "picture"
    ]

    assert primitives
    assert all(str(one.get("src")).startswith("data:") for one in primitives)
    assert night.addresses(nopix) == ()


def test_a_bundle_with_no_frames_asks_for_no_picture() -> None:
    """A refused or empty compose draws nothing, so the helper writes nothing."""
    assert night.addresses({"frames": []}) == ()


def test_the_documented_night_is_a_picture_led_edition() -> None:
    """The docstring names the edition an iteration starts from; it must draw pictures."""
    assert night.NIGHT in night.editions()
    assert night.addresses(BUNDLES[night.NIGHT])


def test_the_urls_are_the_drawn_https_addresses_across_the_editions() -> None:
    """`urls` is the union a shared cache would hold: every drawn address, and no data URI."""
    expected = {url for one in BUNDLES.values() for url in night.addresses(one)}

    assert set(night.urls()) == expected
    assert all(url.startswith("https://") for url in night.urls())
