"""Falsifiers for the shooter sheet's geometry: one author for where a page sits.

The numbers are the shooter's own, measured on the sheet it painted on 1 December 2026
(`day-2026-12-01-a4.png`, 2528 x 5759, three 794 px pages with a 24 px gap): the first page's
paper begins at x=49, not at the manifest's 24. A crop 25 px left of the page prints the
viewport's own background down the page's left edge, which is the pale strip the owner saw.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

EDITION_REEL = Path(__file__).resolve().parents[1]
SCRIPTS = EDITION_REEL.parent
sys.path.insert(0, str(EDITION_REEL))
sys.path.insert(0, str(SCRIPTS / "morning_review"))

import build  # noqa: E402  # pyrefly: ignore[missing-import]  (scripts/morning_review is on sys.path above, not on pyrefly's search path)
from sheet_geometry import page_crop, page_origins, sheet_pad  # noqa: E402

#: The shooter's own manifest for the A4 sheet (shoot.mjs states no pad: it is measured).
GRID = {"columns": 3, "width": 794, "gap": 24}
#: The sheet it painted: the viewport's 2560 px floor, minus the shot's own margin.
SHEET = (2528, 5759)
#: A four-page sheet: two rows of pages, the same 49 px side chrome and 24 px of top air.
FOUR_PAGES = (2528, 2318)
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


def test_the_morning_review_crops_each_page_where_the_sheet_puts_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The instrument's own falsifier: `sips` gets the page's origin, never a CSS constant."""
    argv: list[list[str]] = []
    monkeypatch.setattr(subprocess, "run", lambda command, **_: argv.append(list(command)))
    monkeypatch.setattr(build, "png_size", lambda _path: (794, HEIGHT))
    source = tmp_path / "sheet.png"
    source.write_bytes(b"")
    entry = {"grid": GRID, "pages": 4}
    geo = build.geometry(entry, {"height_px": HEIGHT}, FOUR_PAGES)
    build.crop_pages(source, tmp_path / "pages", geo, 4)
    offsets = [
        (one[one.index("--cropOffset") + 1], one[one.index("--cropOffset") + 2]) for one in argv
    ]
    assert offsets == [("24", "49"), ("24", "867"), ("24", "1685"), ("1171", "49")]
