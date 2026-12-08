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

import hashlib
import os
import time
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

#: The widths the paper draws at: a phone at 2x, a page at 1x, a page at 2x.
WIDTHS: tuple[int, ...] = (480, 960, 1440)

#: The one format: every browser the reader targets decodes WebP (ADR-0090 §1).
FORMAT = "webp"

#: What a stored picture is worth to the cache, in bytes, before the oldest are evicted.
DEFAULT_MAX_BYTES = 512 * 1024 * 1024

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


def cache_key(url: str, width: int) -> str:
    """The cache's name for one picture at one width: its url's sha256, not the url.

    A hash keeps a filesystem free of filenames built from an arbitrary url (lengths, `..`,
    encoded separators), and it keeps the url out of a directory listing.
    """
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return f"{digest[:32]}-{width}.{FORMAT}"


@dataclass(frozen=True)
class Cache:
    """A directory of resized pictures, with a byte ceiling and no database."""

    root: Path
    max_bytes: int = DEFAULT_MAX_BYTES

    @classmethod
    def at(cls, root: str | os.PathLike[str], *, max_bytes: int | None = None) -> Cache:
        """The cache under `root`, created if it is not there yet."""
        directory = Path(root).expanduser()
        directory.mkdir(parents=True, exist_ok=True)
        return cls(root=directory, max_bytes=max_bytes or DEFAULT_MAX_BYTES)

    def path(self, url: str, width: int) -> Path:
        return self.root / cache_key(url, width)

    def read(self, url: str, width: int) -> bytes | None:
        """The stored picture, or `None` — a missing file is a cold cache, not an error."""
        try:
            return self.path(url, width).read_bytes()
        except OSError:
            return None

    def write(self, url: str, width: int, body: bytes) -> None:
        """Store one picture atomically, then keep the cache under its ceiling."""
        target = self.path(url, width)
        temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        try:
            temporary.write_bytes(body)
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)

    def entries(self) -> Iterable[tuple[Path, int, float]]:
        """Every stored file with its size and modification time; hidden files are not entries."""
        for path in self.root.iterdir():
            if path.name.startswith("."):
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            if path.is_file():
                yield path, stat.st_size, stat.st_mtime

    def size(self) -> int:
        return sum(size for _path, size, _at in self.entries())

    def evict(self) -> int:
        """Delete the oldest files until the cache is under `max_bytes`; returns how many went."""
        stored = sorted(self.entries(), key=lambda entry: entry[2])
        total = sum(size for _path, size, _at in stored)
        removed = 0
        for path, size, _at in stored:
            if total <= self.max_bytes:
                break
            try:
                path.unlink()
            except OSError:
                continue
            total -= size
            removed += 1
        return removed


def resize(body: bytes, width: int) -> bytes:
    """One picture at one width, as WebP. The only place in the backend that decodes pixels.

    A picture already narrower than the width is not enlarged: an upscaled original is a blurry
    file that costs bytes. Its own width is kept, so the file is still a resized one.
    """
    from io import BytesIO

    from PIL import Image

    with Image.open(BytesIO(body)) as image:
        image.load()
        if image.width > width:
            height = max(1, round(image.height * width / image.width))
            image = image.resize((width, height), Image.Resampling.LANCZOS)
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
        out = BytesIO()
        image.save(out, format="WEBP", quality=QUALITY, method=4)
        return out.getvalue()


def age_seconds(path: Path) -> float:
    """How long ago a cache file was written, for a test that must not sleep on a clock."""
    try:
        return max(0.0, time.time() - path.stat().st_mtime)
    except OSError:
        return 0.0


#: What one fetch of a picture may cost: the fetch layer's own cap, tightened for images.
MAX_FETCH_BYTES = 3 * 1024 * 1024


class PictureUnavailable(Exception):
    """The picture cannot be served: a refused destination, not an image, over the cap.

    The route answers 404 for it, the same answer as an item that does not hold the url, so a
    caller learns nothing about what exists behind another reader's account (ADR-0090 §6).
    """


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
    body = _derived(url) or await _fetch(url)
    try:
        resized = resize(body, snapped)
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


def _derived(url: str) -> bytes | None:
    """The stored derived plate for this address, when one exists: the bytes the page wants.

    An enlarged or cropped plate is made once at ingest and stored beside the served cache
    (`services/derived_pictures.py`). Serving it is the whole point: the original is 460 px, and a
    reader asking for 1600 would otherwise get an upscaled copy of a small file, or a re-enlargement
    per view.
    """
    from app.services.derived_pictures import TRANSFORMS, Store

    store = Store.at()
    for transform in TRANSFORMS:
        found = store.read(url, transform)
        if found is not None:
            return found
    return None


async def _fetch(url: str) -> bytes:
    """The original bytes, through the fetch layer's guard: one client, one picture."""
    from app.fetch import BlockedDestinationError, ResponseTooLargeError, build_client

    try:
        async with build_client(max_bytes=MAX_FETCH_BYTES) as http:
            response = await http.get(url)
    except (BlockedDestinationError, ResponseTooLargeError) as error:
        raise PictureUnavailable(str(error)) from error
    except Exception as error:  # a timeout, a refused connection, a bad certificate
        raise PictureUnavailable("the picture could not be fetched") from error
    if response.status_code >= 400:
        raise PictureUnavailable(f"the source answered {response.status_code}")
    if not response.headers.get("content-type", "").startswith("image/"):
        raise PictureUnavailable("the source did not answer an image")
    return response.content
