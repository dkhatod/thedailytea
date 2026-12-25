from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.errors import AppError

MUSICBRAINZ_BASE = "https://musicbrainz.org/ws/2"
DEFAULT_INTERVAL_S = 1.0


class MusicBrainzUnavailableError(AppError):
    code = "provider_unavailable"
    http_status = 502


@dataclass(frozen=True)
class ArtistCandidate:
    mbid: str
    name: str
    disambiguation: str
    artist_type: str | None
    country: str | None
    begin: str | None
    score: int | None


@dataclass(frozen=True)
class ArtistRecord:
    mbid: str
    name: str
    disambiguation: str
    artist_type: str | None
    country: str | None
    begin: str | None


class MusicBrainzPacer:
    def __init__(
        self,
        interval_s: float = DEFAULT_INTERVAL_S,
        *,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._interval_s = interval_s
        self._monotonic = monotonic
        self._sleep = sleep
        self._lock = asyncio.Lock()
        self._last: float | None = None

    async def wait(self) -> None:
        async with self._lock:
            if self._last is not None:
                delay = self._interval_s - (self._monotonic() - self._last)
                if delay > 0:
                    await self._sleep(delay)
            self._last = self._monotonic()


def _optional_text(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _begin(value: object) -> str | None:
    if not isinstance(value, dict):
        return None
    return _optional_text(value.get("begin"))


def _int_or_none(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


class ArtistDirectory(Protocol):
    async def search_artists(self, name: str, *, limit: int = 5) -> tuple[ArtistCandidate, ...]: ...

    async def lookup_artist(self, mbid: str) -> ArtistRecord | None: ...


class MusicBrainzClient:
    def __init__(
        self,
        *,
        http: httpx.AsyncClient,
        user_agent: str,
        pacer: MusicBrainzPacer,
    ) -> None:
        self._http = http
        self._user_agent = user_agent
        self._pacer = pacer

    async def _get(self, path: str, params: dict[str, str]) -> httpx.Response:
        await self._pacer.wait()
        try:
            return await self._http.get(
                f"{MUSICBRAINZ_BASE}{path}",
                params=params,
                headers={"User-Agent": self._user_agent, "Accept": "application/json"},
            )
        except httpx.HTTPError as exc:
            raise MusicBrainzUnavailableError(type(exc).__name__) from exc

    async def search_artists(self, name: str, *, limit: int = 5) -> tuple[ArtistCandidate, ...]:
        escaped = name.replace("\\", "\\\\").replace('"', '\\"')
        response = await self._get(
            "/artist/",
            {"query": f'artist:"{escaped}"', "fmt": "json", "limit": str(min(max(limit, 1), 10))},
        )
        if response.status_code != 200:
            raise MusicBrainzUnavailableError(f"musicbrainz http {response.status_code}")
        try:
            document = response.json()
        except ValueError as exc:
            raise MusicBrainzUnavailableError("musicbrainz returned invalid json") from exc
        if not isinstance(document, dict):
            raise MusicBrainzUnavailableError("musicbrainz returned unexpected json")
        rows = document.get("artists", [])
        if not isinstance(rows, list):
            raise MusicBrainzUnavailableError("musicbrainz returned unexpected artists")
        candidates: list[ArtistCandidate] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            mbid = _optional_text(row.get("id"))
            artist_name = _optional_text(row.get("name"))
            if mbid is None or artist_name is None:
                continue
            disambiguation = row.get("disambiguation")
            candidates.append(
                ArtistCandidate(
                    mbid=mbid,
                    name=artist_name,
                    disambiguation=disambiguation if isinstance(disambiguation, str) else "",
                    artist_type=_optional_text(row.get("type")),
                    country=_optional_text(row.get("country")),
                    begin=_begin(row.get("life-span")),
                    score=_int_or_none(row.get("score")),
                )
            )
        return tuple(candidates)

    async def lookup_artist(self, mbid: str) -> ArtistRecord | None:
        response = await self._get(f"/artist/{mbid}", {"fmt": "json"})
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise MusicBrainzUnavailableError(f"musicbrainz http {response.status_code}")
        try:
            document = response.json()
        except ValueError as exc:
            raise MusicBrainzUnavailableError("musicbrainz returned invalid json") from exc
        if not isinstance(document, dict):
            raise MusicBrainzUnavailableError("musicbrainz returned unexpected json")
        ident = _optional_text(document.get("id"))
        name = _optional_text(document.get("name"))
        if ident is None or name is None:
            raise MusicBrainzUnavailableError("musicbrainz returned unexpected artist")
        disambiguation = document.get("disambiguation")
        return ArtistRecord(
            mbid=ident,
            name=name,
            disambiguation=disambiguation if isinstance(disambiguation, str) else "",
            artist_type=_optional_text(document.get("type")),
            country=_optional_text(document.get("country")),
            begin=_begin(document.get("life-span")),
        )
