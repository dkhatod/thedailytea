"""Non-last back pages over ordinary phone row counts: fill floor and tail."""

from __future__ import annotations

import pytest

from app.curated.flow.furniture import more as furniture
from tests.curated_editor_fixtures import facts
from tests.test_curated_more_marriage import PHONE, _compose


@pytest.mark.parametrize("count", list(range(20, 50)))
def test_every_non_last_more_page_is_eighty_five_percent_filled(count: int) -> None:
    pool = [
        facts(
            f"i{n}",
            minutes=2,
            source=f"src{n // 6}",
            title=f"A grouped story from source {n // 6} " * 12,
        )
        for n in range(count)
    ]
    _, _, _, pages = _compose(pool, frame=PHONE)
    assert len(pages) > 1
    bottom_line = PHONE.height_px - PHONE.margin_bottom_px - furniture.END_FOOT_AIR_PX
    for page in pages[:-1]:
        content = [p for p in page.primitives if (p.group_id or "").startswith("more:")]
        assert content
        top = min(p.y_px for p in content)
        bottom = max(p.y_px + p.h_px for p in content)
        assert (bottom - top) / (bottom_line - top) >= 0.85, (
            count,
            page.n,
            len(page.rids),
            top,
            bottom,
            bottom_line,
        )
    assert len(pages[-1].rids) >= 2, (count, len(pages[-1].rids))
