from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime

FOLLOWS_SCHEMA = 1
MAX_FOLLOWS = 500
MAX_NAME = 300
MBID_PATTERN = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
ADDED_VIA_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,31}$")


@dataclass(frozen=True)
class MusicFollow:
    mbid: str
    name: str
    disambiguation: str = ""
    added_via: str = "manual"
    added_at: str = ""


@dataclass(frozen=True)
class MusicFollows:
    schema: int = FOLLOWS_SCHEMA
    artists: tuple[MusicFollow, ...] = ()


@dataclass(frozen=True)
class ArtistSnapshot:
    mbid: str
    name: str
    disambiguation: str = ""


def normalize_mbid(value: str) -> str | None:
    cleaned = value.strip().lower()
    return cleaned if MBID_PATTERN.fullmatch(cleaned) else None


def clean_text(value: str, *, limit: int, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError("text must be a string")
    if len(value) > limit:
        raise ValueError(f"text exceeds {limit} characters")
    if any(ord(char) < 32 for char in value):
        raise ValueError("text contains control characters")
    if not allow_empty and not value.strip():
        raise ValueError("text is empty")
    return value


def valid_added_at(value: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("added_at is empty")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("added_at is not an ISO instant") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("added_at must carry a timezone")
    return value


def validate_follows(follows: MusicFollows) -> MusicFollows:
    if follows.schema != FOLLOWS_SCHEMA:
        raise ValueError("unsupported music follows schema")
    if len(follows.artists) > MAX_FOLLOWS:
        raise ValueError("too many followed artists")
    seen: set[str] = set()
    for row in follows.artists:
        if not MBID_PATTERN.fullmatch(row.mbid):
            raise ValueError("artist mbid is not canonical")
        if row.mbid in seen:
            raise ValueError("duplicate artist mbid")
        seen.add(row.mbid)
        clean_text(row.name, limit=MAX_NAME)
        clean_text(row.disambiguation, limit=MAX_NAME, allow_empty=True)
        if not ADDED_VIA_PATTERN.fullmatch(row.added_via):
            raise ValueError("added_via is not a provenance slug")
        valid_added_at(row.added_at)
    return follows


def merge_follows(
    existing: MusicFollows,
    additions: Sequence[ArtistSnapshot],
    *,
    aliases: Mapping[str, str] | None = None,
    added_via: str = "manual",
    added_at: str,
) -> MusicFollows:
    alias_map = aliases or {}
    ordered: list[MusicFollow] = []
    index: dict[str, int] = {}
    for row in existing.artists:
        mbid = alias_map.get(row.mbid, row.mbid)
        if mbid in index:
            continue
        probe = replace(row, mbid=mbid)
        index[mbid] = len(ordered)
        ordered.append(probe)
    for addition in additions:
        mbid = alias_map.get(addition.mbid, addition.mbid)
        error_mbid = normalize_mbid(mbid)
        if error_mbid is None:
            raise ValueError("artist mbid is not canonical")
        clean_text(addition.name, limit=MAX_NAME)
        clean_text(addition.disambiguation, limit=MAX_NAME, allow_empty=True)
        if mbid in index:
            position = index[mbid]
            current = ordered[position]
            ordered[position] = replace(
                current,
                name=addition.name,
                disambiguation=addition.disambiguation,
            )
            continue
        index[mbid] = len(ordered)
        ordered.append(
            MusicFollow(
                mbid=mbid,
                name=addition.name,
                disambiguation=addition.disambiguation,
                added_via=added_via,
                added_at=valid_added_at(added_at),
            )
        )
    return validate_follows(MusicFollows(artists=tuple(ordered)))


def replace_follows(
    existing: MusicFollows,
    inputs: Sequence[ArtistSnapshot],
    *,
    now_iso: str,
) -> MusicFollows:
    existing_by_mbid = {row.mbid: row for row in existing.artists}
    seen: set[str] = set()
    ordered: list[MusicFollow] = []
    for item in inputs:
        mbid = normalize_mbid(item.mbid)
        if mbid is None:
            raise ValueError("artist mbid is not canonical")
        if mbid in seen:
            raise ValueError("duplicate artist mbid")
        seen.add(mbid)
        clean_text(item.name, limit=MAX_NAME)
        clean_text(item.disambiguation, limit=MAX_NAME, allow_empty=True)
        previous = existing_by_mbid.get(mbid)
        ordered.append(
            MusicFollow(
                mbid=mbid,
                name=item.name,
                disambiguation=item.disambiguation,
                added_via=previous.added_via if previous else "manual",
                added_at=previous.added_at if previous else valid_added_at(now_iso),
            )
        )
    return validate_follows(MusicFollows(artists=tuple(ordered)))


def followed_artists(follows: MusicFollows) -> tuple[tuple[str, str, str], ...]:
    return tuple((row.mbid, row.name, row.disambiguation) for row in follows.artists)
