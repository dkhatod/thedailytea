"""Bounded, metadata-free local PNG avatars."""

from __future__ import annotations

import os
import struct
import tempfile
import uuid
import zlib
from pathlib import Path

from app.core.errors import AppError
from app.repositories.errors import NotFoundError


class InvalidAvatarError(AppError):
    code = "invalid_avatar"
    http_status = 422


class AvatarTooLargeError(AppError):
    code = "avatar_too_large"
    http_status = 413


def avatar_path(directory: Path, user_id: uuid.UUID) -> Path:
    # why: no filename or path component comes from an upload · docs/auth-and-api.md
    return directory / f"{user_id}.png"


def read_avatar(directory: Path, user_id: uuid.UUID) -> bytes:
    try:
        return avatar_path(directory, user_id).read_bytes()
    except FileNotFoundError:
        raise NotFoundError("avatar") from None


def remove_avatar(directory: Path, user_id: uuid.UUID) -> None:
    avatar_path(directory, user_id).unlink(missing_ok=True)


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack("!I", len(data)) + kind + data + struct.pack("!I", zlib.crc32(kind + data))


def sanitize_png(data: bytes) -> bytes:
    """Accept bounded 8-bit RGB/RGBA PNGs; discard all ancillary metadata.

    Reject animation, unknown critical chunks, trailing data and compressed
    bombs. The returned file contains only IHDR, recompressed IDAT and IEND.
    """
    invalid = InvalidAvatarError("use a non-interlaced 8-bit RGB or RGBA PNG, at most 1024 by 1024")
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise invalid
    offset = 8
    header = None
    compressed = bytearray()
    ended = False
    idat_ended = False
    while offset < len(data):
        if offset + 12 > len(data):
            raise invalid
        length = struct.unpack("!I", data[offset : offset + 4])[0]
        kind = data[offset + 4 : offset + 8]
        end = offset + 12 + length
        if end > len(data):
            raise invalid
        payload = data[offset + 8 : end - 4]
        if zlib.crc32(kind + payload) != struct.unpack("!I", data[end - 4 : end])[0]:
            raise invalid
        if header is None and kind != b"IHDR":
            raise invalid
        if kind == b"IHDR":
            if header is not None or length != 13:
                raise invalid
            header = payload
        elif kind == b"IDAT":
            if idat_ended:
                raise invalid
            compressed.extend(payload)
        elif kind == b"IEND":
            if length or end != len(data):
                raise invalid
            ended = True
        else:
            if compressed:
                idat_ended = True
            if kind in {b"acTL", b"fcTL", b"fdAT"} or not kind[0] & 32:
                raise invalid
        offset = end
    if header is None or not ended or not compressed:
        raise invalid
    width, height, depth, color, compression, filtering, interlace = struct.unpack(
        "!IIBBBBB", header
    )
    if not (1 <= width <= 1024 and 1 <= height <= 1024):
        raise invalid
    if depth != 8 or color not in {2, 6} or compression or filtering or interlace:
        raise invalid
    stride = 1 + width * (3 if color == 2 else 4)
    expected = height * stride
    try:
        decoder = zlib.decompressobj()
        raster = decoder.decompress(bytes(compressed), expected + 1)
    except zlib.error:
        raise invalid from None
    if len(raster) != expected or not decoder.eof or decoder.unused_data:
        raise invalid
    if any(raster[row * stride] > 4 for row in range(height)):
        raise invalid
    return (
        data[:8]
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(raster))
        + _chunk(b"IEND", b"")
    )


def store_avatar(directory: Path, user_id: uuid.UUID, data: bytes) -> None:
    clean = sanitize_png(data)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    # why: same-filesystem replace; readers never observe a partial image · docs/auth-and-api.md
    fd, name = tempfile.mkstemp(prefix=".avatar-", dir=directory)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(clean)
        os.replace(name, avatar_path(directory, user_id))
    finally:
        Path(name).unlink(missing_ok=True)
