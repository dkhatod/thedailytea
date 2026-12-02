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


__all__ = ["CutoutStore", "root"]
