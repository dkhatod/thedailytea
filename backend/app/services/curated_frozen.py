"""What a curated edition freezes about its style: its id, version, pack identity and frames."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.curated.contracts.style import Style


def frozen_style(style: Style) -> dict[str, object]:
    """The frozen layout snapshot a curated edition stores: style, pack identity and frames."""
    from app.services import curated_compose

    identity: dict[str, object] = {"name": style.name, "version": style.version}
    if style.pack is not None:
        identity["pack"] = style.pack.model_dump(mode="json")
    return {
        "engine": curated_compose.CURATED,
        "style": identity,
        "frames": [
            frame.model_dump(include={"frame_id", "width_px", "height_px", "min_width_px"})
            for frame in style.frames
        ],
    }
