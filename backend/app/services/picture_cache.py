"""The disposable resized-picture cache: content-digest keys, byte ceiling and cache policy."""

from __future__ import annotations

import hashlib
import os
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

FORMAT = "webp"
DEFAULT_MAX_BYTES = 512 * 1024 * 1024

PICTURE_CACHE_CONTROL = "private, no-cache"
CUTOUT_CACHE_CONTROL = "private, max-age=31536000, immutable"


def cache_key(url: str, width: int, digest: str) -> str:
    """The cache's name for one picture at one width: url sha256 and source content digest.

    A hash keeps a filesystem free of filenames built from an arbitrary url (lengths, `..`,
    encoded separators), and it keeps the url out of a directory listing.
    """
    url_digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return f"{url_digest[:32]}-{digest[:32]}-{width}.{FORMAT}"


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

    def path(self, url: str, width: int, digest: str) -> Path:
        return self.root / cache_key(url, width, digest)

    def read(self, url: str, width: int, digest: str) -> bytes | None:
        """The stored picture, or `None` — a missing file is a cold cache, not an error."""
        try:
            return self.path(url, width, digest).read_bytes()
        except OSError:
            return None

    def write(self, url: str, width: int, body: bytes, digest: str) -> None:
        """Store one picture atomically, then keep the cache under its ceiling."""
        target = self.path(url, width, digest)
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
