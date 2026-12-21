"""Two columns keep the widths the blocks measured (page kit §2).

`side_by_side` places a right column beside a left one. A part's box is the rectangle the
critic and the reader measure; widening every left part to the whole column makes a short
label cover the value beside it. The 15 known days-heavy overlaps are this box error, not
printed ink: the label's measured line is 41 px inside a 306 px box.
"""

from __future__ import annotations

from app.curated.critic.rules.rule_finding import Context
from app.curated.critic.rules.space import OVERLAP_PX
from app.curated.flow import compose
from app.curated.flow.book import cuts_for
from app.curated.flow.columns import Item, Kind, fill_column
from app.curated.probes.fixture_inputs import fixture_editions, fixture_facts
from app.curated.styles import load_style

STYLE = load_style()
CUTS = cuts_for(STYLE)


def test_days_heavy_two_columns_have_no_overlapping_text_boxes() -> None:
    pool = fixture_facts()
    plan = next(one for one in fixture_editions() if one.edition_id == "days-heavy")
    facts = {item_id: pool[item_id] for item_id in pool}
    for frame_id, page_number in (("a4", 10), ("phone", 17)):
        composed = compose(style=STYLE, plan=plan, facts=facts, cuts=CUTS, frame_id=frame_id)
        page = next(one for one in composed.pages if one.n == page_number)
        boxes = Context.of(composed, plan, facts, STYLE).texts(page)
        overlaps = [
            (one.x, one.y, other.x, other.y)
            for index, one in enumerate(boxes)
            for other in boxes[index + 1 :]
            if min(one.right, other.right) - max(one.x, other.x) > OVERLAP_PX
            and min(one.bottom, other.bottom) - max(one.y, other.y) > OVERLAP_PX
        ]
        assert not overlaps, (frame_id, page_number, overlaps[:3])


def _column_item(kind: Kind, height_px: int, *, keep_with: int = 0) -> Item:
    """One measured column item, with only the fields this rule reads."""
    return Item(kind=kind, height_px=height_px, keep_with=keep_with)


def test_an_item_whose_keep_with_chain_outgrows_the_column_still_prints() -> None:
    """Red first (live-2026-11-16-desks phone p14): a 211 px box fits the page, its chain did not.

    `need()` adds every box the item must keep with it, so the chain summed past the page, the
    empty column placed nothing, and the pour recorded `fit.item_taller_than_page` for an item
    far shorter than the page — a reason that was not true, and a page burned. The item prints
    alone; the chain follows in the next column.
    """
    items = [
        _column_item("heading", 60, keep_with=2),
        _column_item("line", 300),
        _column_item("line", 300),
    ]
    fill = fill_column(items, 0, 300)
    assert [item.kind for item in fill.items] == ["heading"]
    assert fill.next_index == 1
    assert fill.used_px == 60


def test_an_item_taller_than_the_column_is_still_left_to_the_pour() -> None:
    """The case the rule must not swallow: an item that cannot fit any column of the page."""
    items = [_column_item("box", 400)]
    fill = fill_column(items, 0, 300)
    assert fill.items == ()
    assert fill.next_index == 0
