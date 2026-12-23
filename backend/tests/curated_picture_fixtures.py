"""Picture fixtures shared by tests: a drawn stand-in with independently stated scene facts."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.curated.contracts.blocks import Picture


def drawn_picture(
    *,
    unsized: bool = False,
    aspect: str | None = "3:2",
    size: tuple[int, int] | None = None,
    quiet_region: Any = None,
    lettering: Sequence[Sequence[float]] | None = None,
    palette: Any = None,
    subject: Any = None,
    content_hash: str | None = None,
    measured: bool = True,
    **values: Any,
) -> Picture:
    """A stand-in picture the layout will print, measured as a fetched file would be.

    Each scene fact is stated only when the caller states it: a quiet region, lettering boxes,
    a palette, a subject box, a content digest, or the measurement status. Unstated capabilities
    stay absent, and `measured=False` states an unmeasured negative rather than inventing facts.
    """
    wide, tall = (int(part) for part in (aspect or "3:2").split(":"))
    short = 1000
    capacity: dict[str, Any] = {"aspect_label": aspect}
    if size is not None:
        capacity["px_w"] = size[0]
        capacity["px_h"] = size[1]
    elif not unsized:
        capacity["px_w"] = short if wide >= tall else short * wide // tall
        capacity["px_h"] = short * tall // wide if wide >= tall else short
    if quiet_region is not None:
        capacity["quiet_region"] = quiet_region
    if lettering is not None:
        capacity["baked_text"] = list(lettering)
    if subject is not None:
        capacity["subject"] = subject
    facts: dict[str, Any] = {
        "capacity": capacity,
        "affordance": {
            "usable_work_art": measured,
            "refusal": None,
            "measured": measured,
        },
    }
    if palette is not None:
        facts["palette"] = palette
    if content_hash is not None:
        facts["content_hash"] = content_hash
    return Picture.model_validate({**values, "facts": facts})
