"""The one extreme-aspect rule for a strip that cannot be drawn as a photograph.

Shared by the beacon predicate and the divider-band predicate; phase 2 folds both into
`PictureShape`. Only rules and dividers pass 8:1 on the corpus; no photograph reaches 6:1
(DK0402).
"""

from __future__ import annotations

from app.curated.contracts.facts import BAND_RATIO


def is_band_shape(width: int | None, height: int | None) -> bool:
    """Whether the stated size is a strip, not a plate the paper can print."""
    return bool(width and height and max(width, height) >= min(width, height) * BAND_RATIO)
