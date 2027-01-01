"""A drawn picture, resized once and cached: the widths, the files, and the one decode.

ADR-0090. The paper draws a lead picture inside a box the composer measured — about 350-470 px —
while sources serve 4-5 MB originals, so the browser downloads twenty times what it paints. This
module is the server side of the answer: snap a requested width to one of three, resize with
Pillow, and keep the result in a disposable disk cache.

Three rules, and each one is a test:

- **Three widths, not a continuum.** `WIDTHS` is the set; a request snaps to the smallest width
  that is at least what was asked for, and the largest width when it asks for more. A cache with
  every width a phone might ask for is a cache nobody can size.
- **A file, written atomically.** One file per url hash, source content digest, width and format;
  a reader never sees half an image because another reader is writing it (temporary file, then
  rename).
- **Disposable.** Past `max_bytes` the oldest files go. The cache is never a source of truth: a
  cold one costs one resize.

Pillow is imported inside `resize` so this module — and every rule above — imports, tests and
serves a cache hit without it.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import uuid
from io import BytesIO

from app.core.image_decode import decode_image
from app.services.picture_bytes_store import remember_origin as _remember_origin
from app.services.picture_bytes_store import stored_origin as _stored_origin
from app.services.picture_cache import DEFAULT_MAX_BYTES, Cache
from app.services.picture_content_binding import known_digest
from app.services.picture_sources import MAX_FETCH_BYTES as MAX_FETCH_BYTES
from app.services.picture_sources import PictureUnavailable as PictureUnavailable
from app.services.picture_sources import _derived as _derived
from app.services.picture_sources import _fetch as _fetch

#: The widths the paper draws at: a phone at 2x, a page at 1x, a page at 2x.
WIDTHS: tuple[int, ...] = (480, 960, 1440)

#: Quality: high enough that a 960 px lead reads sharp on a retina screen, low enough that a
#: 5 MB original lands in the tens of kilobytes.
QUALITY = 80


def snap_width(requested: int) -> int:
    """The width an ask snaps to: the smallest in `WIDTHS` that is at least it, else the largest."""
    if requested <= 0:
        return WIDTHS[0]
    for width in WIDTHS:
        if requested <= width:
            return width
    return WIDTHS[-1]


def width_for(box_px: float, device_pixel_ratio: float) -> int:
    """The width a reading box asks for: the box in device pixels, snapped."""
    return snap_width(int(box_px * max(1.0, device_pixel_ratio)))


def resize(body: bytes, width: int) -> bytes:
    """One picture at one width, as WebP. The only place in the backend that decodes pixels.

    A picture already narrower than the width is not enlarged: an upscaled original is a blurry
    file that costs bytes. Its own width is kept, so the file is still a resized one.
    """
    from PIL import Image

    with decode_image(body) as image:
        image.load()
        if image.width > width:
            height = max(1, round(image.height * width / image.width))
            image = image.resize((width, height), Image.Resampling.LANCZOS)
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
        out = BytesIO()
        image.save(out, format="WEBP", quality=QUALITY, method=4)
        return out.getvalue()


async def served(
    *,
    cache: Cache,
    scope: object,
    item_id: uuid.UUID,
    url: str,
    width: int,
    transform: str | None = None,
    artifact_digest: str | None = None,
    expected_digest: str | None = None,
) -> bytes:
    """One picture at one width, from the cache or from the network. Never raises a 500.

    A derived plate is served only when the request names its transform and artifact digest and
    the plate's source digest matches this address's measured content digest. Without that
    request the original bytes are served and no stored plate is substituted. A bound
    `expected_digest` refuses bytes that changed at the same address.
    """
    snapped = snap_width(width)
    if not await scope.holds(item_id=item_id, url=url):  # type: ignore[attr-defined]
        raise LookupError("the item does not hold this picture")
    known = known_digest(url)
    if expected_digest is not None and known is not None and known != expected_digest:
        raise PictureUnavailable("the source picture changed")
    derived = transform is not None or artifact_digest is not None
    if derived:
        if not transform or not artifact_digest:
            raise PictureUnavailable("a derived plate needs its transform and artifact digest")
        if known is None:
            raise PictureUnavailable("the source picture cannot be bound")
        body = await asyncio.to_thread(
            _derived,
            url,
            transform=transform,
            artifact_digest=artifact_digest,
            source_digest=known,
        )
        if body is None:
            raise PictureUnavailable("the derived plate is unavailable or changed")
        content_digest = artifact_digest
        cached = cache.read(url, snapped, content_digest)
        if cached is not None:
            return cached
    else:
        if known is not None:
            cached = cache.read(url, snapped, known)
            if cached is not None:
                return cached
        body = await asyncio.to_thread(_stored_origin, url)
        if body is None:
            body = await _fetch(url)
            fetched = hashlib.sha256(body).hexdigest()
            if expected_digest is not None and fetched != expected_digest:
                raise PictureUnavailable("the source picture changed")
            await asyncio.to_thread(_remember_origin, url, body)
        content_digest = hashlib.sha256(body).hexdigest()
        if expected_digest is not None and content_digest != expected_digest:
            raise PictureUnavailable("the source picture changed")
        if content_digest != known:
            cached = cache.read(url, snapped, content_digest)
            if cached is not None:
                return cached
    try:
        resized = await asyncio.to_thread(resize, body, snapped)
    except Exception as error:  # Pillow raises a variety; a broken image is one answer.
        raise PictureUnavailable("not a decodable image") from error
    cache.write(url, snapped, resized, content_digest)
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
    transform: str | None = None,
    artifact_digest: str | None = None,
    expected_digest: str | None = None,
) -> bytes:
    """One reader's picture, through the service layer: the route never reaches a repository.

    `pyproject.toml`'s "Entry points do not touch repositories" is why this wrapper exists: the
    scope read is a repository read, so the service owns it and the route owns the HTTP answer.
    """
    from app.repositories.pictures import PictureScopeRepo
    from app.services.picture_scope import ScopedPictures

    return await served(
        cache=cache or cache_from_env(),
        scope=ScopedPictures(PictureScopeRepo(session, user_id=user_id)),  # type: ignore[arg-type]
        item_id=item_id,
        url=url,
        width=width,
        transform=transform,
        artifact_digest=artifact_digest,
        expected_digest=expected_digest,
    )
