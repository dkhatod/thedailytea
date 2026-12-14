"""One picture's measured facts, stored once per address (ADR-0127).

Why this exists. Facts used to live only inside the item version that happened to measure them,
and a version is never re-measured: `measure_changed` touches only the rows a run is about to
insert. A run's decode allowance (`MAX_QUALITY_PER_RUN`, 24 pictures) is smaller than one busy
feed, so every picture past the allowance was stated `skipped` on an immutable row — decided by
run order, for good, never by the material. Measured on the demo paper: 52 of 175 items.

An address is the fact's own owner. The bytes are public and identical for every reader, the
measurement is a pure function of them, and the version only *cites* the result. So the store is
derived and disposable, like `derived_pictures` and `CutoutStore`: losing it costs a re-measure,
never a fact. That is also why nothing here is a database row — a derived store does not need a
migration, and a copy of it can never disagree with the payloads because the payload remains the
first answer and this is only the second.

Keyed by the address, not by the bytes: the page asks "what is this URL's picture", and a CDN
serves one address at several widths. The record states the digest of the bytes it measured, so a
fact whose file changed is recognisable as stale rather than silently wrong.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.services.derived_pictures import root_from_env

logger = logging.getLogger("app.pictures")

#: Where a fact's own shape version is stated, so a future meed can re-measure an old one.
FACTS_VERSION = "1"


@dataclass(frozen=True)
class StoredFacts:
    """One address's measured facts, as the payload would have carried them."""

    address: str
    facts: dict[str, Any]
    content_digest: str | None
    facts_version: str
    #: When this measurement was taken (epoch seconds; 0 for records written
    #: before the field existed). A late, older measurement must never
    #: overwrite a newer one for the same address (slice F5).
    measured_at: float = 0.0


@dataclass(frozen=True)
class PictureFactsStore:
    """A directory of one JSON record per address. No database, no lock, no network."""

    root: Path

    @classmethod
    def at(cls, root: Path | str | None = None) -> PictureFactsStore:
        if root is not None:
            directory = Path(root).expanduser()
        else:
            directory = root_from_env() / "picture-facts"
        directory.mkdir(parents=True, exist_ok=True)
        return cls(root=directory)

    @staticmethod
    def key(address: str) -> str:
        """The address's own name: its sha256, so no path is ever built from a URL."""
        if not isinstance(address, str) or not address.strip():
            raise ValueError("a picture fact needs the address it is about")
        return hashlib.sha256(address.strip().encode()).hexdigest()

    def path(self, address: str) -> Path:
        return self.root / f"{self.key(address)}.json"

    def read(self, address: str) -> StoredFacts | None:
        """The facts this address already stated, or `None`: a cold store is not an error."""
        try:
            record = json.loads(self.path(address).read_text())
        except (OSError, ValueError):
            return None
        if not isinstance(record, dict):
            return None
        facts = record.get("facts")
        stated = record.get("address")
        if not isinstance(facts, dict) or stated != address.strip():
            return None
        digest = record.get("content_digest")
        version = record.get("facts_version")
        measured = record.get("measured_at")
        return StoredFacts(
            address=address.strip(),
            facts=facts,
            content_digest=digest if isinstance(digest, str) else None,
            facts_version=version if isinstance(version, str) else FACTS_VERSION,
            measured_at=float(measured) if isinstance(measured, (int, float)) else 0.0,
        )

    def write(
        self,
        address: str,
        facts: dict[str, Any],
        *,
        content_digest: str | None = None,
        measured_at: float | None = None,
    ) -> Path:
        """State one address's facts. Written aside and renamed: a reader sees old or new.

        A write older than the stored measurement is dropped, not applied:
        out-of-order delivery (a slow worker re-measuring after a newer
        pass) cannot regress newer facts (slice F5). The partial file is
        unique per writer process/thread so concurrent writers cannot tear
        each other's staging file before the rename.
        """
        taken_at = time.time() if measured_at is None else measured_at
        existing = self.read(address)
        target = self.path(address)
        if existing is not None and existing.measured_at > taken_at:
            return target
        record: dict[str, Any] = {
            "address": address.strip(),
            "facts": facts,
            "facts_version": FACTS_VERSION,
            "content_digest": content_digest,
            "measured_at": taken_at,
        }
        partial = self.root / f"{self.key(address)}.{os.getpid()}.{threading.get_ident()}.part"
        partial.write_text(json.dumps(record, sort_keys=True))
        partial.replace(target)
        return target


__all__ = ["FACTS_VERSION", "PictureFactsStore", "StoredFacts"]
