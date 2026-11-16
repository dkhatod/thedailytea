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


async def sized_item(raw: Mapping[str, Any], http: httpx.AsyncClient) -> dict[str, Any]:
    """One fetched item as the pool stores it, with its pictures' real sizes recorded.

    Ingest calls this and nothing else: the range request, the header and the payload copy
    are this module's business, and a failed read leaves the item exactly as it arrived.
    """
    payload, _filled = await record_sizes(raw["payload"], _headers_from(http))
    return {**raw, "payload": payload}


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
