"""Origin bytes held once from measurement, served without asking the source host.

A disposable, content-checked store beside the served picture cache: measurement already reads the
original bytes to state a picture's facts, so the first reader view resizes them from disk instead
of fetching the source again. Keyed by the address's sha256; a digest sidecar makes an on-disk
file prove it is the bytes that were stored.
"""

from __future__ import annotations

import contextlib
import hashlib
import logging
import os
import threading
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger("app.pictures")

DEFAULT_MAX_BYTES = 512 * 1024 * 1024


def max_bytes_from_env() -> int:
    raw = os.environ.get("PICTURE_BYTES_MAX_BYTES")
    if not raw:
        return DEFAULT_MAX_BYTES
    try:
        cap = int(raw)
    except ValueError:
        logger.warning("picture bytes cap is not an integer; default used")
        return DEFAULT_MAX_BYTES
    if cap <= 0:
        logger.warning("picture bytes cap is not positive; default used")
        return DEFAULT_MAX_BYTES
    return cap


@dataclass(frozen=True)
class PictureBytesStore:
    root: Path
    max_bytes: int = DEFAULT_MAX_BYTES

    @classmethod
    def at(
        cls, root: Path | str | None = None, *, max_bytes: int | None = None
    ) -> PictureBytesStore:
        if root is not None:
            directory = Path(root).expanduser()
        else:
            from app.services.derived_pictures import root_from_env

            directory = root_from_env() / "picture-bytes"
        directory.mkdir(parents=True, exist_ok=True)
        return cls(
            root=directory,
            max_bytes=max_bytes_from_env() if max_bytes is None else max_bytes,
        )

    @staticmethod
    def key(address: str) -> str:
        if not isinstance(address, str) or not address.strip():
            raise ValueError("picture bytes need an address")
        return hashlib.sha256(address.strip().encode()).hexdigest()

    def path(self, address: str) -> Path:
        return self.root / f"{self.key(address)}.bin"

    def digest_path(self, address: str) -> Path:
        return self.root / f"{self.key(address)}.digest"

    def read(self, address: str) -> bytes | None:
        try:
            body = self.path(address).read_bytes()
            digest = self.digest_path(address).read_text().strip()
        except OSError:
            return None
        return body if hashlib.sha256(body).hexdigest() == digest else None

    def _write_atomic(self, target: Path, payload: bytes) -> None:
        temporary = target.with_name(f".{target.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            temporary.write_bytes(payload)
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)

    def write(self, address: str, body: bytes) -> None:
        if not body:
            return
        digest = hashlib.sha256(body).hexdigest()
        self._write_atomic(self.path(address), body)
        self._write_atomic(self.digest_path(address), digest.encode())
        self.evict()

    def entries(self) -> Iterable[tuple[Path, int, float]]:
        for path in self.root.iterdir():
            if path.name.startswith(".") or path.suffix != ".bin":
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            if not path.is_file():
                continue
            total = stat.st_size
            with contextlib.suppress(OSError):
                total += path.with_suffix(".digest").stat().st_size
            yield path, total, stat.st_mtime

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
                path.with_suffix(".digest").unlink(missing_ok=True)
            except OSError:
                continue
            total -= size
            removed += 1
        return removed


def stored_origin(address: str, *, store: PictureBytesStore | None = None) -> bytes | None:
    try:
        return (store or PictureBytesStore.at()).read(address)
    except OSError:
        return None


def stored_digest(address: str, *, store: PictureBytesStore | None = None) -> str | None:
    try:
        digest = (store or PictureBytesStore.at()).digest_path(address).read_text().strip()
    except OSError:
        return None
    if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
        return None
    return digest


def remember_origin(address: str, body: bytes, *, store: PictureBytesStore | None = None) -> None:
    """Best effort: a refused disk costs a refetch, never the measurement."""
    try:
        (store or PictureBytesStore.at()).write(address, body)
    except OSError as error:
        logger.warning("picture origin not stored: %s", type(error).__name__)


def remember_facts(facts: dict[str, Any], url: str | None, body: bytes) -> None:
    """State one picture's facts, then keep the original bytes beside them."""
    from app.services.picture_facts_store import PictureFactsStore

    if not url:
        return
    digest = hashlib.sha256(body).hexdigest() if body else None
    try:
        PictureFactsStore.at().write(url, facts, content_digest=digest)
    except OSError as error:
        logger.warning("picture facts not stored: %s", type(error).__name__)
        return
    remember_origin(url, body)
