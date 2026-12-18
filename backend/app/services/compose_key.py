"""Fingerprint of the inputs a compose decision was made under (slice B3).

Split from `compose.py` when the compose kept its budget; `evaluation_key` is a pure
function of the two frozen documents and is re-used by the edition writer's evidence key.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping


def evaluation_key(
    frozen_layout: Mapping[str, object], frozen_sources: Mapping[str, object]
) -> str:
    """Fingerprint of the inputs this decision was made under (slice B3).

    Layout plus each source's identity and priority — the per-paper choices
    a reader can change between editions. Volatile snapshot fields (pool
    freshness, paywall counts) are excluded: they describe the material,
    not the instructions, and including them would mint a new key for
    unchanged instructions every day.
    """
    sources = {
        alias: {"source_id": entry.get("source_id"), "priority": entry.get("priority")}
        for alias, entry in sorted(frozen_sources.items())
        if isinstance(entry, Mapping)
    }
    payload = json.dumps(
        {"layout": frozen_layout, "sources": sources},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(payload.encode()).hexdigest()
