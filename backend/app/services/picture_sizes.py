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
