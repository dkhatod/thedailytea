"""Parsing the enlargement sibling a payload states, and its typed fact record."""

from __future__ import annotations

import re
from typing import Any

from app.curated.contracts.picture_facts import PictureEnlargement

_DIGEST = re.compile(r"^[0-9a-f]{64}$")


def _digest_text(stated: Any) -> str | None:
    """A SHA-256 hex digest a payload states, else `None`."""
    return stated if isinstance(stated, str) and _DIGEST.match(stated) else None


def _pixels(stated: Any) -> tuple[int, int, int, int] | None:
    """Four whole pixel numbers `(0, 0, width, height)`, when a payload states a size this way."""
    if not isinstance(stated, (list, tuple)) or len(stated) != 4:
        return None
    if not all(isinstance(value, int) and not isinstance(value, bool) for value in stated):
        return None
    x0, y0, x1, y1 = stated
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def enlargement_of(stated: Any) -> dict[str, Any] | None:
    """An enlargement a payload states, when its sizes are pixels and it beats the original."""
    if not isinstance(stated, dict):
        return None
    px = _pixels(stated.get("px"))
    source = _pixels(stated.get("from"))
    if px is None or source is None:
        return None
    width, height = round(px[2]), round(px[3])
    from_width, from_height = round(source[2]), round(source[3])
    if width <= 0 or height <= 0 or width * height <= from_width * from_height:
        return None
    sharpness = stated.get("sharpness")
    model = stated.get("model")
    transform = stated.get("transform")
    return {
        "px": (width, height),
        "from": (from_width, from_height),
        "sharpness": sharpness if isinstance(sharpness, int | float) else None,
        "model": model if isinstance(model, str) and model.strip() else None,
        "transform": transform if transform == "enlarge-v3" else None,
        "source_digest": _digest_text(stated.get("source_digest")),
        "artifact_digest": _digest_text(stated.get("artifact_digest")),
    }


def enlargement_record(enlargement: dict[str, Any], sharpness: float | None) -> PictureEnlargement:
    """The typed enlargement record a stored fact keeps beside its capacity."""
    value = enlargement["sharpness"] if enlargement["sharpness"] is not None else sharpness
    clipped = min(1.0, max(0.0, float(value))) if value is not None else None
    return PictureEnlargement(
        transform=enlargement.get("transform"),
        model=enlargement.get("model"),
        from_px=enlargement["from"],
        px=enlargement["px"],
        sharpness=clipped,
        source_digest=enlargement.get("source_digest"),
        artifact_digest=enlargement.get("artifact_digest"),
    )


__all__ = ["enlargement_of", "enlargement_record"]
