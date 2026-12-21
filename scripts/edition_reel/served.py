"""Which pictures this run can hand the reader: the cache, read once, by the plan's addresses.

The plan states the address its page will ask for — the rendition it chose from the picture's own
ladder — and the shooter serves it from the warm cache by the sha256 of that address
(`edition_reel/pictures.mjs`). So the run's capability is a fact about a directory, computable
before anything is drawn: an address with no file is a picture this run cannot serve, and a page
that prints it draws the loader's dashed `NO PICTURE` frame instead. A reader reads that as broken
(ADR-0121: if nothing fits, change the layout, never force material).

The answer is by picture *identity*, never by address (`contracts.absence.stem`): a page may print
`…w_431…` where the cache holds `…w_1456…`, and both name one photograph. A cut-out's loopback path
and an inline `data:` address are not cached files and are skipped, exactly as the shooter skips
them, so a plan is never withdrawn for a file the browser never fetches.
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any


def unserved(bundle: Mapping[str, Any], picture_cache: Path) -> frozenset[str]:
    """The pictures this bundle asks the reader for that the warm cache holds no file for.

    Read from the plan's own printed addresses — the exact rendition the page chose, never a guess
    from a published ladder — and matched the way the shooter matches them: the cache's file name
    is the sha256 of the address it serves (`edition_reel/pictures.mjs`). A cut-out and an inline
    `data:` address is not a cached file and is skipped, as the shooter skips it.

    The answer is by picture identity, not by address (`contracts.absence.stem`): a page may print
    one width where the cache holds another, and both name one photograph.
    """
    from app.curated.contracts.absence import stem

    if not picture_cache.is_dir():
        return frozenset()
    stored = {
        entry.split(".")[0] for entry in os.listdir(picture_cache) if not entry.startswith(".")
    }
    missing: set[str] = set()
    for frame in bundle.get("frames") or ():
        for page in ((frame or {}).get("plan") or {}).get("pages") or ():
            for part in page.get("primitives") or ():
                src = part.get("src")
                if part.get("type") != "picture" or not isinstance(src, str):
                    continue
                if not src.startswith(("http://", "https://")):
                    continue
                if hashlib.sha256(src.encode()).hexdigest() not in stored:
                    missing.add(src)
    return frozenset(stem(url) for url in missing)
