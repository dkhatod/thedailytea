"""PNG bytes for the account avatar tests: valid, with optional metadata, or corrupt."""

from __future__ import annotations

import struct
import zlib

from app.services import avatars


def png(*, width=1, height=1, raster=b"\x00\xff\x00\x00", metadata=False):
    header = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + avatars._chunk(b"IHDR", header)
        + (avatars._chunk(b"tEXt", b"private metadata") if metadata else b"")
        + avatars._chunk(b"IDAT", zlib.compress(raster))
        + avatars._chunk(b"IEND", b"")
    )
