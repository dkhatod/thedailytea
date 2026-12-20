"""The rundown's row is the magazine's: 520 px, the length right in the title's row (§8.0).

The oracle is `magazine.html`'s own `.lines li`, measured in Chromium at its 520 px `.groups`
block (`docs/mockups/curated-edition/rundown-rows-magazine.json`). A row stays within one pixel
of the browser, and the length stands against the right edge of its column.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.curated.flow.block_parts import BlockContext
from app.curated.flow.book import cuts_for
from app.curated.flow.measure.block_layout import height_of, render
from app.curated.styles import load_style

TABLE = (
    Path(__file__).parent.parent.parent / "docs/mockups/curated-edition/rundown-rows-magazine.json"
)
RECORD = json.loads(TABLE.read_text())
STYLE = load_style()


def _row(title: str, creator: str, length: str) -> list:
    values = {"item.title": title, "item.creator": creator, "item.length": length}
    return render(
        STYLE, "rundown-row", BlockContext(values=values), RECORD["width"], cuts_for(STYLE)
    )


@pytest.mark.parametrize("row", RECORD["rows"], ids=lambda row: row["title"][:24])
def test_a_rundown_row_is_the_height_the_browser_drew(row: dict) -> None:
    drawn = height_of(_row(row["title"], row["creator"], row["length"]))
    assert abs(drawn - row["h"]) <= 1, f"{drawn} against the browser's {row['h']}"


def test_the_length_stands_against_the_right_edge() -> None:
    parts = _row("A title", "A creator", "9 min to watch")
    lengths = [p for p in parts if p.lines and p.lines[0].text.startswith("9 min")]
    assert [part.align for part in lengths] == ["right"]


def test_a_long_title_wraps_and_the_row_grows() -> None:
    short = height_of(_row("A title", "A creator", "9 min"))
    long = height_of(_row("A very long title " * 8, "A creator", "9 min"))
    assert long > short
