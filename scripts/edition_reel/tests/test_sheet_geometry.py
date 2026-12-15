"""Falsifiers for the shooter sheet's geometry: one author for where a page sits.

The numbers are the shooter's own, measured on the sheet it painted on 1 December 2026
(`day-2026-12-01-a4.png`, 2528 x 5759, three 794 px pages with a 24 px gap): the first page's
paper begins at x=49, not at the manifest's 24. A crop 25 px left of the page prints the
viewport's own background down the page's left edge, which is the pale strip the owner saw.
"""

from __future__ import annotations

import sys
from pathlib import Path

EDITION_REEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EDITION_REEL))

from sheet_geometry import page_crop, page_origins, sheet_pad  # noqa: E402

#: The shooter's own manifest for the A4 sheet (shoot.mjs states no pad: it is measured).
GRID = {"columns": 3, "width": 794, "gap": 24}
#: The sheet it painted: the viewport's 2560 px floor, minus the shot's own margin.
SHEET = (2528, 5759)
HEIGHT = 1123


def test_the_first_page_stands_49_px_into_the_sheet_not_at_the_css_pad() -> None:
    assert sheet_pad(GRID, sheet=SHEET, pages=13, height_px=HEIGHT) == (49, 24)


def test_every_page_origin_is_the_pad_plus_its_column_and_row() -> None:
    origins = page_origins(GRID, sheet=SHEET, pages=13, height_px=HEIGHT)
    assert origins[0] == (49, 24)
    assert origins[1] == (867, 24)
    assert origins[3] == (49, 24 + HEIGHT + 24)
    assert page_crop(GRID, HEIGHT, 2, (49, 24)) == (1685, 24, 794, HEIGHT)


def test_a_manifest_that_states_its_pad_is_read_not_remeasured() -> None:
    stated = {**GRID, "pad": {"x": 8, "y": 24}}
    assert sheet_pad(stated, sheet=(6838, 892), pages=18, height_px=844) == (8, 24)
