"""The table rows: everything a designer tunes about a drawn table is data.

One row object, read only by `flow.table_part`. Absent (a style that states
none) means these defaults, so older styles compose tables unchanged.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from .common import CuratedModel, Px, TypePx

#: What happens when a table's columns exceed the measure at the minimum
#: table size: step the type down first, stack rows into groups, or shrink
#: the columns to fit at the base size. Stated per style, flipped by data.
WideStrategy = Literal["step-down", "stack", "fit"]


class TableRules(CuratedModel):
    """A table's presentation rows, tuned by the style and no one else."""

    header_rule_px: Px = Field(default=2, le=6, description="The heavier rule under the header.")
    hairline_px: Px = Field(default=1, le=4, description="The hairline between rows.")
    header_caps: bool = Field(default=True, description="Header cells set as capitals.")
    band_caps: bool = Field(default=True, description="Band-row text set as capitals.")
    numeric_right: bool = Field(default=True, description="Numeric columns right-aligned.")
    zebra: bool = Field(default=False, description="Alternate body rows in the soft tone.")
    min_size_px: TypePx = Field(default=10.5, description="The smallest table type size.")
    min_column_px: Px = Field(default=40, description="The narrowest column before stacking.")
    column_gap_px: Px = Field(default=12, description="The air between columns.")
    wide_strategy: WideStrategy = Field(default="step-down")
    max_rows: int = Field(default=500, ge=1, description="Rows drawn before a stated cap.")
    chunk_max_px: Px = Field(
        default=520, description="Header repeats after a chunk taller than this."
    )
    label_max_lines: int = Field(
        default=3,
        ge=1,
        description="Most lines a row label may take; the first column fits this.",
    )
    header_orphan_share_pct: int = Field(
        default=25,
        ge=0,
        le=100,
        description="A one-token header last line narrower than this share is an orphan.",
    )
