"""The absolute rule on the day the nightly would print: nothing draws off the paper.

The shape solve's box rule (`test_curated_shape_layout.py`) on the nightly's own two-show day.
Marked `slow`, measured 13 December 2026: the day's plan build and its two frame composes cost
75 s in one node. Splitting it per frame was measured and rejected -- each frame node pays the
plan build again, so the two cost 114 s (65.8 s + 48.5 s) and the larger is worse than half the
whole. The split moved the cost; it removed none of it.
"""

from __future__ import annotations

import pytest

from app.curated.flow import compose
from app.curated.probes.review import one_day_edition
from app.curated.styles import load_style
from tests.test_curated_editor_corpus import CORPUS, requires_corpus

pytestmark = pytest.mark.slow


@requires_corpus
def test_no_primitive_leaves_the_page_on_the_real_two_show_day() -> None:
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
    facts_by_id = {item.item_id: item for item in day.pool}
    for frame in style.frames:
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
                assert {"rung", "composition", "next_rung", "next_composition"} <= set(
                    reason.params
                ), reason.params
