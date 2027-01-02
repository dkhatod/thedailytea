from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.music_follows import (
    ArtistSnapshot,
    MusicFollows,
    followed_artists,
    merge_follows,
    normalize_mbid,
    validate_follows,
)
from app.core.music_follows import (
    replace_follows as replace_core,
)
from app.core.music_import import parse_import_text
from app.repositories.music_follows import (
    MusicFollowsReadRepository,
    MusicFollowsWriteRepository,
)
from app.services.musicbrainz import (
    ArtistCandidate,
    ArtistDirectory,
    ArtistRecord,
)
from thedailytea_sdk.sdk import FollowedArtist


class InvalidMusicFollowsError(AppError):
    code = "invalid_music_follows"
    http_status = 422


class InvalidMusicImportError(AppError):
    code = "invalid_music_import"
    http_status = 422


class MusicFollowsSessionMismatchError(AppError):
    code = "music_follows_session_mismatch"
    http_status = 409


@dataclass(frozen=True)
class ResolvedImportRow:
    line: int
    raw: str
    name: str
    mbid: str | None
    status: Literal["resolved", "needs_confirmation", "not_found", "invalid"]
    candidates: tuple[ArtistCandidate, ...] = ()
    artist: ArtistRecord | None = None
    redirected_from: str | None = None
    reason: str | None = None


async def read_follows(session: AsyncSession, *, user_id: uuid.UUID) -> tuple[bool, MusicFollows]:
    follows = await MusicFollowsReadRepository(session, user_id=user_id).get()
    if follows is None:
        return False, MusicFollows()
    try:
        return True, validate_follows(follows)
    except ValueError as exc:
        raise InvalidMusicFollowsError(str(exc)) from exc


async def replace_follows(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    inputs: Sequence[ArtistSnapshot],
    now: datetime,
) -> MusicFollows:
    _, existing = await read_follows(session, user_id=user_id)
    try:
        updated = replace_core(existing, inputs, now_iso=now.isoformat())
    except ValueError as exc:
        raise InvalidMusicFollowsError(str(exc)) from exc
    return await MusicFollowsWriteRepository(session, user_id=user_id).save(updated)


async def resolve_import(
    text: str,
    format: str,
    *,
    client: ArtistDirectory,
) -> tuple[ResolvedImportRow, ...]:
    try:
        lines = parse_import_text(text, format)
    except ValueError as exc:
        raise InvalidMusicImportError(str(exc)) from exc
    rows: list[ResolvedImportRow] = []
    for line in lines:
        if line.error is not None:
            rows.append(
                ResolvedImportRow(
                    line=line.line,
                    raw=line.raw,
                    name=line.name,
                    mbid=line.mbid,
                    status="invalid",
                    reason=line.error,
                )
            )
            continue
        if line.mbid is not None:
            record = await client.lookup_artist(line.mbid)
            if record is None:
                rows.append(
                    ResolvedImportRow(
                        line=line.line,
                        raw=line.raw,
                        name=line.name,
                        mbid=line.mbid,
                        status="invalid",
                        reason="mbid_not_found",
                    )
                )
                continue
            rows.append(
                ResolvedImportRow(
                    line=line.line,
                    raw=line.raw,
                    name=line.name,
                    mbid=record.mbid,
                    status="resolved",
                    artist=record,
                    redirected_from=line.mbid if record.mbid != line.mbid else None,
                )
            )
            continue
        candidates = await client.search_artists(line.name)
        rows.append(
            ResolvedImportRow(
                line=line.line,
                raw=line.raw,
                name=line.name,
                mbid=None,
                status="needs_confirmation" if candidates else "not_found",
                candidates=candidates,
            )
        )
    return tuple(rows)


async def commit_import(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    mbids: Sequence[str],
    client: ArtistDirectory,
    now: datetime,
) -> MusicFollows:
    if not mbids:
        raise InvalidMusicImportError("no artist mbids selected")
    aliases: dict[str, str] = {}
    additions: list[ArtistSnapshot] = []
    seen: set[str] = set()
    for mbid in mbids:
        normalized = normalize_mbid(mbid)
        if normalized is None:
            raise InvalidMusicImportError("mbid is not canonical")
        record = await client.lookup_artist(normalized)
        if record is None:
            raise InvalidMusicImportError("selected mbid was not found")
        canonical = normalize_mbid(record.mbid)
        if canonical is None:
            raise InvalidMusicImportError("musicbrainz returned an invalid mbid")
        if canonical != normalized:
            aliases[normalized] = canonical
        if canonical in seen:
            continue
        seen.add(canonical)
        additions.append(ArtistSnapshot(canonical, record.name, record.disambiguation))
    _, existing = await read_follows(session, user_id=user_id)
    try:
        updated = merge_follows(
            existing,
            additions,
            aliases=aliases,
            added_via="manual",
            added_at=now.isoformat(),
        )
    except ValueError as exc:
        raise InvalidMusicImportError(str(exc)) from exc
    return await MusicFollowsWriteRepository(session, user_id=user_id).save(updated)


async def plugin_follows(
    session: AsyncSession, *, user_id: uuid.UUID, consume: bool
) -> tuple[FollowedArtist, ...]:
    if not consume:
        return ()
    _, follows = await read_follows(session, user_id=user_id)
    return tuple(
        FollowedArtist(mbid=mbid, name=name, disambiguation=disambiguation)
        for mbid, name, disambiguation in followed_artists(follows)
    )
