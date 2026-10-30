"""Account settings and bounded, metadata-free local PNG avatars."""

from __future__ import annotations

import asyncio
import os
import struct
import tempfile
import uuid
import zlib
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.errors import InvalidCredentialsError
from app.core.auth.passwords import hash_password, validate_password, verify_password
from app.core.auth.signup_rules import normalize_username, resolve_timezone
from app.core.errors import AppError
from app.core.schedule import next_slot, parse_schedule
from app.repositories.account import AccountRepository
from app.repositories.errors import NotFoundError
from app.repositories.profiles import ProfileRepository
from app.repositories.sessions import SessionRepository


class InvalidAvatarError(AppError):
    code = "invalid_avatar"
    http_status = 422


class AvatarTooLargeError(AppError):
    code = "avatar_too_large"
    http_status = 413


def avatar_path(directory: Path, user_id: uuid.UUID) -> Path:
    # No filename or path component comes from an upload.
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
    # Same-filesystem replace: readers never observe a partially written image.
    fd, name = tempfile.mkstemp(prefix=".avatar-", dir=directory)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(clean)
        os.replace(name, avatar_path(directory, user_id))
    finally:
        Path(name).unlink(missing_ok=True)


async def get_account(session: AsyncSession, *, user_id: uuid.UUID) -> dict:
    row = await AccountRepository(session, user_id=user_id).get()
    return {
        "id": row["id"],
        "username": row["username"],
        "timezone": row["timezone"],
        "role": row["role"],
        "onboarded": row["onboarded_at"] is not None,
    }


async def update_account(
    session: AsyncSession, *, user_id: uuid.UUID, values: dict[str, str]
) -> dict:
    normalized = {}
    if "username" in values:
        normalized["username"] = normalize_username(values["username"])
    if "timezone" in values:
        normalized["timezone"] = resolve_timezone(values["timezone"], default="UTC")
    repository = AccountRepository(session, user_id=user_id)
    previous = await repository.get(lock=True)
    if normalized:
        await repository.update(**normalized)
    if "timezone" in normalized and normalized["timezone"] != previous["timezone"]:
        profiles = ProfileRepository(session, user_id=user_id)
        now = datetime.now(UTC)
        for profile in await profiles.list_for_timezone_change():
            schedule = parse_schedule({**profile.schedule, "timezone": normalized["timezone"]})
            await profiles.update_schedule(
                profile.id,
                schedule=schedule.to_json(),
                next_compose_at=next_slot(schedule, now),
            )
    return await get_account(session, user_id=user_id)


async def change_account_password(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    current_password: str,
    new_password: str,
    keep_token: str,
) -> None:
    validate_password(new_password)
    repository = AccountRepository(session, user_id=user_id)
    # Serialize password changes so two requests cannot both verify an old hash.
    row = await repository.get(lock=True)
    if not await asyncio.to_thread(verify_password, row["password_hash"], current_password):
        raise InvalidCredentialsError("current password is not correct")
    password_hash = await asyncio.to_thread(hash_password, new_password)
    await repository.update(password_hash=password_hash)
    await SessionRepository(session, user_id=user_id).revoke_others(keep_token=keep_token)
