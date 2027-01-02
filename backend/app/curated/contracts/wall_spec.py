"""The wall's typed style row: the vocabulary a desk states for its contact sheet."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from .common import CuratedModel


class WallSpec(CuratedModel):
    """A wall of screens sized by one fact: the procedure's whole vocabulary, as data.

    One procedure draws every wall (`flow/wall.py`); a desk states what sizes its screens, the
    narrowest a screen may print, the mullion between two, and the furniture a cell carries.
    A moodboard sizes by colour, an anime desk by episodes, a video desk by running time.
    """

    weight: str = Field(min_length=1)
    floor_px: dict[str, int] = Field(default_factory=lambda: {"a4": 160, "phone": 120})
    mullion_px: int = Field(default=3, ge=0, le=24)
    caption: Literal["lower_third", "title_only", "none"] = "lower_third"
    timecode: bool = True
    max_factor: float = Field(default=1.0, ge=0.5, le=4.0)
    envelope_margin: float = Field(default=0.12, ge=0.0, le=0.5)
    envelope_tolerance: float = Field(default=1.6, ge=1.0, le=3.0)
    sharpness_weight: float = Field(default=0.6, ge=0.0, le=1.0)
    rank_weight: float = Field(default=0.4, ge=0.0, le=1.0)
    channel_word: str = "CH {number:02d} · {name}"
    title_type: str = "screen-title"
    meta_type: str = "screen-meta"
    timecode_type: str = "screen-timecode"
    head_type: str = "wall-head"
    pages: int = Field(default=1, ge=1, le=6)
    size_floor: float = Field(default=0.62, gt=0.1, le=1.0)
    row_floor_share: float = Field(
        default=0.62,
        gt=0.0,
        le=1.0,
        description=(
            "The share of a row's own height below which the sheet does not squeeze the row: its "
            "frames print in the band at the foot instead. Distinct from `size_floor`, which "
            "compares the shortest screen with the tallest."
        ),
    )
    strip_px: int = Field(default=44, ge=24, le=120)
    strip_label_lines: int = Field(default=2, ge=1, le=4)
    label_gap_px: int = Field(default=8, ge=4, le=32)
    caption_px: int = Field(default=52, ge=24, le=160)
    caption_fit_share: float = Field(default=0.86, gt=0.4, le=1.0)
    caption_px_by_frame: dict[str, int] = Field(
        default_factory=dict,
        description=(
            "The most room a frame gives its caption, keyed by frame id. Empty keeps one "
            "caption box everywhere; a frame that states its height measures each row's "
            "caption against the titles that row carries, so every title fits its lines."
        ),
    )
    portrait_floor_px: dict[str, int] = Field(
        default_factory=dict,
        description=(
            "The narrowest a portrait content frame may print, keyed by frame id. Empty keeps "
            "the old board; a frame that states its floor sends portrait material the board "
            "cannot give that width to the measured band instead of a sliver."
        ),
    )
    strip_label_tracking_px: float = Field(
        default=0.0,
        ge=-2.0,
        le=2.0,
        description=(
            "Letter tracking on the strip's channel label, in px: the row's own knob for the "
            "narrowest cells a frame states, so a label prints one line and is never wrapped."
        ),
    )
    strip_fit_title: bool = Field(
        default=False,
        description=(
            "When true, a strip frame is chosen only where its whole title fits the lines left "
            "under the label (no silent ellipsis); false keeps the old three-row cut."
        ),
    )
    strip_short_word: str | None = Field(
        default=None,
        description=(
            "The shorter channel word a narrow strip cell prints when its full label cannot "
            "set one line, or null to keep the full word only."
        ),
    )
