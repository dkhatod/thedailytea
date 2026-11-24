"""Two columns keep the widths the blocks measured (page kit §2).

`side_by_side` places a right column beside a left one. A part's box is the rectangle the
critic and the reader measure; widening every left part to the whole column makes a short
label cover the value beside it. The 15 known days-heavy overlaps are this box error, not
printed ink: the label's measured line is 41 px inside a 306 px box.
"""

from __future__ import annotations

from app.curated.critic.rules.base import Context
from app.curated.critic.rules.space import OVERLAP_PX
from app.curated.dev.fixture_inputs import fixture_editions, fixture_facts
from app.curated.flow import compose
from app.curated.flow.book import cuts_for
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
