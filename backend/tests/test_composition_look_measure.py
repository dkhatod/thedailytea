"""Each look's reserved rows, and the pixel rule they all share (§5.3-§5.7, §14).

The point of these tests is not the exact number of rows — a face or a leading
may change — but that rows come from summed pixels, that a missing picture
keeps its box, and that an agenda groups by the owner's day.
"""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest

from app.composition.facets import Art, Facets
from app.composition.look_measure import (
    THUMB_ROWS_NARROW,
    THUMB_ROWS_WIDE,
    UNDATED_LABEL,
    agenda_day,
    agenda_day_labels,
    entry_rows,
    group_rows,
    line_entry_px,
    row_entry_px,
    tile_aspects,
)
from app.composition.looks import LOOKS
from app.composition.page_contract import ROLE_TYPE_PX
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec

GEOMETRY = PageGeometry()
SPEC = TypeSpec()


def _rows(look: str, facets: list[Facets], span: int = 6, **kwargs: object) -> tuple[int, ...]:
    return entry_rows(look, facets, span, GEOMETRY, SPEC, **kwargs)  # type: ignore[arg-type]


def test_line_rows_sum_pixels_before_rounding() -> None:
    """Two entries whose pixels total three rows take three, not four."""
    assert group_rows([30, 30], 26) == (2, 1)
    assert sum(group_rows([30, 30], 26)) == -(-60 // 26)
    # Per-entry rounding would give (2, 2): the gap a reader sees at the foot.
    assert group_rows([30, 30], 26) != (2, 2)


def test_line_entry_is_one_line_and_never_more_than_two() -> None:
    short = Facets(title="A headline")
    long = Facets(title="A headline that keeps going well past one line of the measure")
    assert line_entry_px(short, GEOMETRY.span_px(12), SPEC) < line_entry_px(
        long, GEOMETRY.span_px(4), SPEC
    )
    rows = _rows("line", [short, short, short], span=12)
    # Three one-line entries never inflate to more rows than their pixels need.
    assert sum(rows) <= 3


def test_row_thumb_grows_at_wide_span() -> None:
    """The thumbnail is two rows square below span 8 and three rows at 8+."""
    item = Facets(title="A row entry", subtitle="A show")
    narrow = row_entry_px(item, GEOMETRY.span_px(4) // 2, 4, SPEC, SPEC.leading_px)
    wide = row_entry_px(item, GEOMETRY.span_px(12) // 2, 12, SPEC, SPEC.leading_px)
    assert THUMB_ROWS_NARROW < THUMB_ROWS_WIDE
    assert wide > narrow


def test_a_wide_row_thumbnail_keeps_its_rows_not_the_width() -> None:
    """A row's thumbnail is a fixed square in rows (design §5.4).

    Measuring it as a fraction of the entry width reserved a page-sized picture
    at full span, so a row block could never fit a page and never advanced.
    """
    one = Facets(title="A row entry", subtitle="A show")
    narrow = _rows("row", [one], span=4)
    wide = _rows("row", [one], span=12)
    # A wide entry owns the thumbnail's three rows plus the gap's rounding, not
    # a page-sized square.
    assert sum(wide) <= THUMB_ROWS_WIDE + 2
    assert sum(narrow) <= THUMB_ROWS_NARROW + 2
    assert sum(wide) >= 1 and sum(narrow) >= 1


def test_tile_grid_uses_one_aspect() -> None:
    """The most common art aspect wins; a tie goes to the first seen."""
    square = Art(url="https://img.test/a.png", aspect=(1, 1))
    poster = Art(url="https://img.test/b.png", aspect=(2, 3))
    assert tile_aspects([square, square, poster], (16, 9)) == (1, 1)
    assert tile_aspects([poster, square], (16, 9)) == (2, 3)
    assert tile_aspects([], (16, 9)) == (16, 9)


def test_tile_missing_art_keeps_box() -> None:
    """An item with no cover owns the same rows as one with art."""
    with_art = Facets(title="Cover", art=Art(url="https://img.test/a.png", aspect=(1, 1)))
    without = Facets(title="No cover")
    assert _rows("tile", [with_art], span=6) == _rows("tile", [without], span=6)
    # The grid stays whole: two entries, both boxes reserved.
    assert len(_rows("tile", [with_art, without], span=6)) == 2


def test_agenda_groups_by_owner_day() -> None:
    """Two instants on different owner-days get a day header each."""
    owner = ZoneInfo("Europe/London")
    late = Facets(title="Late show", when=datetime(2026, 11, 14, 23, 30, tzinfo=UTC))
    next_day = Facets(title="Next day", when=datetime(2026, 11, 15, 9, 0, tzinfo=UTC))
    same_day = Facets(title="Same day", when=datetime(2026, 11, 14, 22, 0, tzinfo=UTC))
    assert agenda_day(late, owner) == "2026-11-14"
    assert agenda_day(next_day, owner) == "2026-11-15"
    # The 23:30 UTC instant is still the 14th in London in November.
    assert agenda_day(late, owner) == agenda_day(same_day, owner)
    heights = _rows("agenda", [late, same_day, next_day], span=12, timezone=owner)
    # One row count per entry; the first entry of each day carries its header.
    assert len(heights) == 3
    assert heights[0] > heights[1], "the entry that opens a day pays for its header"


def test_agenda_day_labels_match_the_rows_charged() -> None:
    """The frozen label sits on the entry the header row was charged to.

    Reader and composer must agree: a label the frontend draws where the
    composer charged no row is a page that overflows (design §5.6).
    """
    owner = ZoneInfo("Europe/London")
    late = Facets(title="Late show", when=datetime(2026, 11, 14, 23, 30, tzinfo=UTC))
    same_day = Facets(title="Same day", when=datetime(2026, 11, 14, 22, 0, tzinfo=UTC))
    labels = agenda_day_labels([late, same_day, Facets(title="No time")], owner)
    assert labels == ("Sat 14 Nov", None, UNDATED_LABEL)
    assert sum(1 for label in labels if label is not None) == 2


def test_an_undated_agenda_prints_no_header_at_all() -> None:
    """A wholly undated agenda charges no header, so it must draw none."""
    owner = ZoneInfo("Europe/London")
    labels = agenda_day_labels([Facets(title="One"), Facets(title="Two")], owner)
    # The measurer seeds the running day with None, so an undated first entry
    # opens no group: the reader draws no header either.
    assert labels == (None, None)


def test_agenda_undated_forms_one_group() -> None:
    """Entries with no time still print, under one header, and say nothing false."""
    owner = ZoneInfo("Europe/London")
    assert agenda_day(Facets(title="No time"), owner) is None
    dated = Facets(title="Dated", when=datetime(2026, 11, 14, 19, 0, tzinfo=UTC))
    heights = _rows("agenda", [dated, Facets(title="No time")], span=12, timezone=owner)
    assert len(heights) == 2
    # The undated group opens after a dated one, so it pays its header too.
    assert heights[1] > 1


def test_a_grouped_look_reserves_at_least_one_row_per_entry() -> None:
    for look in ("line", "row", "tile", "agenda"):
        rows = _rows(look, [Facets(title="x"), Facets(title="y")], span=12)
        assert len(rows) == 2
        assert all(row >= 1 for row in rows)


def test_every_look_has_its_own_type_size() -> None:
    """No look borrows another role's key (§5.7, lesson 99120574)."""
    for name in LOOKS:
        assert name in ROLE_TYPE_PX, f"{name} has no named type size"
    assert ROLE_TYPE_PX["tile"] == 10
    assert ROLE_TYPE_PX["line"] == ROLE_TYPE_PX["row"] == ROLE_TYPE_PX["agenda"]


def test_a_look_with_no_measurer_raises() -> None:
    """A new name can never silently reserve nothing."""
    with pytest.raises(KeyError):
        _rows("story", [Facets(title="x")], span=12)
