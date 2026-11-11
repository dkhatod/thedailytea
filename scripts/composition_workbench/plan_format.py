"""A page shape: the only place absolute pixels are allowed.

Everything else in the Spread generator is a ratio of the sheet or of the body size, so a new
page size is a new instance, not a new renderer.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Format:
    """A page shape: sheet, margin, type scale, and the ratios that derive the rest."""

    name: str
    width: int
    height: int
    margin: int
    base_pt: float = 15
    max_columns: int = 3
    min_col: int = 150
    body_leading: float = 1.5
    display_scale: float = 0.091
    display_leading: float = 0.84
    field_scale: float = 0.05
    plate_cap_ratio: float = 0.38
    strip_gap: int = 16
    foot_pad: int = 44

    @property
    def measure(self) -> int:
        return self.width - 2 * self.margin

    @property
    def columns(self) -> int:
        return max(1, min(self.max_columns, self.measure // self.min_col))

    @property
    def display_pt(self) -> int:
        return round(self.width * self.display_scale)

    @property
    def field_pt(self) -> int:
        return round(self.width * self.field_scale)

    @property
    def plate_cap(self) -> int:
        return round(self.height * self.plate_cap_ratio)

    @property
    def rows_for_contents(self) -> int:
        """How many contents rows a sheet holds before measurement lowers it."""
        usable = self.height - 2 * self.margin - self.foot_pad
        return max(3, int(usable // self.row_height))

    @property
    def row_height(self) -> int:
        """One contents row, with room for a title and a deck line."""
        return max(34, round(self.height * 0.058))

    def css_vars(self) -> str:
        return (
            f":root{{--w:{self.width}px;--h:{self.height}px;--margin:{self.margin}px;"
            f"--body:{self.base_pt}px;--body-lh:{self.body_leading};"
            f"--display:{self.display_pt}px;--display-lh:{self.display_leading};"
            f"--field:{self.field_pt}px;--plate-cap:{self.plate_cap}px;"
            f"--gap:{self.strip_gap}px;--foot-pad:{self.foot_pad}px;"
            f"--row:{self.row_height}px}}"
        )


FORMATS: dict[str, Format] = {
    "a4": Format("a4", 794, 1123, 40),
    "pocket": Format("pocket", 560, 794, 28, base_pt=13, max_columns=2, min_col=160),
    "phone": Format("phone", 390, 844, 18, base_pt=16, max_columns=1, min_col=300),
}

# How many text blocks a reading page holds before measurement. The fit pass lowers a cap
# and re-composes; it never drops a block, because a dropped block has nowhere to go.
DEFAULT_CAPS: dict[str, int] = {"opening": 4, "continuation": 8}


def caps_for(fmt: Format) -> dict[str, int]:
    """Capacity per page role, from the sheet. The fit pass lowers these and re-composes."""
    continuation = max(2, round(fmt.height / 130))
    opening = max(2, continuation // 2)
    return {
        **DEFAULT_CAPS,
        "opening": opening,
        "continuation": continuation,
        "contents": fmt.rows_for_contents,
        "plate": 100,
        # A reference page prints an index and a sample of entries; measurement lowers both
        # until the page fits, so a directory cannot swallow the sheet either.
        "reference_entries": 6,
        "reference_headings": 24,
    }
