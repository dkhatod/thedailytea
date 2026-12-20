"""The shows a page's art prints, read from its group marks."""

from __future__ import annotations

from app.curated.contracts.page_plan import Primitive


def franchises(primitives: list[Primitive]) -> set[str]:
    out: set[str] = set()
    for primitive in primitives:
        parts = str(primitive.group_id or "").split(":")
        if len(parts) >= 3 and parts[0] in ("franchise", "wall"):
            out.add(":".join(parts[1:3]))
    return out
