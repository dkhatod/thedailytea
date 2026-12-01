"""The measured overlay: what a day's pictures measured to, named for its own shape.

A capture under `corpus/real/` is evidence of what a source offered; it predates every measured
fact that landed after it. An overlay states those facts beside it. Two rules keep the overlay
honest across lanes (manager ruling, 1 Dec 2026):

1. **An unknown key in a stored measurement is a miss, not a crash.** A file measured under a
   newer or older contract must leave the picture unmeasured, never fail a compose.
2. **The directory is not shared mutable state.** An overlay's name carries the digest of the
   shape it was measured under, and a writer refuses to replace a file it did not write. A lane
   that measures under a new shape writes a new file; the readers of the old one keep theirs.
   The two names that predate this rule stay readable (`overlay`), so no measurement is lost.

`digest()` is that shape. It is the contract's own JSON schema, so a field renamed, added or
dropped moves the name, and a change to a measuring *value* does not.
"""

from __future__ import annotations

import hashlib
import json
from functools import cache
from pathlib import Path
from typing import Any

from app.curated.contracts.blocks import Picture
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.picture_facts import PictureFacts


@cache
def digest() -> str:
    """The shape an overlay was measured under: the contracts a stored measurement must fit."""
    schemas = [
        ItemFacts.model_json_schema(),
        Picture.model_json_schema(),
        PictureFacts.model_json_schema(),
    ]
    payload = json.dumps(schemas, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()[:12]


def named(name: str, shape: str | None = None) -> str:
    """`heavy-2026-11-14@1a2b3c4d5e6f.json`: one day's overlay for one shape."""
    stem = Path(name).name
    suffix = Path(stem).suffix or ".json"
    return f"{Path(stem).stem}@{shape or digest()}{suffix}"


def overlay(directory: Path, name: str) -> Path | None:
    """The overlay this build may read: its own shape first, then the newest earlier name.

    Two names predate this module, and both stay readable (a lane's measurement is evidence,
    not a cache to drop):

    - `<day>-<content>.json` — the picture lane's own file per measurement, named by the digest
      of the day it wrote;
    - `<day>.json` — the original one file per day, rewritten in place.

    Both are taken newest first: two legacy files describe one day, and the later run saw more.
    Nothing here decides validity — the reader of a day validates what it finds (rule 1).
    """
    own = directory / named(name)
    if own.is_file():
        return own
    stem = Path(name).name.removesuffix(".json")
    legacy = [directory / Path(name).name, *directory.glob(f"{stem}-*.json")]
    found = [one for one in legacy if one.is_file()]
    return max(found, key=lambda one: one.stat().st_mtime) if found else None


def write(directory: Path, name: str, document: dict[str, Any], *, replace: bool = False) -> Path:
    """Write one overlay under this shape's name, never over a file another run wrote.

    `replace` is for the lane that owns the day and means to measure it again under the same
    shape; the default refuses, so a second lane cannot silently change what the first reads.
    """
    target = directory / named(name)
    if target.is_file() and not replace:
        raise FileExistsError(f"{target} exists; pass replace to measure it again")
    directory.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(document, indent=1))
    return target
