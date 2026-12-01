"""Derived picture bytes: an enlarged or cropped plate, stored once and served through the route.

A source states a 460x652 cover; the page needs 1600 px. The enlargement is measured at ingest
(ADR-0094 amendment 04), but the *bytes* are what a renderer prints, and re-enlarging on every
request is a second of CPU per view. So the derived plate is stored once, keyed by the source
address and the transform, and the existing picture route serves it instead of the original.

Three rules, each a test:

- **The key is the source and the transform.** Two readers who follow the same show share one
  stored plate; a different model or a different crop is a different key, so a stored plate never
  lies about what made it.
- **A stored plate is never replaced by a different one.** `store` refuses to overwrite; the
  writer that owns a key passes `replace` (the ingest that measures it again under the same
  transform).
- **A missing plate is not an error.** It is a cold store: the caller fetches the original and plans
  on the size the facts state.
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path

#: The transforms a plate can carry. Closed: a new model or crop is one vocabulary entry.
TRANSFORMS = ("enlarge-v3", "enlarge-anime6b", "crop-frame")

#: The default store, beside the served-picture cache and just as disposable.
DEFAULT_ROOT = ".cache/derived-pictures"

_KEY = re.compile(r"^[0-9a-f]{64}$")


def root_from_env() -> Path:
    """The store the process writes and reads: one directory, configurable, disposable."""
    return Path(os.environ.get("DERIVED_PICTURE_DIR") or DEFAULT_ROOT).expanduser()


def key_for(url: str, transform: str) -> str:
    """The key of one plate: the source address and the transform that made it.

    A URL's query is part of its identity (two CDN sizes can share a path), so the whole address is
    hashed. An unknown transform raises, because a silent typo would store a plate nobody finds.
    """
    if transform not in TRANSFORMS:
        raise ValueError(f"unknown transform: {transform}")
    if not isinstance(url, str) or not url.strip():
        raise ValueError("a plate needs the address it came from")
    return hashlib.sha256(f"{transform}\n{url.strip()}".encode()).hexdigest()


@dataclass(frozen=True)
class Store:
    """A directory of derived plates, keyed by source and transform, with no database."""

    root: Path

    @classmethod
    def at(cls, root: str | os.PathLike[str] | None = None) -> Store:
        directory = Path(root).expanduser() if root is not None else root_from_env()
        directory.mkdir(parents=True, exist_ok=True)
        return cls(root=directory)

    def path(self, url: str, transform: str) -> Path:
        key = key_for(url, transform)
        if not _KEY.match(key):  # pragma: no cover - sha256 is always hex
            raise ValueError("bad key")
        return self.root / f"{key}.png"

    def read(self, url: str, transform: str) -> bytes | None:
        """The stored plate, or `None`: a cold store is not an error."""
        try:
            return self.path(url, transform).read_bytes()
        except OSError:
            return None

    def store(self, url: str, transform: str, body: bytes, *, replace: bool = False) -> Path:
        """Write one plate; refuse to replace a plate this run did not write."""
        target = self.path(url, transform)
        if target.is_file() and not replace:
            raise FileExistsError(f"{target.name} exists; pass replace to measure it again")
        partial = target.with_suffix(".part")
        partial.write_bytes(body)
        partial.replace(target)
        return target

    def any_for(self, url: str) -> str | None:
        """The first transform this store holds for an address, in `TRANSFORMS` order.

        The picture route asks this before fetching: an enlarged plate is the plate the page wants,
        and a frame crop is the shape the facts already describe. A store holding neither answers
        `None` and the route fetches the original.
        """
        return next((name for name in TRANSFORMS if self.path(url, name).is_file()), None)
