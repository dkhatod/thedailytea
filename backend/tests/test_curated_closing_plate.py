"""The colophon's last page prints the paper as a press sheet when it has the room.

The sheet is a second consumer of the colour bar's ink list; its size and whether it prints
at all are style rows (`beat.closing_plate_*`), so each test changes data only.
"""

from __future__ import annotations

from urllib.parse import unquote

from app.curated.flow.book import cuts_for
from app.curated.flow.colophon_facts import ColophonInk
from app.curated.flow.furniture import colophon as furniture
from app.curated.styles import load_style
from tests.test_curated_colophon import _plan


def _with(**row: float):
    base = load_style()
    return base.model_copy(update={"beat": base.beat.model_copy(update=row)})


#: The fixture's record is short but its charts fill the page; the knob is lowered to its room.
STYLE = _with(closing_plate_min_share=0.05, closing_plate_share=1.0)


def _pages(style, count: int, frame_id: str = "a4"):
    plan, by_id = _plan()
    frame = next(f for f in style.frames if f.frame_id == frame_id)
    inks = tuple(ColophonInk(page_n=n, ink="#8a6420") for n in range(1, count + 1))
    pages, _ = furniture.colophon_pages(
        style,
        plan,
        by_id,
        frame,
        cuts_for(style),
        findings=(),
        inks=inks,
        printed=frozenset(by_id),
        more_page=1,
        first=2,
    )
    return pages


def _sheet(page):
    return [p for p in page.primitives if p.type == "picture" and "tile" in (p.alt or "")]


def test_the_last_page_prints_one_tile_per_page_inside_its_room() -> None:
    page = _pages(STYLE, 14)[-1]
    (sheet,) = _sheet(page)
    assert unquote(sheet.src).count("<rect") == 14 * 3  # page, head bar, text block
    assert sheet.y_px + sheet.h_px <= max(p.y_px + p.h_px for p in page.primitives)
    assert any(f.code == "fit.colophon_sheet" for f in page.fit)


def test_the_knob_changes_the_page_with_data_only() -> None:
    off = STYLE.model_copy(
        update={"beat": STYLE.beat.model_copy(update={"closing_plate_min_share": 1.0})}
    )
    assert not _sheet(_pages(off, 14)[-1])
    tighter = _with(closing_plate_min_share=0.05, closing_plate_share=0.5)
    assert _sheet(_pages(tighter, 14)[-1])[0].h_px < _sheet(_pages(STYLE, 14)[-1])[0].h_px


def test_a_longer_paper_asks_for_more_tiles_not_more_room() -> None:
    few, many = (_sheet(_pages(STYLE, n)[-1])[0] for n in (6, 40))
    assert unquote(many.src).count("<rect") == 40 * 3
    assert many.h_px <= few.h_px, "more pages print smaller tiles in the same room"
