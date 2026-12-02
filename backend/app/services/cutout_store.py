"""The stored cut-out plate: one picture's alpha cut-out, keyed by what made it.

A cut-out at the size a cover prints is 40 KB-2 MB, so it is never inlined in a plan: the plan
carries a reference (`PictureCutout.url`) and the bytes live here, beside the derived plates and
just as disposable.

Two rules, each one a test:

- **The key is the digest of model and bytes** (`core/matte.digest`). Two readers of the same
  picture share one plate; a better model is a different key, so a stored plate never lies about
  what made it, and a repeat pass is a read, not an inference.
- **A plate and its fact travel together.** The fact states the numbers the plate was measured at
  (`holds_px`, `ramp_px`, the subject box), so a cached pass re-states exactly what the run that
  made it stated — no re-measure, no drift.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.services.derived_pictures import root_from_env

#: A digest is a sha256 hex string, and nothing else is a key.
_DIGEST = re.compile(r"^[0-9a-f]{64}$")


def root() -> Path:
    """Where cut-out plates live: beside the derived plates, in the disposable cache."""
    return root_from_env() / "cutouts"


@dataclass(frozen=True)
class CutoutStore:
    """A directory of cut-out plates and their facts, keyed by digest, with no database."""

    root: Path

    @classmethod
    def at(cls, root: Path | str | None = None) -> CutoutStore:
        directory = Path(root).expanduser() if root is not None else root_from_env() / "cutouts"
        directory.mkdir(parents=True, exist_ok=True)
        return cls(root=directory)

    def path(self, digest: str) -> Path:
        """The plate's own file; a digest that is not a sha256 hex string raises."""
        if not _DIGEST.match(digest):
            raise ValueError("a cut-out plate is keyed by a sha256 digest")
        return self.root / f"{digest}.webp"

    def fact_path(self, digest: str) -> Path:
        """The numbers the plate was measured at, beside it."""
        return self.path(digest).with_suffix(".json")

    def read(self, digest: str) -> tuple[bytes, dict[str, Any]] | None:
        """The plate and its fact, or `None`: a cold store is not an error."""
        try:
            plate = self.path(digest).read_bytes()
            fact = json.loads(self.fact_path(digest).read_text())
        except (OSError, ValueError):
            return None
        return (plate, fact) if isinstance(fact, dict) else None

    def write_sidecar(self, digest: str, fact: dict[str, Any]) -> Path:
        """Rewrite one plate's fact alone: the plate's bytes never move for a new source.

        A cache hit that verifies a second address of the same bytes widens the record, and a
        record that a pre-ADR measurement never wrote is filled in. Both touch only the facts file:
        the plate is the digest's identity and a rewrite of it would be a different plate.
        """
        aside = self.fact_path(digest)
        partial = aside.with_suffix(".part")
        partial.write_text(json.dumps(fact, indent=1, sort_keys=True))
        partial.replace(aside)
        return aside

    def write(self, digest: str, plate: bytes, fact: dict[str, Any]) -> Path:
        """Store one plate and its fact; the last writer wins (the digest *is* the identity)."""
        target = self.path(digest)
        partial = target.with_suffix(".part")
        partial.write_bytes(plate)
        partial.replace(target)
        aside = self.fact_path(digest)
        aside_partial = aside.with_suffix(".part")
        aside_partial.write_text(json.dumps(fact, indent=1, sort_keys=True))
        aside_partial.replace(aside)
        return target


#: The record a plate's sidecar carries about where it came from: the model, the facts version,
#: the sha256 of the bytes it read, and every source address those bytes were verified at.
PROVENANCE = "provenance"


@dataclass(frozen=True)
class Provenance:
    """Where one plate came from, as the server wrote it: never copied from a payload or a request.

    Written by the measurement that ran the model (`picture_passes._state_cutout`), beside the
    plate, under one digest. It is the authority a route re-derives: the model, the facts version
    and the content hash must recompute to the plate's own name (`core.matte.expected_digest`), and
    one of the `sources` must be an original the authorised item stores. `sources` is a list
    because a picture's bytes can be published at two addresses: both are legitimate, neither may
    revoke the other.
    """

    model: str
    facts_version: str
    content_digest: str
    sources: tuple[str, ...]

    def states(self, digest: str) -> bool:
        """Whether this record recomputes to `digest`: the plate's name proves its own story."""
        from app.core.matte import expected_digest

        if not _DIGEST.match(self.content_digest) or not _DIGEST.match(digest):
            return False
        return expected_digest(self.model, self.content_digest) == digest

    def as_fact(self) -> dict[str, Any]:
        """The record as the sidecar spells it."""
        return {
            "model": self.model,
            "facts_version": self.facts_version,
            "content_digest": self.content_digest,
            "sources": list(self.sources),
        }


def provenance(fact: dict[str, Any]) -> Provenance | None:
    """The sidecar's record, or `None` when it is missing or malformed: fail closed, never guess.

    A plate measured before this record existed has none (the measurement backfills it when it
    holds the bytes again); a record with a wrong shape is refused rather than repaired, because a
    repaired record would assert a source nobody verified.
    """
    record = fact.get(PROVENANCE)
    if not isinstance(record, dict):
        return None
    model = record.get("model")
    version = record.get("facts_version")
    content = record.get("content_digest")
    sources = record.get("sources")
    if not isinstance(model, str) or not model:
        return None
    if not isinstance(version, str) or not version:
        return None
    if not isinstance(content, str) or not _DIGEST.match(content):
        return None
    if not isinstance(sources, list) or not sources:
        return None
    if not all(isinstance(one, str) and one for one in sources):
        return None
    return Provenance(
        model=model,
        facts_version=version,
        content_digest=content,
        sources=tuple(dict.fromkeys(sources)),
    )


__all__ = ["PROVENANCE", "CutoutStore", "Provenance", "provenance", "root"]
