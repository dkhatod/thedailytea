"""The absolute rule on the day the nightly would print: nothing draws off the paper.

The shape solve's box rule (`test_curated_shape_layout.py`) on the nightly's own two-show day.
A frame is a node, not a loop: the two composes cost 75 s together and ~37 s each (measured
13 December 2026), so a defect names the frame that drew it and neither node is anywhere near
the 300 s guard.
"""

from __future__ import annotations

import pytest

from app.curated.dev.review import one_day_edition
from app.curated.flow import compose
from app.curated.styles import load_style
from tests.test_curated_editor_corpus import CORPUS, requires_corpus

FRAMES = [one.frame_id for one in load_style().frames]


@requires_corpus
@pytest.mark.parametrize("frame_id", FRAMES)
def test_no_primitive_leaves_the_page_on_the_real_two_show_day(frame_id: str) -> None:
    """The absolute rule, on the day the nightly would print: nothing off the paper.

    The previous tip printed the Anime room's numerals 99 px past the foot and its titles
    below it; the census then found 36 primitives outside the page over the three real
    days (evidence/page-shapes/probes/page_census.py). This holds the same rule in CI.
    """
    nightly = CORPUS.parent / "nightly"
    if not nightly.is_dir():
        pytest.skip("the nightly corpus is not in this clone")
    day = one_day_edition("day-2026-12-01", directory=nightly, desks=True)
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == frame_id)
    facts_by_id = {item.item_id: item for item in day.pool}
    plan = compose(style=style, plan=day.plan, facts=facts_by_id, frame_id=frame.frame_id)
    for page in plan.pages:
        for one in page.primitives:
            assert one.x_px >= 0 and one.y_px >= 0, (page.n, one.role, one.x_px, one.y_px)
            assert one.y_px + one.h_px <= frame.height_px, (
                page.n,
                one.role,
                one.y_px + one.h_px,
            )
            assert one.x_px + one.w_px <= frame.width_px, (page.n, one.role)
    for reason in plan.findings:
        if reason.code == "fit.shape_refused":
            assert {"rung", "composition", "next_rung", "next_composition"} <= set(reason.params), (
                reason.params
            )
