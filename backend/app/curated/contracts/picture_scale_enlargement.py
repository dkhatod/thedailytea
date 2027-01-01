"""The enlargement witness a plan's picture scale carries when an upscale plate was drawn."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .common import JsonScalar, Reason

if TYPE_CHECKING:
    from .picture_facts import PictureFacts
    from .picture_scale import PictureScale


def with_enlargement(scale: PictureScale, facts: PictureFacts | None) -> PictureScale:
    """State the enlargement that made the pixels, with its model, digests and reason."""
    if facts is None:
        return scale
    capacity = facts.capacity
    record = getattr(facts, "enlargement", None)
    if capacity.px_source != "enlarged" and record is None:
        return scale
    from_px = record.from_px if record is not None else capacity.enlarged_from
    to_px = (
        record.px
        if record is not None
        else (
            (capacity.px_w, capacity.px_h)
            if capacity.px_w is not None and capacity.px_h is not None
            else None
        )
    )
    if from_px is None or to_px is None:
        return scale
    model = record.model if record is not None else None
    sharpness = (
        record.sharpness
        if record is not None and record.sharpness is not None
        else capacity.sharpness
    )
    update: dict[str, Any] = {
        "px_source": "enlarged",
        "enlarged_from": from_px,
        "enlarged_model": model,
        "enlarged_sharpness": sharpness,
        "enlarged_transform": record.transform if record is not None else None,
        "source_digest": record.source_digest if record is not None else None,
        "artifact_digest": record.artifact_digest if record is not None else None,
    }
    params: dict[str, JsonScalar] = {
        "from": f"{from_px[0]}x{from_px[1]}",
        "to": f"{to_px[0]}x{to_px[1]}",
        "model": model or "unstated",
    }
    if sharpness is not None:
        params["sharpness"] = round(sharpness, 3)
    reasons = (
        *(one for one in scale.reasons if one.code != "art.picture.enlarged"),
        Reason(kind="art", code="art.picture.enlarged", params=params),
    )
    return scale.model_copy(update={**update, "reasons": reasons})


__all__ = ["with_enlargement"]
