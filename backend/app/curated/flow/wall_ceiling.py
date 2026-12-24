"""The wall's screen-height ceiling: the largest offered copy's content pixels."""

from __future__ import annotations

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.picture_facts import PictureCapacity, of
from app.curated.contracts.wall_spec import WallSpec

from .picture_width import offered
from .screen_picture import content_h


def ceiling(spec: WallSpec, item: ItemFacts) -> float:
    """The tallest a screen for this item may print: its largest copy's own content pixels."""
    picture = item.picture
    if picture is None:
        return 1e6
    capacity: PictureCapacity = of(offered(picture)).capacity
    height = content_h(capacity)
    return float(height) * spec.max_factor if height else 1e6


__all__ = ["ceiling"]
