"""A picture's real pixel size, read from the file's own header.

Every test builds the smallest header the format allows — no image decoder is involved —
so a red test names one rule: the format, the marker walk, or the packed bits.
"""

from __future__ import annotations

import pytest

from app.core.image_size import HEADER_BYTES, size_of


def png(width: int, height: int) -> bytes:
    """The PNG signature and its IHDR: the size is at bytes 16..24, big-endian."""
    return (
        b"\x89PNG\r\n\x1a\n"
        + (13).to_bytes(4, "big")
        + b"IHDR"
        + width.to_bytes(4, "big")
        + height.to_bytes(4, "big")
        + b"\x08\x02\x00\x00\x00"
    )


def gif(width: int, height: int, *, version: bytes = b"89a") -> bytes:
    """The GIF signature, then the logical screen: two little-endian sides."""
    return (
        b"GIF"
        + version
        + width.to_bytes(2, "little")
        + height.to_bytes(2, "little")
        + b"\x00\x00\x00"
    )


def jpeg(width: int, height: int, *, marker: int = 0xC0) -> bytes:
    """A JPEG whose first segment is a start-of-frame: size at offsets 5 and 7."""
    frame = (
        b"\xff"
        + bytes([marker])
        + (17).to_bytes(2, "big")
        + b"\x08"
        + height.to_bytes(2, "big")
        + width.to_bytes(2, "big")
    )
    app0 = b"\xff\xe0" + (4).to_bytes(2, "big") + b"\x00\x00"
    return b"\xff\xd8" + app0 + frame


def webp_vp8x(width: int, height: int) -> bytes:
    """The extended form: a 24-bit little-endian canvas, one less than the size."""
    return (
        b"RIFF"
        + (30).to_bytes(4, "little")
        + b"WEBP"
        + b"VP8X"
        + (10).to_bytes(4, "little")
        + b"\x00\x00\x00\x00"
        + (width - 1).to_bytes(3, "little")
        + (height - 1).to_bytes(3, "little")
    )


def webp_lossy(width: int, height: int) -> bytes:
    """The lossy form: the start code, then two 14-bit sides."""
    return (
        b"RIFF"
        + (30).to_bytes(4, "little")
        + b"WEBP"
        + b"VP8 "
        + (10).to_bytes(4, "little")
        + b"\x00\x00\x00"
        + b"\x9d\x01\x2a"
        + (width & 0x3FFF).to_bytes(2, "little")
        + (height & 0x3FFF).to_bytes(2, "little")
    )


def webp_lossless(width: int, height: int) -> bytes:
    """The lossless form: one signature byte, then both sides packed into 28 bits."""
    packed = (width - 1) | ((height - 1) << 14)
    return (
        b"RIFF"
        + (30).to_bytes(4, "little")
        + b"WEBP"
        + b"VP8L"
        + (10).to_bytes(4, "little")
        + b"\x2f"
        + packed.to_bytes(4, "little")
    )


@pytest.mark.parametrize(
    "header, expected",
    [
        (png(1200, 630), (1200, 630)),
        (png(1, 1), (1, 1)),
        (gif(320, 180), (320, 180)),
        (gif(64, 48, version=b"87a"), (64, 48)),
        (jpeg(4032, 3024), (4032, 3024)),
        (jpeg(800, 600, marker=0xC2), (800, 600)),  # a progressive frame states it too
        (webp_vp8x(1600, 900), (1600, 900)),
        (webp_lossy(480, 360), (480, 360)),
        (webp_lossless(1024, 768), (1024, 768)),
    ],
)
def test_each_format_states_its_size(header: bytes, expected: tuple[int, int]) -> None:
    assert size_of(header) == expected


def test_a_jpeg_whose_first_segments_are_not_a_frame_still_finds_the_frame() -> None:
    """The size lives in the first start-of-frame, whatever stands before it."""
    tables = b"\xff\xc4" + (6).to_bytes(2, "big") + b"\x00\x00\x00\x00"
    header = b"\xff\xd8" + tables + jpeg(640, 480)[2:]
    assert size_of(header) == (640, 480)


@pytest.mark.parametrize(
    "header",
    [
        b"",
        b"not an image at all",
        # A truncated PNG: the signature, but no IHDR.
        b"\x89PNG\r\n\x1a\n",
        # A PNG whose size is zero: a header nobody can draw.
        png(0, 630),
        # A JPEG that ends before its frame.
        b"\xff\xd8\xff\xe0\x00\x04\x00\x00",
        # A WebP whose chunk is none of the three forms this reads.
        b"RIFF" + (30).to_bytes(4, "little") + b"WEBP" + b"ANIM" + b"\x00" * 20,
    ],
)
def test_bytes_that_state_no_size_answer_none(header: bytes) -> None:
    """Nothing is guessed: an unknown or truncated header is `None`, never 3:2."""
    assert size_of(header) is None


def test_the_header_budget_is_a_few_kilobytes() -> None:
    """The caller fetches this much and no more: a header read is not a download."""
    assert HEADER_BYTES == 65_536
