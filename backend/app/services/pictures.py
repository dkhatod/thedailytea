"""A drawn picture, resized once and cached: the widths, the files, and the one decode.

ADR-0090. The paper draws a lead picture inside a box the composer measured — about 350-470 px —
while sources serve 4-5 MB originals, so the browser downloads twenty times what it paints. This
module is the server side of the answer: snap a requested width to one of three, resize with
Pillow, and keep the result in a disposable disk cache.

Three rules, and each one is a test:

- **Three widths, not a continuum.** `WIDTHS` is the set; a request snaps to the smallest width
  that is at least what was asked for, and the largest width when it asks for more. A cache with
  every width a phone might ask for is a cache nobody can size.
- **A file, written atomically.** One file per `sha256(url) + width + format`; a reader never sees
  half an image because another reader is writing it (temporary file, then rename).
- **Disposable.** Past `max_bytes` the oldest files go. The cache is never a source of truth: a
  cold one costs one resize.

Pillow is imported inside `resize` so this module — and every rule above — imports, tests and
serves a cache hit without it.
"""

from __future__ import annotations

import asyncio
import os
import uuid

from app.services.picture_bytes_store import remember_origin as _remember_origin
from app.services.picture_bytes_store import stored_origin as _stored_origin
from app.services.picture_renditions import screen_rendition
from app.services.picture_sources import MAX_FETCH_BYTES as MAX_FETCH_BYTES
from app.services.picture_sources import PictureUnavailable as PictureUnavailable
from app.services.picture_sources import _derived as _derived
from app.services.picture_sources import _fetch as _fetch
from app.services.picture_store import DEFAULT_MAX_BYTES as DEFAULT_MAX_BYTES
from app.services.picture_store import FORMAT as FORMAT
from app.services.picture_store import QUALITY as QUALITY
from app.services.picture_store import WIDTHS as WIDTHS
from app.services.picture_store import Cache as Cache
from app.services.picture_store import cache_key as cache_key
from app.services.picture_store import resize as resize
from app.services.picture_store import snap_width as snap_width
from app.services.picture_store import width_for as width_for


async def served(
    *,
    cache: Cache,
    scope: object,
    item_id: uuid.UUID,
    url: str,
    width: int,
) -> bytes:
    """One picture at one width, from the cache or from the network. Never raises a 500.

    `scope` is anything with `async def holds(*, item_id, url) -> bool`; keeping it a parameter
    rather than importing a repository keeps this module free of the database.
    """
    snapped = snap_width(width)
    # The scope is read before the cache, not after it: a cached file belongs to the picture,
    # not to a reader, so answering from the cache first would serve another reader's item
    # (a test caught exactly that). One row read per request is the price of the answer.
    if not await scope.holds(item_id=item_id, url=url):  # type: ignore[attr-defined]
        raise LookupError("the item does not hold this picture")
    cached = cache.read(url, snapped)
    if cached is not None:
        return cached
    body = _derived(url)
    if body is None:
        body = await asyncio.to_thread(_stored_origin, url)
        if body is None:
            body = await _fetch(url)
            await asyncio.to_thread(_remember_origin, url, body)
    try:
        resized = await asyncio.to_thread(screen_rendition, body, snapped, url)
    except Exception as error:  # Pillow raises a variety; a broken image is one answer.
        raise PictureUnavailable("not a decodable image") from error
    cache.write(url, snapped, resized)
    cache.evict()
    return resized


def cache_from_env() -> Cache:
    """The cache the process serves from: one directory, configurable, disposable."""
    root = os.environ.get("PICTURE_CACHE_DIR") or ".cache/pictures"
    cap = int(os.environ.get("PICTURE_CACHE_MAX_BYTES") or DEFAULT_MAX_BYTES)
    return Cache.at(root, max_bytes=cap)


async def served_for(
    session: object,
    *,
    user_id: uuid.UUID,
    item_id: uuid.UUID,
    url: str,
    width: int,
    cache: Cache | None = None,
) -> bytes:
    """One reader's picture, through the service layer: the route never reaches a repository.

    `pyproject.toml`'s "Entry points do not touch repositories" is why this wrapper exists: the
    scope read is a repository read, so the service owns it and the route owns the HTTP answer.
    """
    from app.repositories.pictures import PictureScopeRepo
    from app.services.picture_scope import ScopedPictures

    return await served(
        cache=cache or cache_from_env(),
        # Not the bare repository: its one substring read proves the stated address and never the
        # rewritten one the plan prints, so the scope ladder is what the route answers with.
        scope=ScopedPictures(PictureScopeRepo(session, user_id=user_id)),  # type: ignore[arg-type]
        item_id=item_id,
        url=url,
        width=width,
    )
