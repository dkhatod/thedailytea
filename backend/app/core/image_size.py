"""A picture's real pixel size, from the first bytes of the file.

The stored payload states a size only where its source does (a CDN filename, an API
thumbnail field), so the composer had to guess a shape for every other picture and fell
back to 3:2. This module reads the size the picture itself states in its own header —
PNG, GIF, JPEG and WebP — from a few kilobytes of the file, with the standard library
only: no decoder, no dependency, no image content in memory.

One function is the surface: `size_of(header)` answers `(width, height)` or `None`, and
`None` is a real answer — a truncated header, a format nobody stated, a zero dimension.
Nothing here guesses a shape, and nothing here raises for bytes it does not know.
"""

from __future__ import annotations

#: How many leading bytes every format needs. A caller fetches this much and no more.
HEADER_BYTES = 65_536

_PNG = b"\x89PNG\r\n\x1a\n"
_JPEG_SOI = b"\xff\xd8"
_GIF = (b"GIF87a", b"GIF89a")
_WEBP = b"WEBP"
_RIFF = b"RIFF"

#: JPEG's start-of-frame markers, which carry the size. `C4`, `C8` and `CC` share the
#: range but are a table, a reserved code and a Huffman table: they state no frame.
_SOF = frozenset({0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF})


def size_of(header: bytes) -> tuple[int, int] | None:
    """The picture's `(width, height)` in pixels, or `None` when the header states none."""
    for reader in (_png, _gif, _jpeg, _webp):
        size = reader(header)
        if size is not None:
            return size
    return None


def _positive(width: int, height: int) -> tuple[int, int] | None:
    """A size only if both sides are real: a zero side is a header nobody can draw."""
    return (width, height) if width > 0 and height > 0 else None


def _png(header: bytes) -> tuple[int, int] | None:
    if not header.startswith(_PNG) or len(header) < 24 or header[12:16] != b"IHDR":
        return None
    return _positive(int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big"))


def _gif(header: bytes) -> tuple[int, int] | None:
    if len(header) < 10 or not header.startswith(_GIF):
        return None
    return _positive(int.from_bytes(header[6:8], "little"), int.from_bytes(header[8:10], "little"))


def _jpeg(header: bytes) -> tuple[int, int] | None:
    """Walk the segment chain to the first start-of-frame: the size is only there."""
    if not header.startswith(_JPEG_SOI):
        return None
    at = 2
    while at + 9 <= len(header):
        if header[at] != 0xFF:
            return None
        marker = header[at + 1]
        at += 2
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            continue  # no payload: a stand-alone marker
        if at + 2 > len(header):
            return None
        length = int.from_bytes(header[at : at + 2], "big")
        if length < 2:
            return None
        if marker in _SOF:
            if at + 7 > len(header):
                return None
            height = int.from_bytes(header[at + 3 : at + 5], "big")
            width = int.from_bytes(header[at + 5 : at + 7], "big")
            return _positive(width, height)
        at += length
    return None


def _webp(header: bytes) -> tuple[int, int] | None:
    """WebP states its canvas in one of three chunk forms; all of them are read here."""
    if len(header) < 25 or header[:4] != _RIFF or header[8:12] != _WEBP:
        return None
    chunk = header[12:16]
    if chunk == b"VP8X":
        if len(header) < 30:
            return None
        # Canvas: 24-bit little-endian, one less than the size, after the flags byte.
        width = int.from_bytes(header[24:27], "little") + 1
        height = int.from_bytes(header[27:30], "little") + 1
        return _positive(width, height)
    if chunk == b"VP8 ":
        # Lossy: a 3-byte frame tag, the start code, then two 14-bit sides.
        if len(header) < 30 or header[23:26] != b"\x9d\x01\x2a":
            return None
        width = int.from_bytes(header[26:28], "little") & 0x3FFF
        height = int.from_bytes(header[28:30], "little") & 0x3FFF
        return _positive(width, height)
    if chunk == b"VP8L" and header[20] == 0x2F:
        # Lossless: 14 bits per side, one less than the size, packed after the signature.
        packed = int.from_bytes(header[21:25], "little")
        return _positive((packed & 0x3FFF) + 1, ((packed >> 14) & 0x3FFF) + 1)
    return None
