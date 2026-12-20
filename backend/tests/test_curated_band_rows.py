"""A composed paper's band draws from More's real material and strips the row it takes."""

from __future__ import annotations

from app.curated.critic.rules.membership import once
from app.curated.critic.rules.rule_finding import Context
from app.curated.flow.book import compose
from app.curated.flow.more_entries import unprinted_pool
from tests.curated_band_fixtures import _bands, _with_band_share, _with_spares
from tests.test_curated_edition_shape import STYLE, _one_page_cap


def test_a_real_composed_band_takes_more_rows_and_strips_them_once() -> None:
    style = _with_band_share(_one_page_cap(STYLE), 0.0, per_edition=1)
    plan, facts = _with_spares(style)
    assert {"m0", "m1", "m2"} <= set(unprinted_pool(plan))
    paper = compose(style=style, plan=plan, facts=facts, frame_id="a4")
    bands = {one.item_id for one in _bands(paper) if one.item_id}
    assert bands, "the band draws the spare stories More holds"
    assert bands <= {"m0", "m1", "m2"}
    rows = {
        part.item_id
        for page in paper.pages
        for part in page.primitives
        if (part.group_id or "").startswith("more:") and part.item_id
    }
    assert not (bands & rows), "the banded story has no More row"
    assert all(
        item not in bands
        for page in paper.pages
        if page.section == "more"
        for item in (*page.rids, *page.refs)
    ), "the stripped row leaves More's rids and refs"
    assert not once(Context.of(paper, plan, facts, style))
