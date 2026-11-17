"""Recording a picture's real pixel size in the payload it came in.

Most sources state a picture without a size: a feed gives a URL, nothing more, and the
composer then had to guess the shape and fell back to 3:2. The picture does state its
size — in its own header — so ingest asks for the first 64 kB of each unsized picture and
records what the file says, in the payload fields the facts already read
(`image.width`/`image.height`, and the same two keys on a body image block).

Rules, and each one is a test:

- **A stated size is never overwritten.** A source that states a size is the authority;
  a derivation does not outrank a fact (`app.curated.facts.pictures`).
- **A few pictures per item, not a download per picture.** `MAX_PICTURES` bounds the work
  one item can cause, and each fetch asks for a byte range: 64 kB, never the file.
- **Best effort, and silent only about its own failure.** A picture that cannot be read
  keeps the payload it had, and the run records how many it filled rather than failing a
  whole source over one broken image. Nothing here logs a URL: a URL is content.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any

import httpx

from app.core.image_size import HEADER_BYTES, size_of
from app.core.picture_quality import measure

#: How many pictures one item may cost a header read each.
MAX_PICTURES = 4

#: What a header read costs: one range request, not a download.
HEADER_RANGE = f"bytes=0-{HEADER_BYTES - 1}"

#: A fetch that returns the first bytes of a URL, or `None` when it cannot.
type HeaderFetch = Callable[[str], Awaitable[bytes | None]]

#: How many header reads one source's run may spend. A feed of forty items is forty reads
#: without this, and a full refresh of a paper's sources becomes minutes of range requests.
MAX_READS_PER_RUN = 64

#: How many of those may be in flight at once: a picture host is not a job queue.
MAX_CONCURRENT = 4

#: How many pictures one run may **decode** (a whole file, not a header). A decode is how a
#: picture states its true size, its sharpness, its contrast, its colour and where its
#: subject is (`core.picture_quality`), and it costs a download instead of a range request:
#: bounded harder than the header reads, and never repeated for one address.
MAX_QUALITY_PER_RUN = 24

#: The largest file a decode will spend bytes on. Past this the picture keeps its header size.
MAX_DECODE_BYTES = 3 * 1024 * 1024


class HeaderBudget:
    """One run's allowance of picture-header reads, with a ceiling and no repeats.

    Three rules, each a test: at most `max_reads` per run, one read per unique url (a feed
    repeats a stock picture across items), and at most `concurrency` in flight. What it
    refuses it counts, so a run can say what it did not read instead of hiding it.
    """

    def __init__(
        self,
        fetch: HeaderFetch,
        *,
        max_reads: int = MAX_READS_PER_RUN,
        concurrency: int = MAX_CONCURRENT,
    ) -> None:
        self._fetch = fetch
        self._max_reads = max(0, max_reads)
        self._slots = asyncio.Semaphore(max(1, concurrency))
        self._seen: set[str] = set()
        self.reads = 0
        self.deduped = 0
        self.skipped = 0
        self._in_flight = 0
        self.peak = 0

    async def fill(self, payload: Mapping[str, Any]) -> tuple[dict[str, Any], int]:
        """One item's payload, with at most the allowance spent on it."""
        updated, filled = await record_sizes(payload, self._read)
        return updated, filled

    async def _read(self, url: str) -> bytes | None:
        if url in self._seen:
            self.deduped += 1
            return None
        if self.reads >= self._max_reads:
            self.skipped += 1
            return None
        self._seen.add(url)
        self.reads += 1
        async with self._slots:
            self._in_flight += 1
            self.peak = max(self.peak, self._in_flight)
            try:
                return await self._fetch(url)
            finally:
                self._in_flight -= 1

    def stats(self) -> dict[str, int]:
        """What the run spent, so a log line can say it without saying any url."""
        return {"reads": self.reads, "deduped": self.deduped, "skipped": self.skipped}


class QualityBudget:
    """One run's allowance of whole-file decodes, with a byte ceiling and no repeats.

    The header reads answer "how big is it"; this answers "what is it" — sharp, flat, which
    colour, and where the subject sits. It is a different cost (a download, not a range
    request) so it gets its own, smaller allowance: `MAX_QUALITY_PER_RUN` pictures a run, one
    read per address, and nothing above `MAX_DECODE_BYTES`.
    """

    def __init__(
        self,
        fetch: HeaderFetch,
        *,
        max_reads: int = MAX_QUALITY_PER_RUN,
        max_bytes: int = MAX_DECODE_BYTES,
    ) -> None:
        self._fetch = fetch
        self._max_reads = max(0, max_reads)
        self._max_bytes = max(0, max_bytes)
        self._seen: set[str] = set()
        self.reads = 0
        self.skipped = 0

    async def fill(self, payload: Mapping[str, Any]) -> tuple[dict[str, Any], int]:
        return await record_quality(payload, self._read)

    async def _read(self, url: str) -> bytes | None:
        if url in self._seen:
            self.skipped += 1
            return None
        if self.reads >= self._max_reads:
            self.skipped += 1
            return None
        self._seen.add(url)
        self.reads += 1
        body = await self._fetch(url)
        if body is None or len(body) > self._max_bytes:
            return None
        return body

    def stats(self) -> dict[str, int]:
        return {"decodes": self.reads, "skipped": self.skipped}


def budget_for(http: httpx.AsyncClient) -> HeaderBudget:
    """One run's budget over the run's client: the header fetch is this module's business."""
    return HeaderBudget(_headers_from(http))


async def fill_changed(
    rows: list[dict[str, Any]], budget: HeaderBudget
) -> dict[str, int]:
    """Record picture sizes on the rows a run is about to insert, and only those.

    A version that is not being inserted is a version whose payload already states what its
    pictures are, so an unchanged item costs nothing on the next run — which is the whole
    reason this runs after the version diff rather than on every fetched item.
    """
    for row in rows:
        payload = row.get("payload")
        if isinstance(payload, dict):
            row["payload"], _filled = await budget.fill(payload)
    return budget.stats()


async def record_quality(
    payload: Mapping[str, Any], fetch: HeaderFetch, *, limit: int = MAX_PICTURES
) -> tuple[dict[str, Any], int]:
    """The payload with each picture measured from its own pixels, and how many it filled.

    A picture the payload already measured is left alone: a derivation never overwrites a
    fact. `width`/`height` are filled only where the payload states none — the file's real
    size outranks a CDN filename, and never a size the source itself stated.
    """
    filled = 0
    updated = dict(payload)
    image = updated.get("image")
    if isinstance(image, Mapping):
        measured, done = await _measured(dict(image), fetch, allowed=limit)
        if done:
            updated["image"] = measured
            filled += 1

    body = updated.get("body")
    if isinstance(body, Sequence) and not isinstance(body, str):
        blocks: list[Any] = []
        for block in body:
            if isinstance(block, Mapping) and block.get("kind") == "image" and filled < limit:
                measured, done = await _measured(dict(block), fetch, allowed=1)
                if done:
                    filled += 1
                blocks.append(measured)
                continue
            blocks.append(block)
        updated["body"] = blocks
    return updated, filled


async def _measured(
    picture: dict[str, Any], fetch: HeaderFetch, *, allowed: int
) -> tuple[dict[str, Any], bool]:
    """One picture's dict, with what its pixels state, if it is not measured already."""
    if allowed <= 0 or picture.get("sharpness") is not None:
        return picture, False
    url = picture.get("url")
    if not isinstance(url, str) or not url.strip():
        return picture, False
    body = await fetch(url)
    quality = measure(body) if body else None
    if quality is None:
        # Ingest went to the address and could not read a picture there. That is a fact the
        # page must have: a frame that will never fill is worse than the space it takes.
        picture["missing"] = True
        return picture, False
    picture["sharpness"] = round(quality.sharpness, 3)
    picture["contrast"] = round(quality.contrast, 3)
    picture["focus_x"] = round(quality.focus_x, 3)
    picture["focus_y"] = round(quality.focus_y, 3)
    if quality.colour is not None:
        picture["colour"] = quality.colour
    if not _stated(picture.get("width"), picture.get("height")):
        picture["width"], picture["height"] = quality.px_w, quality.px_h
    return picture, True


async def sized_item(raw: Mapping[str, Any], http: httpx.AsyncClient) -> dict[str, Any]:
    """One fetched item as the pool stores it, with its pictures' real sizes recorded.

    Ingest calls this and nothing else: the range request, the header and the payload copy
    are this module's business, and a failed read leaves the item exactly as it arrived.
    """
    payload, _filled = await record_sizes(raw["payload"], _headers_from(http))
    payload, _measured_count = await record_quality(payload, _whole_from(http))
    return {**raw, "payload": payload}


def _whole_from(http: httpx.AsyncClient) -> HeaderFetch:
    """A whole-file fetch over the run's client, for a decode. Failure is `None`, never a raise."""

    async def fetch(url: str) -> bytes | None:
        try:
            response = await http.get(url, headers={"Accept": "image/*"})
        except (httpx.HTTPError, TimeoutError):
            return None
        return response.content if response.status_code < 400 else None

    return fetch


def _headers_from(http: httpx.AsyncClient) -> HeaderFetch:
    """A header fetch over the run's client: one byte range, no image, no exception raised."""

    async def fetch(url: str) -> bytes | None:
        try:
            response = await http.get(url, headers={"Range": HEADER_RANGE})
        except (httpx.HTTPError, TimeoutError):
            return None
        return response.content if response.status_code < 400 else None

    return fetch


async def record_sizes(
    payload: Mapping[str, Any], fetch: HeaderFetch, *, limit: int = MAX_PICTURES
) -> tuple[dict[str, Any], int]:
    """The payload with each unsized picture's real size recorded, and how many it filled.

    The payload is copied, so a caller that decides to store nothing has changed nothing.
    """
    filled = 0
    updated = dict(payload)
    image = updated.get("image")
    if isinstance(image, Mapping):
        sized, done = await _sized(dict(image), fetch, allowed=limit - filled)
        if done:
            updated["image"] = sized
            filled += 1

    body = updated.get("body")
    if isinstance(body, Sequence) and not isinstance(body, str):
        blocks: list[Any] = []
        for block in body:
            if (
                isinstance(block, Mapping)
                and block.get("kind") == "image"
                and filled < limit
            ):
                sized, done = await _sized(dict(block), fetch, allowed=1)
                if done:
                    filled += 1
                blocks.append(sized)
                continue
            blocks.append(block)
        updated["body"] = blocks
    return updated, filled


async def _sized(
    picture: dict[str, Any], fetch: HeaderFetch, *, allowed: int
) -> tuple[dict[str, Any], bool]:
    """One picture's dict, with `width`/`height` if the file states them and none was set."""
    if allowed <= 0 or _stated(picture.get("width"), picture.get("height")):
        return picture, False
    url = picture.get("url")
    if not isinstance(url, str) or not url.strip():
        return picture, False
    header = await fetch(url)
    size = size_of(header) if header is not None else None
    if size is None:
        return picture, False
    picture["width"], picture["height"] = size
    return picture, True


def _stated(width: object, height: object) -> bool:
    """Whether the payload already states a usable size, which is never overwritten."""
    return (
        isinstance(width, int)
        and isinstance(height, int)
        and not isinstance(width, bool)
        and not isinstance(height, bool)
        and width > 0
        and height > 0
    )
