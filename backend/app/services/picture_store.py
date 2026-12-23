"""Picture widths, cache files and the baseline WebP resize.

The three widths are the vocabulary every page and the picture route share; the disk
cache is disposable and never a source of truth. Pillow is imported inside the
functions so importing this module needs no decoder.
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Iterable
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from app.core.image_decode import decode_image

WIDTHS: tuple[int, ...] = (480, 960, 1440)
FORMAT = "webp"
DEFAULT_MAX_BYTES = 512 * 1024 * 1024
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
    """The cache's name for one picture at one width: its url's sha256, not the url."""
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return f"{digest[:32]}-{width}.{FORMAT}"


@dataclass(frozen=True)
class Cache:
    """A directory of resized pictures, with a byte ceiling and no database."""

    root: Path
    max_bytes: int = DEFAULT_MAX_BYTES

    @classmethod
    def at(cls, root: str | os.PathLike[str], *, max_bytes: int | None = None) -> Cache:
        directory = Path(root).expanduser()
        directory.mkdir(parents=True, exist_ok=True)
        return cls(root=directory, max_bytes=max_bytes or DEFAULT_MAX_BYTES)

    def path(self, url: str, width: int) -> Path:
        return self.root / cache_key(url, width)

    def read(self, url: str, width: int) -> bytes | None:
        try:
            return self.path(url, width).read_bytes()
        except OSError:
            return None

    def write(self, url: str, width: int, body: bytes) -> None:
        target = self.path(url, width)
        temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        try:
            temporary.write_bytes(body)
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)

    def entries(self) -> Iterable[tuple[Path, int, float]]:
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
    """One picture at one width, as baseline WebP quality 80; a narrower source is not enlarged."""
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


__all__ = [
    "DEFAULT_MAX_BYTES",
    "FORMAT",
    "QUALITY",
    "WIDTHS",
    "Cache",
    "cache_key",
    "resize",
    "snap_width",
    "width_for",
]
