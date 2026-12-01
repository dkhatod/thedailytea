"""Falsifiers for the weighted koma partition: the grid's own columns and measured rows."""

from __future__ import annotations

from app.curated.flow.koma import partition


def test_a_short_row_keeps_its_column_width() -> None:
    """A wall's last row leaves its empty column empty instead of stretching its one cell.

    The phone's third show printed 390 px wide in a 2-column wall, so its cover was drawn
    at twice the size of its neighbours' (RULING-L2.7 catch 5's follow-up).
    """
    part = partition(
        (0, 0, 390, 844),
        [1.0],
        columns=2,
        gutter_px=10,
        template=[1.0, 1.0],
    )
    assert len(part.cells) == 1
    assert part.cells[0].w_px == 190, part.cells[0].w_px


def test_a_measured_row_height_is_used_as_stated() -> None:
    """The panel's own height (its plate plus its words) is the row's height."""
    part = partition(
        (0, 0, 794, 981),
        [1.0, 1.0],
        columns=2,
        gutter_px=10,
        row_heights=[960],
    )
    assert [cell.h_px for cell in part.cells] == [960, 960]
    assert part.rows == 1


def test_a_fill_height_still_shares_the_box() -> None:
    """A style that states `fill` keeps the old rule: the rows share the box's room."""
    part = partition(
        (0, 0, 794, 981),
        [1.0, 1.0],
        columns=2,
        gutter_px=10,
        fill_height=981,
    )
    assert [cell.h_px for cell in part.cells] == [981, 981]
